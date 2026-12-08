"""Descriptive third-octave Welch band spectrum (bounded-EQ plan E1b, §4.1-§4.2). Used by the separate file-band-spectrum analyzer (E2e).

Published methods used:

- Welch's averaged modified periodogram (P. D. Welch, IEEE Trans. Audio Electroacoustics 15(2):70-73, 1967), via
  ``scipy.signal.welch``.
- Base-ten one-third-octave band definitions of IEC 61260-1:2014: centre ``1000 * 10 ** (x / 10)`` Hz, edges
  ``centre * 10 ** (+-1 / 20)``. Only the band definition is borrowed: summing FFT bins is not an IEC filter bank.

Declared design choices (not validated criteria): band indices ``x = -14 .. 11`` (26 bands, nominal 40 Hz to
12.5 kHz, edges about 35.5 Hz to 14.1 kHz); periodic Hann window, ``nperseg`` 32768, ``noverlap`` 16384,
``detrend=False``, density scaling, mean averaging, one-sided spectrum, ``nfft = nperseg``; per-channel PSDs
averaged as mean power over channels; a bin belongs to a band when its frequency lies in ``[low, high)``, bins are not
split.

Outputs. ``range_level``: ``10 log10`` of the summed band powers, unit ``dB re FS^2 (Welch)``. ``relative_levels``:
each band's power relative to that sum, unit ``dB``. The absolute band level is their sum. These are Welch estimates:
the full one-sided sum equals the mean over whole segments of the Hann-weighted mean square, which differs from the
clip's raw sample mean square (window weighting, frames outside whole segments, out-of-grid power). Hann leakage
spreads every component into neighbouring bins and bands. Nothing here detects resonance, diagnoses a problem or is
perceptual evidence, and no peak, contrast, threshold or confidence is computed.

Behaviour without a value (``Unavailable``, never a substitute for zero; no numerical floor):

- fewer than ``nperseg`` frames; a grid upper edge at or above Nyquist; or a band without any Welch bin at this
  sample rate: every value is unavailable (relative levels are defined against the complete grid, so a partial grid
  would change their denominator);
- zero power over the grid (digital silence, or power below float64 resolution): every value is unavailable;
- exactly zero power in one band while the grid has power: that band only.

Numerics: samples are scaled by their peak before estimation and the peak is restored in the log domain
(as in ``levels``). This makes the result independent of the signal's overall amplitude across the finite float64
range, so a uniformly very loud or very quiet signal neither overflows nor underflows. It cannot preserve
arbitrarily large level differences *within* one signal: components far below the peak can still underflow during
estimation, and a band whose estimate becomes exactly zero is reported unavailable. Relative levels are computed as
differences of logarithms, so a positive subnormal band power keeps a finite level. Inputs follow
the rendering kernels' array rules; they are never mutated. Invalid inputs raise ``ValueError``.
"""

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable

BAND_INDICES = tuple(range(-14, 12))
THIRD_OCTAVE_BANDS = tuple(
    (1000.0 * 10.0 ** (x / 10.0) * 10.0 ** (-1.0 / 20.0), 1000.0 * 10.0 ** (x / 10.0) * 10.0 ** (1.0 / 20.0))
    for x in BAND_INDICES
)
WELCH_WINDOW = "hann"  # scipy.signal.get_window default fftbins=True: periodic Hann
WELCH_NPERSEG = 32_768
WELCH_NOVERLAP = 16_384
WELCH_DETREND = False
WELCH_SCALING = "density"
WELCH_AVERAGE = "mean"
RANGE_UNIT = "dB re FS^2 (Welch)"
RELATIVE_UNIT = "dB"

SHORT_INPUT = f"fewer than {WELCH_NPERSEG} frames: no complete Welch segment"
NO_SIGNAL_POWER = "no signal power in the band grid (silence or below float64 resolution)"
ZERO_BAND_POWER = "zero band power at float64 resolution"

_CHANNEL_COUNTS = (1, 2)

BandResult = MeasuredScalar | Unavailable


@dataclass(frozen=True)
class BandSpectrum:
    """Range level and the 26 relative band levels, in ``THIRD_OCTAVE_BANDS`` order (adapter-local)."""

    range_level: BandResult
    relative_levels: tuple[BandResult, ...]


def _require_samples(value: Any) -> np.ndarray:
    if type(value) is not np.ndarray:
        raise ValueError(f"samples must be a numpy.ndarray (not a subclass), got {type(value).__name__}")
    if value.dtype.type is not np.float64 or not value.dtype.isnative:
        raise ValueError(f"samples must have native-endian float64 dtype, got {value.dtype.str}")
    if value.ndim != 2:
        raise ValueError(f"samples must have shape (frames, channels), got {value.shape}")
    if value.shape[0] < 1:
        raise ValueError("samples must contain at least one frame")
    if value.shape[1] not in _CHANNEL_COUNTS:
        raise ValueError(f"samples must have 1 or 2 channels, got {value.shape[1]}")
    if not np.isfinite(value).all():
        raise ValueError("samples must contain only finite values")
    return value


def _require_rate(value: Any) -> float:
    if type(value) is not int or value < 1:
        raise ValueError(f"sample_rate_hz must be a positive built-in int, got {value!r}")
    try:
        return float(value)
    except OverflowError:
        raise ValueError(f"sample_rate_hz {value!r} is outside the float64 range") from None


def _unavailable(reason: str) -> BandSpectrum:
    missing = Unavailable(reason)
    return BandSpectrum(missing, (missing,) * len(THIRD_OCTAVE_BANDS))


