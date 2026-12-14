"""MB1-A native-channel descriptive kernels; no diagnosis, activity threshold or perceptual claim.

Finite float64 arrays only. Ratios use scaled powers/logs; unrepresentable raw FS² is unavailable,
never a fabricated zero. Spectral work remains lazy and reuses the unchanged existing estimator.
"""

import math
from dataclasses import dataclass

import numpy as np

from autonomous_mixing.adapters.dsp_analysis.band_spectrum import (
    NO_SIGNAL_POWER,
    THIRD_OCTAVE_BANDS,
    ZERO_BAND_POWER,
    third_octave_band_spectrum,
)
from autonomous_mixing.adapters.dsp_analysis.levels import sample_peak_dbfs, sample_rms_dbfs
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable

SHORT_WINDOW, SHORT_HOP, LONG_WINDOW, LONG_HOP = 2048, 512, 32768, 16384
TIME_UNITS = {
    "rms_dbfs": "dBFS",
    "peak_dbfs": "dBFS",
    "crest_db": "dB",
    "silent": "boolean",
    "lr_correlation": "ratio",
    "mid_power_fs2": "FS^2",
    "side_power_fs2": "FS^2",
    "mid_fraction": "ratio",
    "side_fraction": "ratio",
    "sm_db": "dB",
    "lr_db": "dB",
    "mono_power_ratio": "ratio",
    "mono_ratio_db": "dB",
    "mono_peak_dbfs": "dBFS",
    "left_silent": "boolean",
    "right_silent": "boolean",
    "mid_zero": "boolean",
    "side_zero": "boolean",
    "exact_mono_cancellation": "boolean",
}
SPECTRAL_UNITS = {
    "band_level_db": "dB re FS^2 (Welch)",
    "relative_band_db": "dB",
    "contrast_db": "dB",
    "mono_band_ratio": "ratio",
}


def _samples(x):
    if type(x) is not np.ndarray or x.dtype != np.float64 or not x.dtype.isnative:
        raise ValueError("samples must be a native float64 ndarray")
    if x.ndim != 2 or x.shape[1] not in (1, 2) or not np.isfinite(x).all():
        raise ValueError("samples must be finite (frames, one or two channels)")
    return x


def _value(value, unit):
    if not math.isfinite(value):
        return Unavailable("unrepresentable_result")
    return MeasuredScalar(float(value), unit)


def _raw_power(scale, power, exact_zero):
    if exact_zero:
        return MeasuredScalar(0.0, "FS^2")
    if power <= 0:
        return Unavailable("unrepresentable_nonzero_power")
    mantissa, exponent = math.frexp(scale)
    try:
        value = math.ldexp(mantissa * mantissa * power, 2 * exponent)
    except OverflowError:
        return Unavailable("unrepresentable_nonzero_power")
    if value == 0 or not math.isfinite(value):
        return Unavailable("unrepresentable_nonzero_power")
    return MeasuredScalar(value, "FS^2")


def _scaled_log_power(x):
    peak = float(np.max(np.abs(x)))
    if peak == 0:
        return None
    with np.errstate(under="ignore"):
        power = float(np.mean(np.square(x / peak)))
    return 20 * math.log10(peak) + 10 * math.log10(power)


