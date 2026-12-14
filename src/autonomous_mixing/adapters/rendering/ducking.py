"""D0 Kick-controlled Bass band ducking kernel (dynamic-EQ plan §10, 2026-12-13; not yet used by any record or runtime).

A fixed bell cut of the Bass and the dry Bass are mixed by a weight ``w`` in [0, 1] that a smoothed Kick gate
drives: ``out = Bass + w * (BellCut(Bass) - Bass)``. It is a documented offline sidechain-style effect. It does not
reconstruct Fruity Peak Controller, any DAW link formula or a private reference sound, and it is not a masking
detector. Synthetic tests check the numerical contract only; no musical quality is claimed.

Detector ``trailing-rms-gate-one-pole@1``:

- The Kick power is the mean of squares over its channels (no mono sum).
- A causal trailing rectangular window of ``round(detector_window_s * fs)`` frames (at least one) sums the power.
  Frames before the clip start count as zeros, and the sum is divided by the full window length.
- The gate is 1 where that windowed power is at least ``10 ** (threshold_dbfs / 10)``, otherwise 0.
- The weight follows the gate: ``w[n] = a * w[n - 1] + (1 - a) * gate[n]`` from ``w[-1] = 0``, with
  ``a = exp(-1 / (attack_s * fs))`` while the gate exceeds the weight and ``exp(-1 / (release_s * fs))`` otherwise.
  A time of zero gives ``a = 0``, so the weight follows the gate at once. A time constant is the time to cover
  1 - 1/e of a step.
- There is no look-ahead and no clip extension. The recursion is evaluated in closed form per constant-gate run,
  which is mathematically equal to the frame recursion. Run time grows with the number of gate runs.

The window power uses cumulative sums. Their rounding can give tiny negative sums for silent stretches, which stay
below every positive threshold, so no numerical floor is applied. All parameters are required and caller-supplied;
none is a musical default. Exact endpoints: ``w == 0`` frames return the dry Bass and ``w == 1`` frames return the
bell cut, both bit for bit. ``depth_db == 0`` returns a bit-identical copy of the Bass without filtering.
"""

import math
from dataclasses import dataclass

import numpy as np

from autonomous_mixing.adapters.rendering.dsp import _require_real, _require_samples, apply_bell_eq


@dataclass(frozen=True)
class DuckingResult:
    """Adapter-local result: a new output array and the read-only per-frame weight that produced it."""

    output: np.ndarray
    weight: np.ndarray


def _require_sample_rate(value) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"sample_rate_hz must be a positive built-in int, got {value!r}")
    return value


def _require_time(value, field: str, *, allow_zero: bool) -> float:
    seconds = _require_real(value, field)
    if seconds < 0 or (seconds == 0 and not allow_zero):
        raise ValueError(f"{field} must be {'non-negative' if allow_zero else 'positive'}, got {value!r}")
    return seconds


def _coefficient(seconds: float, fs: int) -> float:
    span = seconds * fs
    return 0.0 if span == 0 else math.exp(-1.0 / span)


def _threshold_power(threshold_dbfs) -> float:
    level = _require_real(threshold_dbfs, "threshold_dbfs")
    try:
        power = 10.0 ** (level / 10.0)
    except OverflowError:
        raise ValueError(f"threshold_dbfs {level!r} gives a power outside the float64 range") from None
    if not math.isfinite(power) or power <= 0.0:
        raise ValueError(f"threshold_dbfs {level!r} gives no positive finite power")
    return power


def ducking_weight(
    kick: np.ndarray,
    *,
    sample_rate_hz: int,
    threshold_dbfs: float,
    detector_window_s: float,
    attack_s: float,
    release_s: float,
) -> np.ndarray:
    """Return the read-only per-frame weight in [0, 1] of detector ``trailing-rms-gate-one-pole@1``."""
    samples = _require_samples(kick, "kick")
    fs = _require_sample_rate(sample_rate_hz)
    threshold = _threshold_power(threshold_dbfs)
    window_s = _require_time(detector_window_s, "detector_window_s", allow_zero=False)
    up = _coefficient(_require_time(attack_s, "attack_s", allow_zero=True), fs)
    down = _coefficient(_require_time(release_s, "release_s", allow_zero=True), fs)
    window = round(window_s * fs)
    if window < 1:
        raise ValueError(f"detector_window_s {window_s!r} is shorter than one frame at {fs} Hz")

    frames = samples.shape[0]
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        power = np.mean(np.square(samples), axis=1)
        cumulative = np.concatenate(([0.0], np.cumsum(power)))
    ends = np.arange(1, frames + 1)
    sums = cumulative[ends] - cumulative[np.maximum(ends - window, 0)]
    if not np.isfinite(sums).all():
        raise ValueError("kick power overflows the float64 range")
    gate = (sums / window >= threshold).astype(np.float64)

    weight = np.empty(frames, dtype=np.float64)
    starts = np.flatnonzero(np.concatenate(([True], gate[1:] != gate[:-1])))
    bounds = np.append(starts, frames)
    previous = 0.0
    with np.errstate(under="ignore"):
        for start, stop in zip(bounds[:-1], bounds[1:], strict=True):
            target = gate[start]
            a = up if target > previous else down
            if a == 0.0 or previous == target:
                weight[start:stop] = target
            else:
                decay = np.power(a, np.arange(1, stop - start + 1, dtype=np.float64))
                weight[start:stop] = target + (previous - target) * decay
            previous = weight[stop - 1]
    weight.flags.writeable = False
    return weight


def duck_band(
    kick: np.ndarray,
    bass: np.ndarray,
    *,
    sample_rate_hz: int,
    centre_frequency_hz: float,
    q: float,
    depth_db: float,
    threshold_dbfs: float,
    detector_window_s: float,
    attack_s: float,
    release_s: float,
) -> DuckingResult:
    """Duck the Bass band around ``centre_frequency_hz`` by up to ``depth_db`` while the Kick gate is open.

    Kick and Bass are equally long, independently mono or stereo; every Bass channel gets the same weight.
    Neither input is modified.
    """
    target = _require_samples(bass, "bass")
    control = _require_samples(kick, "kick")
    if control.shape[0] != target.shape[0]:
        raise ValueError(f"kick has {control.shape[0]} frames, bass has {target.shape[0]}")
    depth = _require_real(depth_db, "depth_db")
    if depth < 0:
        raise ValueError(f"depth_db must be non-negative, got {depth_db!r}")
    weight = ducking_weight(
        control,
        sample_rate_hz=sample_rate_hz,
        threshold_dbfs=threshold_dbfs,
        detector_window_s=detector_window_s,
        attack_s=attack_s,
        release_s=release_s,
    )
    cut = apply_bell_eq(target, centre_frequency_hz=centre_frequency_hz, gain_db=-depth, q=q,
                        sample_rate_hz=sample_rate_hz)  # fmt: skip
    if depth == 0:
        return DuckingResult(cut, weight)  # apply_bell_eq returns a bit-identical copy at zero gain
    w = weight[:, None]
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        mixed = target + w * (cut - target)
    output = np.where(w == 1.0, cut, np.where(w == 0.0, target, mixed))
    if not np.isfinite(output).all():
        raise ValueError("ducked output overflows the float64 range")
    return DuckingResult(np.ascontiguousarray(output, dtype=np.float64), weight)
