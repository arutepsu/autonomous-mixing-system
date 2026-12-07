"""Fixed-input absolute gain and recipe-ordered stem summation on in-memory float64 sample arrays.

These kernels implement the numerical rules of ``ProcessingSpec`` (FLOAT64, DB_AMPLITUDE,
RECIPE_SEQUENTIAL, PRESERVE); its container and sample-encoding settings belong to a later file
adapter. They contribute to FR-08, FR-17, QR-01 and QR-02 but perform no I/O, rendering or
verification, and make no perceptual claim. Sample arrays are ordinary native-endian float64
``(frames, channels)`` arrays with at least one frame, one or two channels and finite samples; they
are never cast, reshaped, aligned or mutated, and results are always newly allocated. Floating-point
conditions are handled locally, leaving the caller's NumPy error settings untouched; rejected inputs
and unrepresentable results raise ValueError. A fixed operation order does not promise
bitwise-identical results on every platform.

Bell EQ (bounded-EQ plan E1a; not yet used by any processor, record or runtime): one peaking biquad with
the W3C Audio EQ Cookbook ``peakingEQ`` convention (8 June 2021), ``A = 10 ** (gain_db / 40)``,
``w0 = 2 pi f0 / Fs`` and ``alpha = sin(w0) / (2 Q)``, normalized by ``a0`` and computed in float64. It is
executed causally with ``scipy.signal.sosfilt`` (no forward-backward filtering), independently per channel
with identical coefficients. State rules: zero initial state at clip start; ``filter_bell_eq_chunk`` carries
state across chunks so that chunked and whole-clip processing agree; the output has exactly the input's
frames, and the filter's ringing after the last input sample is discarded (truncated tail). A clip that
starts mid-signal therefore has a zero-state onset transient; nothing is cropped. ``gain_db`` of zero
(including -0.0) is an exact bypass: a bit-identical copy, without filtering, for any valid frequency and Q.
Parameter domain: ``0 < f0 < Fs / 2``, ``Q > 0`` and finite gain; coefficients must be finite with poles
strictly inside the unit circle. These are numerical execution checks, not musically motivated bounds; no
clamping, quantization, minimum step or makeup gain is applied. The Cookbook Q is not the bandwidth
parameter of any particular DAW plugin, and no equivalence is claimed.
"""

import math
from typing import Any

import numpy as np
import scipy.signal

_CHANNEL_COUNTS = (1, 2)


def _require_samples(value: Any, field: str) -> np.ndarray:
    if type(value) is not np.ndarray:
        raise ValueError(f"{field} must be a numpy.ndarray (not a subclass), got {type(value).__name__}")
    if value.dtype.type is not np.float64 or not value.dtype.isnative:
        raise ValueError(f"{field} must have native-endian float64 dtype, got {value.dtype.str}")
    if value.ndim != 2:
        raise ValueError(f"{field} must have shape (frames, channels), got {value.shape}")
    frames, channels = value.shape
    if frames < 1:
        raise ValueError(f"{field} must contain at least one frame")
    if channels not in _CHANNEL_COUNTS:
        raise ValueError(f"{field} must have 1 or 2 channels, got {channels}")
    if not np.isfinite(value).all():
        raise ValueError(f"{field} must contain only finite samples")
    return value


def _gain_factor(gain_db: Any) -> float:
    """Return 10 ** (gain_db / 20) as a finite, strictly positive float64 (subnormal allowed)."""
    # Exact built-in int/float, checked before any conversion or arithmetic so that no subclass
    # override runs; this rejects bool, every NumPy scalar (numpy.float64 included) and subclasses.
    if type(gain_db) is not int and type(gain_db) is not float:
        raise ValueError(f"gain_db must be a built-in int or float, got {type(gain_db).__name__}")
    try:
        factor = 10 ** (gain_db / 20)
    except OverflowError:
        raise ValueError(f"gain_db {gain_db!r} gives a gain factor outside the float64 range") from None
    if not math.isfinite(factor):
        raise ValueError(f"gain_db {gain_db!r} gives a non-finite gain factor")
    if factor <= 0.0:
        raise ValueError(f"gain_db {gain_db!r} gives a gain factor that rounds to zero")
    return factor