def time_values(samples):
    x = _samples(samples)
    if not len(x):
        return {key: Unavailable("empty_time_selection") for key in TIME_UNITS}
    rms, peak = sample_rms_dbfs(x), sample_peak_dbfs(x)
    silent = not bool(np.any(x))
    values = {
        "rms_dbfs": rms,
        "peak_dbfs": peak,
        "silent": MeasuredScalar(float(silent), "boolean"),
        "crest_db": _value(peak.value - rms.value, "dB")
        if isinstance(rms, MeasuredScalar)
        else Unavailable("silent_signal"),
    }
    if x.shape[1] == 1:
        return {key: values.get(key, Unavailable("not_applicable_mono")) for key in TIME_UNITS}
    left, r = x[:, 0], x[:, 1]
    left_zero, right_zero = not bool(np.any(left)), not bool(np.any(r))
    mid_zero = bool(np.all(left == -r))
    side_zero = bool(np.array_equal(left, r))
    values.update(
        {
            key: MeasuredScalar(float(value), "boolean")
            for key, value in (
                ("left_silent", left_zero),
                ("right_silent", right_zero),
                ("mid_zero", mid_zero),
                ("side_zero", side_zero),
                ("exact_mono_cancellation", mid_zero and not silent),
            )
        }
    )
    # Independent channel scaling preserves correlation when one channel is extremely quiet.
    if left_zero or right_zero:
        values["lr_correlation"] = Unavailable("zero_channel_variance")
    else:
        with np.errstate(under="ignore"):
            lc = left / float(np.max(np.abs(left)))
            rc = r / float(np.max(np.abs(r)))
            lc = lc - float(np.mean(lc))
            rc = rc - float(np.mean(rc))
            lp = float(np.sum(lc * lc))
            rp = float(np.sum(rc * rc))
        if lp == 0 or rp == 0:
            values["lr_correlation"] = Unavailable("zero_channel_variance")
        elif np.array_equal(lc, rc):
            values["lr_correlation"] = MeasuredScalar(1.0, "ratio")
        elif np.array_equal(lc, -rc):
            values["lr_correlation"] = MeasuredScalar(-1.0, "ratio")
        else:
            correlation = float(np.dot(lc, rc) / math.sqrt(lp) / math.sqrt(rp))
            values["lr_correlation"] = (
                _value(correlation, "ratio")
                if -1 <= correlation <= 1
                else Unavailable("numerically_inconsistent_correlation")
            )
    logs = (_scaled_log_power(left), _scaled_log_power(r))
    values["lr_db"] = (
        _value(logs[0] - logs[1], "dB") if all(v is not None for v in logs) else Unavailable("zero_channel_power")
    )
    scale = float(np.max(np.abs(x)))
    if scale == 0:
        for key in ("mid_power_fs2", "side_power_fs2"):
            values[key] = MeasuredScalar(0.0, "FS^2")
        for key in ("mid_fraction", "side_fraction", "sm_db", "mono_power_ratio", "mono_ratio_db", "mono_peak_dbfs"):
            values[key] = Unavailable("silent_source")
        return {key: values[key] for key in TIME_UNITS}
    with np.errstate(under="ignore"):
        scaled = x / scale
        # Half sums avoid overflow before normalization. sqrt(2) restores the orthonormal M/S convention.
        mono = (scaled[:, 0] + scaled[:, 1]) / 2
        side = (scaled[:, 0] - scaled[:, 1]) / 2
        pm = float(np.mean(mono * mono))
        ps = float(np.mean(side * side))
        avg = float(np.mean(scaled * scaled))
    values["mid_power_fs2"] = _raw_power(scale, 2 * pm, mid_zero)
    values["side_power_fs2"] = _raw_power(scale, 2 * ps, side_zero)
    total = pm + ps
    for key, power, zero in (("mid_fraction", pm, mid_zero), ("side_fraction", ps, side_zero)):
        values[key] = (
            _value(power / total, "ratio") if power > 0 or zero else Unavailable("unrepresentable_nonzero_power")
        )
    values["sm_db"] = (
        _value(10 * (math.log10(ps) - math.log10(pm)), "dB")
        if ps > 0 and pm > 0
        else Unavailable("zero_or_unrepresentable_ms_power")
    )
    values["mono_power_ratio"] = (
        _value(pm / avg, "ratio") if pm > 0 or mid_zero else Unavailable("unrepresentable_nonzero_power")
    )
    values["mono_ratio_db"] = (
        _value(10 * (math.log10(pm) - math.log10(avg)), "dB")
        if pm > 0
        else Unavailable("exact_mono_cancellation" if mid_zero else "unrepresentable_nonzero_power")
    )
    mp = float(np.max(np.abs(mono)))
    values["mono_peak_dbfs"] = (
        _value(20 * (math.log10(scale) + math.log10(mp)), "dBFS")
        if mp > 0
        else Unavailable("exact_mono_cancellation" if mid_zero else "unrepresentable_nonzero_power")
    )
    return {key: values[key] for key in TIME_UNITS}


