"""MB1-A synthetic numerical contracts, not musical validation."""

import math

import numpy as np
import pytest

from autonomous_mixing.adapters.dsp_analysis.descriptive import (
    persistence,
    spectral_values,
    summarize,
    time_values,
    window_spans,
)
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable


def number(result):
    assert isinstance(result, MeasuredScalar), result
    return result.value


@pytest.mark.parametrize("sign", [1.0, -1.0])
def test_identical_and_antiphase_channels_are_not_silence(sign):
    x = np.array([0.5, -0.5, 0.25, -0.25], dtype=np.float64)
    v = time_values(np.column_stack((x, sign * x)))
    assert number(v["silent"]) == 0
    assert number(v["lr_correlation"]) == sign
    assert number(v["mid_fraction"]) == (1.0 if sign > 0 else 0.0)
    assert number(v["side_fraction"]) == (0.0 if sign > 0 else 1.0)
    assert number(v["mono_power_ratio"]) == (1.0 if sign > 0 else 0.0)
    if sign < 0:
        assert number(v["exact_mono_cancellation"]) == 1
        assert isinstance(v["mono_ratio_db"], Unavailable)
    else:
        assert number(v["mono_ratio_db"]) == pytest.approx(0.0, abs=1e-14)
    assert isinstance(v["sm_db"], Unavailable)


def test_stereo_independent_reference_energy_correlation_and_crest():
    x = np.array([[0.2, 0.7], [-0.3, 0.1], [0.5, -0.4], [-0.1, -0.8]], dtype=np.float64)
    before = x.copy()
    v = time_values(x)
    m = (x[:, 0] + x[:, 1]) / math.sqrt(2)
    s = (x[:, 0] - x[:, 1]) / math.sqrt(2)
    assert number(v["mid_power_fs2"]) == pytest.approx(np.mean(m * m))
    assert number(v["side_power_fs2"]) == pytest.approx(np.mean(s * s))
    assert number(v["lr_correlation"]) == pytest.approx(np.corrcoef(x.T)[0, 1])
    assert number(v["crest_db"]) == pytest.approx(20 * math.log10(np.max(abs(x)) / math.sqrt(np.mean(x * x))))
    assert number(v["mono_power_ratio"]) == pytest.approx(np.mean(np.mean(x, axis=1) ** 2) / np.mean(x * x))
    assert np.array_equal(x, before)


@pytest.mark.parametrize("scale", [1.0, 1e150, 1e-150])
def test_swap_and_gain_invariants(scale):
    x = np.array([[0.2, 0.7], [-0.3, 0.1], [0.5, -0.4], [-0.1, -0.8]], dtype=np.float64)
    a, b, c = time_values(x), time_values(x[:, ::-1].copy()), time_values(x * scale)
    for key in ("lr_correlation", "mid_fraction", "side_fraction", "mono_power_ratio", "mono_ratio_db", "sm_db"):
        assert number(a[key]) == pytest.approx(number(b[key]))
        assert number(a[key]) == pytest.approx(number(c[key]))
    assert number(a["lr_db"]) == pytest.approx(-number(b["lr_db"]))
    assert number(c["rms_dbfs"]) == pytest.approx(number(a["rms_dbfs"]) + 20 * math.log10(scale))


def test_empty_silent_mono_dc_and_one_sided_are_explicit():
    assert all(isinstance(v, Unavailable) for v in time_values(np.empty((0, 2))).values())
    silent = time_values(np.zeros((8, 2)))
    assert number(silent["silent"]) == 1 and number(silent["mid_zero"]) == 1
    assert number(silent["exact_mono_cancellation"]) == 0
    assert isinstance(silent["mono_power_ratio"], Unavailable)
    mono = time_values(np.ones((8, 1)))
    assert isinstance(mono["lr_correlation"], Unavailable)
    assert mono["lr_correlation"].reason == "not_applicable_mono"
    dc = time_values(np.ones((8, 2)))
    assert dc["lr_correlation"].reason == "zero_channel_variance"
    one = time_values(np.column_stack((np.ones(8), np.zeros(8))))
    assert number(one["right_silent"]) == 1 and number(one["left_silent"]) == 0
    assert number(one["mono_power_ratio"]) == pytest.approx(0.5)
    assert isinstance(one["lr_db"], Unavailable)


@pytest.mark.parametrize("scale", [np.nextafter(0.0, 1.0), 1e-250, 1e250, np.finfo(float).max])
def test_extreme_scales_do_not_overflow_or_invent_zero_power(scale):
    x = np.array([[scale, scale], [-scale, -scale]], dtype=np.float64)
    with np.errstate(all="raise"):
        v = time_values(x)
    assert number(v["rms_dbfs"]) == pytest.approx(20 * math.log10(scale))
    assert number(v["mid_fraction"]) == 1.0
    assert number(v["mono_power_ratio"]) == 1.0
    assert isinstance(v["mid_power_fs2"], Unavailable)
    assert number(v["side_power_fs2"]) == 0.0


def test_tiny_but_nonzero_channel_is_not_silence_or_zero_variance():
    x = np.array([[1.0, 1e-250], [-1.0, -1e-250]], dtype=np.float64)
    v = time_values(x)
    assert number(v["right_silent"]) == 0
    assert number(v["lr_correlation"]) == 1.0
    assert number(v["lr_db"]) == pytest.approx(5000.0)


@pytest.mark.parametrize(
    "x",
    [
        np.zeros(8),
        np.zeros((4, 3)),
        np.zeros((4, 2), dtype=np.float32),
        np.array([[np.inf, 0.0]]),
        np.array([[np.nan, 0.0]]),
    ],
)
def test_bad_samples_refused(x):
    with pytest.raises(ValueError):
        time_values(x)