def _grid_problem(fs: float) -> str | None:
    if THIRD_OCTAVE_BANDS[-1][1] >= fs / 2.0:
        return f"band grid upper edge {THIRD_OCTAVE_BANDS[-1][1]:.1f} Hz is at or above Nyquist ({fs / 2.0} Hz)"
    df = fs / WELCH_NPERSEG
    for low, high in THIRD_OCTAVE_BANDS:
        if math.ceil(low / df) * df >= high:
            return f"band [{low:.2f}, {high:.2f}) Hz has no Welch bin at {df:.3f} Hz resolution"
    return None


def band_bin_ranges(sample_rate_hz: int) -> tuple[tuple[int, int], ...]:
    """Half-open one-sided bin index range ``[start, stop)`` of every band: bins ``k`` with ``low <= k*df < high``.

    Raises ``ValueError`` when the grid reaches Nyquist or a band has no bin at this sample rate.
    """
    fs = _require_rate(sample_rate_hz)
    problem = _grid_problem(fs)
    if problem is not None:
        raise ValueError(problem)
    df = fs / WELCH_NPERSEG
    ranges = []
    for low, high in THIRD_OCTAVE_BANDS:
        start = math.ceil(low / df)
        while start > 0 and (start - 1) * df >= low:  # guard the division's rounding in both directions
            start -= 1
        while start * df < low:
            start += 1
        stop = math.ceil(high / df)
        while stop > 0 and (stop - 1) * df >= high:
            stop -= 1
        while stop * df < high:
            stop += 1
        ranges.append((start, stop))
    return tuple(ranges)


def band_levels_from_powers(band_powers: np.ndarray, reference_level_db: float) -> BandSpectrum:
    """Levels from 26 nonnegative band powers measured relative to ``10 ** (reference_level_db / 10)``.

    ``reference_level_db`` restores a scale removed before estimation (``20 log10(peak)``); it shifts only the range
    level. Zero total power makes everything unavailable; a zero band makes that band unavailable.
    """
    if type(band_powers) is not np.ndarray or band_powers.dtype != np.float64 or band_powers.shape != (26,):
        raise ValueError("band_powers must be a float64 array of shape (26,)")
    if not np.isfinite(band_powers).all() or (band_powers < 0.0).any():
        raise ValueError("band_powers must be finite and nonnegative")
    if type(reference_level_db) is not int and type(reference_level_db) is not float:
        raise ValueError(f"reference_level_db must be a built-in int or float, got {type(reference_level_db).__name__}")
    try:
        reference = float(reference_level_db)
    except OverflowError:  # a built-in int beyond the float64 range
        raise ValueError(f"reference_level_db {reference_level_db!r} is outside the float64 range") from None
    if not math.isfinite(reference):
        raise ValueError("reference_level_db must be finite")
    try:
        total = math.fsum(float(p) for p in band_powers)
    except OverflowError:  # fsum raises on intermediate overflow
        total = math.inf
    if not math.isfinite(total):
        raise ValueError("the summed band power overflows float64")
    if total == 0.0:
        return _unavailable(NO_SIGNAL_POWER)
    log_total = math.log10(total)
    range_level = 10.0 * log_total + reference
    if not math.isfinite(range_level):
        raise ValueError("the range level is outside the float64 range")
    # Logarithms before subtraction: p / total can round to zero for a positive subnormal p although its level
    # is representable. Only exactly zero bands are unavailable.
    relative = tuple(
        MeasuredScalar(10.0 * (math.log10(float(p)) - log_total), RELATIVE_UNIT)
        if p > 0.0
        else Unavailable(ZERO_BAND_POWER)
        for p in band_powers
    )
    return BandSpectrum(MeasuredScalar(range_level, RANGE_UNIT), relative)


def third_octave_band_spectrum(samples: np.ndarray, sample_rate_hz: int) -> BandSpectrum:
    """Descriptive Welch band spectrum of ``(frames, channels)`` float64 samples; see the module docstring."""
    x = _require_samples(samples)
    fs = _require_rate(sample_rate_hz)
    if x.shape[0] < WELCH_NPERSEG:
        return _unavailable(SHORT_INPUT)
    problem = _grid_problem(fs)
    if problem is not None:
        return _unavailable(problem)
    peak = float(np.max(np.abs(x)))
    if peak == 0.0:
        return _unavailable(NO_SIGNAL_POWER)
    # Import only on actual spectral estimation: level-only file analysis stays NumPy-only at startup.
    import scipy.signal

    # The largest scaled magnitude is exactly 1; underflow of negligible products to zero is harmless and is
    # handled locally, whatever the caller's NumPy error policy.
    with np.errstate(under="ignore", divide="ignore", invalid="ignore", over="ignore"):
        scaled = x / peak
        _freqs, psd = scipy.signal.welch(
            scaled,
            fs=fs,
            window=WELCH_WINDOW,
            nperseg=WELCH_NPERSEG,
            noverlap=WELCH_NOVERLAP,
            nfft=WELCH_NPERSEG,
            detrend=WELCH_DETREND,
            return_onesided=True,
            scaling=WELCH_SCALING,
            axis=0,
            average=WELCH_AVERAGE,
        )
        mean_psd = np.mean(psd, axis=1)
    if not np.isfinite(mean_psd).all():
        raise ValueError("the Welch estimate is not finite")
    df = fs / WELCH_NPERSEG
    powers = np.array(
        [math.fsum(float(v) for v in mean_psd[start:stop]) * df for start, stop in band_bin_ranges(sample_rate_hz)],
        dtype=np.float64,
    )
    return band_levels_from_powers(powers, 20.0 * math.log10(peak))