def spectral_values(samples, rate, *, periodogram=False):
    x = _samples(samples)
    if type(rate) is not int or rate < 1:
        raise ValueError("sample rate must be a positive integer")

    def missing(reason):
        return {key: tuple(Unavailable(reason) for _ in THIRD_OCTAVE_BANDS) for key in SPECTRAL_UNITS}

    if periodogram and len(x) != LONG_WINDOW:
        return missing("periodogram_requires_exactly_32768_frames")
    if len(x) < LONG_WINDOW:
        return missing("fewer_than_32768_frames")
    scale = float(np.max(np.abs(x)))
    if scale == 0:
        return missing("silent_source")
    with np.errstate(under="ignore"):
        normalized = x / scale
    # One Welch segment is the same modified periodogram; distinct metric identity is assigned by the file adapter.
    native = third_octave_band_spectrum(normalized, rate)
    full = native.range_level
    if isinstance(full, Unavailable):
        return missing(full.reason)
    levels = tuple(
        _value(full.value + b.value + 20 * math.log10(scale), "dB re FS^2 (Welch)")
        if isinstance(b, MeasuredScalar)
        else b
        for b in native.relative_levels
    )
    contrast = []
    for i, value in enumerate(levels):
        if i in (0, len(levels) - 1):
            contrast.append(Unavailable("missing_two_sided_neighborhood"))
        elif all(isinstance(v, MeasuredScalar) for v in levels[i - 1 : i + 2]):
            # Halving separately avoids overflow in the sum of two finite operands.
            contrast.append(_value(value.value - levels[i - 1].value / 2 - levels[i + 1].value / 2, "dB"))
        else:
            contrast.append(Unavailable("unavailable_neighbor_power"))
    if x.shape[1] == 1:
        ratios = tuple(Unavailable("not_applicable_mono") for _ in levels)
    else:
        mono = ((normalized[:, 0] + normalized[:, 1]) / 2)[:, None]
        folded = third_octave_band_spectrum(mono, rate)
        ratios = []
        for a, b in zip(native.relative_levels, folded.relative_levels, strict=True):
            if isinstance(a, Unavailable):
                ratios.append(Unavailable("unavailable_native_band_power"))
            elif isinstance(b, Unavailable) and b.reason in (ZERO_BAND_POWER, NO_SIGNAL_POWER):
                ratios.append(MeasuredScalar(0.0, "ratio"))
            elif isinstance(b, Unavailable) or isinstance(folded.range_level, Unavailable):
                ratios.append(Unavailable("unavailable_mono_band_power"))
            else:
                delta = (folded.range_level.value + b.value) - (full.value + a.value)
                try:
                    ratio = 10 ** (delta / 10)
                except OverflowError:
                    ratio = math.inf
                ratios.append(_value(ratio, "ratio") if ratio > 0 else Unavailable("unrepresentable_nonzero_ratio"))
        ratios = tuple(ratios)
    return dict(
        band_level_db=levels,
        relative_band_db=native.relative_levels,
        contrast_db=tuple(contrast),
        mono_band_ratio=ratios,
    )


def window_spans(frames, window, hop):
    if any(type(x) is not int for x in (frames, window, hop)) or frames < 0 or window < 1 or hop < 1:
        raise ValueError("invalid integer window geometry")
    return tuple((start, start + window) for start in range(0, max(0, frames - window + 1), hop))


@dataclass(frozen=True)
class SeriesSummary:
    total: int
    available: int
    unavailable: int
    quantiles: tuple


def summarize(values):
    values = tuple(values)
    if any(not isinstance(v, (MeasuredScalar, Unavailable)) for v in values):
        raise ValueError("invalid series result")
    available = tuple(v for v in values if isinstance(v, MeasuredScalar))
    units = {v.unit for v in available}
    if len(units) > 1:
        raise ValueError("series has mixed units")
    ordered = sorted(v.value for v in available)
    qs = (
        tuple(
            MeasuredScalar(ordered[max(0, math.ceil(p * len(ordered)) - 1)], next(iter(units))) for p in (0.1, 0.5, 0.9)
        )
        if ordered
        else tuple(Unavailable("no_available_windows") for _ in range(3))
    )
    return SeriesSummary(len(values), len(available), len(values) - len(available), qs)


@dataclass(frozen=True)
class Persistence:
    total: int
    marked: int
    unknown: int
    fraction_lower: float | None
    fraction_upper: float | None
    runs: tuple
    longest_frames: int


def persistence(values, *, threshold, window, hop):
    values = tuple(values)
    if not isinstance(threshold, MeasuredScalar):
        raise ValueError("threshold must be an explicit finite MeasuredScalar with a unit")
    if any(isinstance(v, MeasuredScalar) and v.unit != threshold.unit for v in values):
        raise ValueError("threshold unit differs from series unit")
    window_spans(0, window, hop)
    summarize(values)  # checks types/units; caller retains threshold unit with the registered series metric
    marked = unknown = 0
    runs = []
    start = stop = None
    for i, v in enumerate(values):
        yes = isinstance(v, MeasuredScalar) and v.value > threshold.value
        unknown += isinstance(v, Unavailable)
        if yes:
            marked += 1
            if start is None:
                start = i * hop
            elif i * hop > stop:
                runs.append((start, stop))
                start = i * hop
            stop = i * hop + window
        elif start is not None:
            runs.append((start, stop))
            start = stop = None
    if start is not None:
        runs.append((start, stop))
    n = len(values)
    return Persistence(
        n,
        marked,
        unknown,
        marked / n if n else None,
        (marked + unknown) / n if n else None,
        tuple(runs),
        max((b - a for a, b in runs), default=0),
    )