def test_windows_tail_and_inverse_cdf_summaries():
    assert window_spans(2047, 2048, 512) == ()
    assert window_spans(2561, 2048, 512) == ((0, 2048), (512, 2560))
    values = (MeasuredScalar(3.0, "dB"), Unavailable("missing"), MeasuredScalar(1.0, "dB"), MeasuredScalar(2.0, "dB"))
    s = summarize(values)
    assert s.total == 4 and s.available == 3 and s.unavailable == 1
    assert [number(x) for x in s.quantiles] == [1.0, 2.0, 3.0]
    assert all(isinstance(v, Unavailable) for v in summarize(()).quantiles)
    with pytest.raises(ValueError):
        summarize((MeasuredScalar(1.0, "dB"), MeasuredScalar(2.0, "Hz")))


def test_persistence_keeps_unknown_and_uses_union_not_window_sum():
    values = tuple(Unavailable("missing") if x is None else MeasuredScalar(x, "dB") for x in (2.0, 3.0, None, 4.0, 1.0))
    p = persistence(values, threshold=MeasuredScalar(1.0, "dB"), window=32768, hop=16384)
    assert (p.total, p.marked, p.unknown) == (5, 3, 1)
    assert (p.fraction_lower, p.fraction_upper) == (0.6, 0.8)
    assert p.runs == ((0, 49152), (49152, 81920))
    assert p.longest_frames == 49152
    assert persistence((), threshold=MeasuredScalar(1.0, "dB"), window=8, hop=4).fraction_lower is None
    with pytest.raises(ValueError):
        persistence(values, threshold=float("nan"), window=8, hop=4)


def test_periodogram_values_match_independent_scipy_calculation():
    from scipy.signal import periodogram

    from autonomous_mixing.adapters.dsp_analysis.band_spectrum import THIRD_OCTAVE_BANDS

    rate = 44100
    t = np.arange(32768) / rate
    # Broadband support avoids comparing near-zero leakage at ~-200 dB where FFT scaling roundoff dominates.
    x = np.column_stack((0.3 * np.sin(2 * np.pi * 1000 * t), 0.2 * np.sin(2 * np.pi * 1100 * t)))
    x += np.random.default_rng(7).normal(size=x.shape) * 0.01
    f, p = periodogram(
        x, fs=rate, window="hann", nfft=32768, detrend=False, return_onesided=True, scaling="density", axis=0
    )
    powers = np.array(
        [np.sum(p[(f >= lo) & (f < hi)], axis=0).mean() * (rate / 32768) for lo, hi in THIRD_OCTAVE_BANDS]
    )
    v = spectral_values(x, rate, periodogram=True)
    for i, power in enumerate(powers):
        assert number(v["band_level_db"][i]) == pytest.approx(10 * math.log10(power), abs=1e-9)
        assert number(v["relative_band_db"][i]) == pytest.approx(10 * math.log10(power / powers.sum()), abs=1e-9)
    assert isinstance(v["contrast_db"][0], Unavailable) and isinstance(v["contrast_db"][-1], Unavailable)
    assert number(v["contrast_db"][12]) == pytest.approx(
        10 * math.log10(powers[12]) - 5 * (math.log10(powers[11]) + math.log10(powers[13])), abs=1e-9
    )


def test_spectral_mono_antiphase_short_and_missing_grid():
    t = np.arange(32768) / 44100
    a = np.sin(2 * np.pi * 1000 * t)
    v = spectral_values(np.column_stack((a, -a)), 44100, periodogram=True)
    assert all(number(x) == 0 for x in v["mono_band_ratio"])
    short = spectral_values(np.ones((32767, 2)), 44100, periodogram=True)
    assert all(isinstance(x, Unavailable) for seq in short.values() for x in seq)
    low = spectral_values(np.ones((32768, 2)), 8000, periodogram=True)
    assert all(isinstance(x, Unavailable) for seq in low.values() for x in seq)


def test_spectrum_gain_invariance_and_welch_vs_single_window_identity():
    x = np.random.default_rng(42).normal(size=(65536, 2)) * 0.01
    a = spectral_values(x, 44100)
    b = spectral_values(x * 2.0, 44100)
    for key in ("mono_band_ratio", "relative_band_db", "contrast_db"):
        for av, bv in zip(a[key], b[key], strict=True):
            if isinstance(av, MeasuredScalar):
                assert number(av) == pytest.approx(number(bv), abs=1e-11)
    assert all(isinstance(x, Unavailable) for seq in spectral_values(x, 44100, periodogram=True).values() for x in seq)


def test_persistence_requires_threshold_unit_and_keeps_db_units_separate():
    with pytest.raises(ValueError, match="unit"):
        persistence((MeasuredScalar(2.0, "Hz"),), threshold=MeasuredScalar(1.0, "dB"), window=8, hop=4)


def test_exact_input_precision_does_not_create_false_mono_cancellation():
    a = 1.0
    b = -np.nextafter(1.0, 0.0)
    v = time_values(np.array([[a, b], [-a, -b]], dtype=np.float64))
    assert number(v["exact_mono_cancellation"]) == 0
    assert number(v["mono_power_ratio"]) > 0


def test_constant_large_dc_does_not_overflow_correlation_or_erase_channel_flags():
    x = np.full((2048, 2), np.finfo(float).max, dtype=np.float64)
    with np.errstate(all="raise"):
        v = time_values(x)
    assert isinstance(v["lr_correlation"], Unavailable)
    assert number(v["silent"]) == 0
    assert number(v["side_zero"]) == 1