def apply_absolute_gain(input_samples: np.ndarray, gain_db: float) -> np.ndarray:
    """Return the fixed input multiplied by 10 ** (gain_db / 20); repeated calls never compound.

    Finite values beyond full scale are kept; products that underflow to subnormal or zero are kept.
    """
    samples = _require_samples(input_samples, "input_samples")
    factor = _gain_factor(gain_db)
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        result = np.multiply(samples, factor)
    if not np.isfinite(result).all():
        raise ValueError(f"applying gain_db {gain_db!r} overflows the float64 range")
    return result


def sum_stems(stems: tuple[np.ndarray, ...]) -> np.ndarray:
    """Return a fresh zero accumulator plus each stem, added one at a time in tuple order.

    Every intermediate sum must stay finite, even if later stems would cancel an overflow. No
    reordering, compensation, normalization, clipping or limiting is applied.
    """
    if type(stems) is not tuple or not stems:
        raise ValueError("stems must be a nonempty tuple of sample arrays")
    arrays = tuple(_require_samples(stem, f"stems[{index}]") for index, stem in enumerate(stems))
    shape = arrays[0].shape
    for index, array in enumerate(arrays):
        if array.shape != shape:
            raise ValueError(f"stems[{index}] has shape {array.shape}, expected {shape}")
    accumulator = np.zeros(shape, dtype=np.float64)
    for index, array in enumerate(arrays):
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            np.add(accumulator, array, out=accumulator)
        if not np.isfinite(accumulator).all():
            raise ValueError(f"adding stems[{index}] overflows the float64 range")
    return accumulator


# --- bell (peaking) EQ ----------------------------------------------------------------------------


def _require_real(value: Any, field: str) -> float:
    # Exact built-in int/float only (as for gain_db above): rejects bool, NumPy scalars and subclasses.
    if type(value) is not int and type(value) is not float:
        raise ValueError(f"{field} must be a built-in int or float, got {type(value).__name__}")
    try:
        result = float(value)
    except OverflowError:  # a built-in int beyond the float64 range
        raise ValueError(f"{field} {value!r} is outside the float64 range") from None
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite, got {value!r}")
    return result


def _require_design(centre_frequency_hz: Any, gain_db: Any, q: Any, sample_rate_hz: Any) -> tuple[float, ...]:
    if type(sample_rate_hz) is not int or sample_rate_hz < 1:
        raise ValueError(f"sample_rate_hz must be a positive built-in int, got {sample_rate_hz!r}")
    fs = _require_real(sample_rate_hz, "sample_rate_hz")
    f0 = _require_real(centre_frequency_hz, "centre_frequency_hz")
    gain = _require_real(gain_db, "gain_db")
    quality = _require_real(q, "q")
    if not 0.0 < f0 < fs / 2:
        raise ValueError(f"centre_frequency_hz {f0!r} must lie strictly between 0 and Nyquist ({fs / 2})")
    if not quality > 0.0:
        raise ValueError(f"q must be positive, got {quality!r}")
    return f0, gain, quality, fs


def _read_only(array: np.ndarray) -> np.ndarray:
    array.flags.writeable = False
    return array


