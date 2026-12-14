"""D1 descriptive measurements conditioned on the unsmoothed control gate."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

from autonomous_mixing.adapters.dsp_analysis.levels import LevelResult, _require_samples, sample_rms_dbfs
from autonomous_mixing.core.records.ducking import DuckingDetector, DuckingProfile


@dataclass(frozen=True)
class DuckingMeasurements:
    """Same gate and band definition for the before and after target stems."""

    activation_fraction: float
    gate_open_band_rms: LevelResult
    gate_closed_band_rms: LevelResult
    full_clip_rms: LevelResult


def control_gate(control: np.ndarray, sample_rate_hz: int, profile: DuckingProfile) -> np.ndarray:
    """Measure the causal trailing power gate before attack/release smoothing."""
    control = _require_samples(control)
    if type(sample_rate_hz) is not int or sample_rate_hz <= 0 or not len(control):
        raise ValueError("the gate requires a positive integer sample rate and nonempty control audio")
    if profile.detector is not DuckingDetector.TRAILING_RMS_GATE_ONE_POLE_V1:
        raise ValueError("unsupported ducking detector")
    span = profile.detector_window_s * sample_rate_hz
    if not math.isfinite(span) or round(span) < 1:
        raise ValueError("detector window cannot be represented in frames")
    window = round(span)
    try:
        threshold = 10.0 ** (profile.threshold_dbfs / 10.0)
    except OverflowError as error:
        raise ValueError("detector threshold cannot be represented as power") from error
    if not math.isfinite(threshold) or threshold <= 0.0:
        raise ValueError("detector threshold cannot be represented as positive finite power")

    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        frame_power = np.mean(np.square(control), axis=1)
        cumulative = np.cumsum(frame_power)
        trailing = cumulative.copy()
        if window < len(trailing):
            trailing[window:] -= cumulative[:-window]
    if not np.isfinite(trailing).all():
        raise ValueError("control power cannot be represented")
    return trailing / window >= threshold


def control_weight(control: np.ndarray, sample_rate_hz: int, profile: DuckingProfile) -> np.ndarray:
    """Reconstruct the applied envelope independently of the render kernel.

    A run of ones uses the attack coefficient and a run of zeros the release
    coefficient. A first-order filter carries the last output into the next
    run. Gate-conditioned metrics still use the unsmoothed gate.
    """
    gate = control_gate(control, sample_rate_hz, profile)
    coefficients = tuple(
        math.exp(-1.0 / (duration * sample_rate_hz)) if duration * sample_rate_hz > 0 else 0.0
        for duration in (profile.release_s, profile.attack_s)
    )
    weight = np.empty(len(gate), dtype=np.float64)
    edges = np.r_[0, np.flatnonzero(gate[1:] != gate[:-1]) + 1, len(gate)]
    previous = 0.0
    for start, stop in zip(edges[:-1], edges[1:], strict=True):
        a = coefficients[int(gate[start])]
        segment, _ = lfilter((1.0 - a,), (1.0, -a), gate[start:stop], zi=(a * previous,))
        weight[start:stop] = segment
        previous = segment[-1]
    return weight


def measure_ducking(
    control: np.ndarray, target: np.ndarray, sample_rate_hz: int, profile: DuckingProfile
) -> DuckingMeasurements:
    """Measure a fixed Butterworth analysis band with f_high-f_low = centre / Q.

    Its geometric centre is the profile frequency. Filter the continuous stem
    once before splitting frames by the raw gate. The analysis band describes
    signal energy and is independent of the bell gain and smoothing envelope.
    """
    target = _require_samples(target)
    gate = control_gate(control, sample_rate_hz, profile)
    if len(target) != len(gate):
        raise ValueError("control and target must cover the same frames")
    centre = profile.centre_frequency_hz
    half_width = centre / profile.q / 2.0
    high = math.hypot(centre, half_width) + half_width
    low = centre * (centre / high)
    if not 0.0 < low < high < sample_rate_hz / 2.0:
        raise ValueError("analysis band must lie strictly inside Nyquist")
    coefficients = butter(2, (low, high), btype="bandpass", fs=sample_rate_hz, output="sos")
    band = sosfilt(coefficients, target, axis=0)
    return DuckingMeasurements(
        float(np.mean(gate)),
        sample_rms_dbfs(band[gate]),
        sample_rms_dbfs(band[~gate]),
        sample_rms_dbfs(target),
    )