def peaking_eq_sos(centre_frequency_hz: float, gain_db: float, q: float, sample_rate_hz: int) -> np.ndarray:
    """Return the Cookbook peakingEQ biquad as one read-only second-order section ``[[b0, b1, b2, 1, a1, a2]]``.

    Raises ValueError for parameters outside the numerical domain (module docstring), for non-finite
    coefficients and for poles not strictly inside the unit circle.
    """
    f0, gain, quality, fs = _require_design(centre_frequency_hz, gain_db, q, sample_rate_hz)
    try:
        a = 10.0 ** (gain / 40.0)
    except OverflowError:
        raise ValueError(f"gain_db {gain!r} gives an amplitude factor outside the float64 range") from None
    if a == 0.0:  # underflow: the Cookbook's alpha / A would divide by zero
        raise ValueError(f"gain_db {gain!r} gives an amplitude factor that rounds to zero")
    w0 = 2.0 * math.pi * f0 / fs
    alpha = math.sin(w0) / (2.0 * quality)
    cos_w0 = math.cos(w0)
    a0 = 1.0 + alpha / a
    sos = np.array(
        [[(1.0 + alpha * a) / a0, -2.0 * cos_w0 / a0, (1.0 - alpha * a) / a0, 1.0, -2.0 * cos_w0 / a0,
          (1.0 - alpha / a) / a0]],
        dtype=np.float64,
    )  # fmt: skip
    if not np.isfinite(sos).all():
        raise ValueError("bell EQ coefficients are not finite")
    if np.max(np.abs(np.roots(sos[0, 3:]))) >= 1.0:
        raise ValueError("bell EQ poles are not strictly inside the unit circle")
    return _read_only(sos)


def bell_eq_initial_state(channel_count: int) -> np.ndarray:
    """Return the read-only zero filter state of one section for ``channel_count`` (1 or 2) channels."""
    if type(channel_count) is not int or channel_count not in _CHANNEL_COUNTS:
        raise ValueError(f"channel_count must be 1 or 2, got {channel_count!r}")
    return _read_only(np.zeros((1, 2, channel_count), dtype=np.float64))


def _require_sos(sos: Any) -> np.ndarray:
    if type(sos) is not np.ndarray or sos.dtype != np.float64 or sos.shape != (1, 6):
        raise ValueError("sos must be one float64 second-order section of shape (1, 6)")
    if sos[0, 3] != 1.0 or not np.isfinite(sos).all():
        raise ValueError("sos must be finite and normalized by a0")
    return sos


def filter_bell_eq_chunk(
    input_samples: np.ndarray, sos: np.ndarray, state: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Filter one chunk causally from ``state``; return a new output array and the new read-only final state.

    Consecutive chunks with the returned state carried over equal one whole-clip call. Neither the input
    samples nor the given state are modified.
    """
    samples = _require_samples(input_samples, "input_samples")
    coefficients = _require_sos(sos)
    channels = samples.shape[1]
    if type(state) is not np.ndarray or state.dtype != np.float64 or state.shape != (1, 2, channels):
        raise ValueError(f"state must be a float64 array of shape (1, 2, {channels})")
    if not np.isfinite(state).all():
        raise ValueError("state must be finite")
    with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
        # sosfilt needs writable buffers; private copies keep the caller's read-only arrays untouched.
        output, final = scipy.signal.sosfilt(coefficients.copy(), samples, axis=0, zi=state.copy())
    if not np.isfinite(output).all() or not np.isfinite(final).all():
        raise ValueError("bell EQ output overflows the float64 range")
    return np.ascontiguousarray(output, dtype=np.float64), _read_only(np.array(final, dtype=np.float64))


def apply_bell_eq(
    input_samples: np.ndarray, *, centre_frequency_hz: float, gain_db: float, q: float, sample_rate_hz: int
) -> np.ndarray:
    """Return the input through one bell EQ from zero state, with the input's length (tail truncated).

    Zero gain (also -0.0) returns a bit-identical new copy after full parameter validation.
    """
    samples = _require_samples(input_samples, "input_samples")
    _require_design(centre_frequency_hz, gain_db, q, sample_rate_hz)
    if gain_db == 0:
        return samples.copy()
    sos = peaking_eq_sos(centre_frequency_hz, gain_db, q, sample_rate_hz)
    output, _discarded_tail_state = filter_bell_eq_chunk(samples, sos, bell_eq_initial_state(samples.shape[1]))
    return output
