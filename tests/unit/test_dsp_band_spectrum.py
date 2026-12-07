"""Tests for the descriptive third-octave Welch band-spectrum kernel (bounded-EQ plan E1b, §4.1-§4.2, §7.2).

Synthetic numerical arrays only (unit-test data, never evaluation material). The reference used here is written
independently in this file: explicit segmentation, an explicitly constructed periodic Hann window, ``numpy.fft.rfft``,
density normalization by ``fs * sum(w**2)``, one-sided doubling and bin summation. Its normalization is first checked
against a time-domain identity (the full one-sided sum equals the mean over segments of
``sum(w**2 x**2) / sum(w**2)``). This guards against implementation errors; it does not validate Welch's method, the
band grid or any musical, perceptual or diagnostic interpretation. The results are Welch power estimates, not the
clip's raw sample mean square.
"""

import math

import numpy as np
import pytest

from autonomous_mixing.adapters.dsp_analysis.band_spectrum import (
    BAND_INDICES,
    RANGE_UNIT,
    RELATIVE_UNIT,
    THIRD_OCTAVE_BANDS,
    WELCH_NOVERLAP,
    WELCH_NPERSEG,
    band_bin_ranges,
    band_levels_from_powers,
    third_octave_band_spectrum,
)
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable

FS = 48_000
HOSTILE = {"divide": "raise", "over": "raise", "under": "raise", "invalid": "raise"}


@pytest.fixture
def hostile_errstate():
    previous = np.seterr(**HOSTILE)
    try:
        yield
    finally:
        np.seterr(**previous)


def _noise(frames: int, channels: int, seed: int = 1, scale: float = 0.25) -> np.ndarray:
    return np.random.default_rng(seed).normal(0.0, scale, size=(frames, channels))


def _tone(freq: float, frames: int, fs: int = FS, amplitude: float = 0.5) -> np.ndarray:
    n = np.arange(frames, dtype=np.float64)
    return (amplitude * np.sin(2.0 * np.pi * freq * n / fs))[:, None]


def _values(result) -> np.ndarray:
    return np.array([item.value for item in result.relative_levels], dtype=np.float64)


# --- independent reference ----------------------------------------------------------------------------


def _periodic_hann(n: int) -> np.ndarray:
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n) / n)


def _reference_psd(samples: np.ndarray, fs: int) -> np.ndarray:
    """Mean-over-segments, mean-over-channels one-sided density PSD with explicit normalization."""
    n, hop = WELCH_NPERSEG, WELCH_NPERSEG - WELCH_NOVERLAP
    w = _periodic_hann(n)
    starts = range(0, samples.shape[0] - n + 1, hop)
    channel_psds = []
    for c in range(samples.shape[1]):
        segments = [np.abs(np.fft.rfft(w * samples[s : s + n, c])) ** 2 for s in starts]
        psd = np.mean(segments, axis=0) / (fs * np.sum(w * w))
        psd[1:-1] *= 2.0  # one-sided; even n: DC and Nyquist are not doubled
        channel_psds.append(psd)
    return np.mean(channel_psds, axis=0)


def _reference_window_weighted_mean_square(samples: np.ndarray) -> float:
    n, hop = WELCH_NPERSEG, WELCH_NPERSEG - WELCH_NOVERLAP
    w2 = _periodic_hann(n) ** 2
    starts = range(0, samples.shape[0] - n + 1, hop)
    per_channel = [
        np.mean([np.sum(w2 * samples[s : s + n, c] ** 2) / np.sum(w2) for s in starts]) for c in range(samples.shape[1])
    ]
    return float(np.mean(per_channel))


def _reference_band_powers(samples: np.ndarray, fs: int) -> np.ndarray:
    psd = _reference_psd(samples, fs)
    df = fs / WELCH_NPERSEG
    freqs = np.arange(psd.size) * df
    return np.array([np.sum(psd[(freqs >= low) & (freqs < high)]) * df for low, high in THIRD_OCTAVE_BANDS])


def test_reference_normalization_satisfies_time_domain_identity():
    x = _noise(3 * WELCH_NPERSEG, 2, seed=4)
    psd = _reference_psd(x, FS)
    np.testing.assert_allclose(np.sum(psd) * FS / WELCH_NPERSEG, _reference_window_weighted_mean_square(x),
                               rtol=1e-12)  # fmt: skip


# --- grid, settings and bin assignment -----------------------------------------------------------------


def test_explicit_welch_settings():
    assert (WELCH_NPERSEG, WELCH_NOVERLAP) == (32_768, 16_384)
    assert RANGE_UNIT == "dB re FS^2 (Welch)" and RELATIVE_UNIT == "dB"


def test_band_edges_follow_base_ten_third_octave_formula_exactly():
    assert BAND_INDICES == tuple(range(-14, 12))
    assert len(THIRD_OCTAVE_BANDS) == 26
    for x, (low, high) in zip(BAND_INDICES, THIRD_OCTAVE_BANDS, strict=True):
        centre = 1000.0 * 10.0 ** (x / 10.0)
        assert low == centre * 10.0 ** (-1.0 / 20.0)
        assert high == centre * 10.0 ** (1.0 / 20.0)
    for (_, upper), (lower, _) in zip(THIRD_OCTAVE_BANDS, THIRD_OCTAVE_BANDS[1:], strict=False):
        assert lower == pytest.approx(upper, rel=1e-15)  # contiguous up to rounding of the formula
    assert THIRD_OCTAVE_BANDS[0][0] == pytest.approx(35.48, abs=0.01)
    assert THIRD_OCTAVE_BANDS[-1][1] == pytest.approx(14_125.4, abs=0.1)


@pytest.mark.parametrize("fs", [44_100, 48_000, 96_000])
def test_bin_assignment_is_half_open_by_bin_frequency(fs):
    df = fs / WELCH_NPERSEG
    ranges = band_bin_ranges(fs)
    assert len(ranges) == 26
    for (start, stop), (low, high) in zip(ranges, THIRD_OCTAVE_BANDS, strict=True):
        members = [k for k in range(WELCH_NPERSEG // 2 + 1) if low <= k * df < high]
        assert (start, stop) == (members[0], members[-1] + 1)
    for (_, stop), (start, _) in zip(ranges, ranges[1:], strict=False):
        assert start >= stop  # no bin counted twice


def test_bin_ranges_refuse_rates_without_a_bin_in_every_band_or_above_nyquist():
    with pytest.raises(ValueError, match="Nyquist"):
        band_bin_ranges(28_000)
    with pytest.raises(ValueError, match="no Welch bin"):
        band_bin_ranges(768_000)


# --- power against the independent reference -------------------------------------------------------------


@pytest.mark.parametrize(("frames", "channels", "fs"), [(WELCH_NPERSEG, 1, FS), (100_000, 2, FS), (90_000, 2, 44_100)])
def test_levels_match_independent_window_normalized_reference(frames, channels, fs):
    x = _noise(frames, channels, seed=frames)
    result = third_octave_band_spectrum(x, fs)
    reference = _reference_band_powers(x, fs)
    assert isinstance(result.range_level, MeasuredScalar) and result.range_level.unit == RANGE_UNIT
    assert result.range_level.value == pytest.approx(10.0 * math.log10(np.sum(reference)), abs=1e-9)
    np.testing.assert_allclose(_values(result), 10.0 * np.log10(reference / np.sum(reference)), rtol=0, atol=1e-9)
    assert all(item.unit == RELATIVE_UNIT for item in result.relative_levels)


def test_range_is_a_welch_estimate_not_the_raw_clip_mean_square():
    """Documented difference: Hann weighting, frames outside whole segments and out-of-grid power are not raw RMS."""
    x = _noise(50_000, 1, seed=8)
    x[40_000:] *= 4.0  # the tail is partly outside the last whole segment
    welch_db = third_octave_band_spectrum(x, FS).range_level.value
    raw_db = 10.0 * math.log10(float(np.mean(x * x)))
    assert abs(welch_db - raw_db) > 0.5


# --- leakage, gain invariance ------------------------------------------------------------------------------


def test_mid_band_tone_is_mostly_but_not_exactly_contained():
    """1 kHz (band x=0) leaks through the Hann sidelobes; at least 99.9 % of grid power stays in its band."""
    result = third_octave_band_spectrum(_tone(1000.0, 4 * WELCH_NPERSEG), FS)
    levels = _values(result)
    own = BAND_INDICES.index(0)
    assert 10.0 ** (levels[own] / 10.0) >= 0.999
    neighbours = np.delete(levels, own)
    assert np.all(np.isfinite(neighbours))  # leakage exists: no neighbouring band is exactly empty
    assert np.max(neighbours) < -30.0


def test_tone_on_a_band_edge_splits_between_neighbouring_bands():
    edge = THIRD_OCTAVE_BANDS[BAND_INDICES.index(0)][1]  # upper edge of the 1 kHz band
    levels = 10.0 ** (_values(third_octave_band_spectrum(_tone(edge, 4 * WELCH_NPERSEG), FS)) / 10.0)
    lower, upper = BAND_INDICES.index(0), BAND_INDICES.index(1)
    assert levels[lower] > 0.05 and levels[upper] > 0.05  # documented split, not containment
    assert levels[lower] + levels[upper] >= 0.999


@pytest.mark.parametrize("gain_db", [-40.0, -6.0, 12.0])
def test_broadband_gain_shifts_range_and_leaves_relative_levels_unchanged(gain_db):
    x = _noise(80_000, 2, seed=2)
    base = third_octave_band_spectrum(x, FS)
    scaled = third_octave_band_spectrum(x * 10.0 ** (gain_db / 20.0), FS)
    assert scaled.range_level.value - base.range_level.value == pytest.approx(gain_db, abs=1e-9)
    np.testing.assert_allclose(_values(scaled), _values(base), rtol=0, atol=1e-9)


@pytest.mark.parametrize("scale", [1e-300, 1e300])
def test_extreme_overall_amplitudes_stay_representable(hostile_errstate, scale):
    """Peak scaling covers the overall amplitude only; it does not preserve arbitrary differences within a signal."""
    x = _noise(WELCH_NPERSEG + 10, 1, seed=3, scale=1.0)
    base = third_octave_band_spectrum(x, FS)
    extreme = third_octave_band_spectrum(x * scale, FS)
    assert extreme.range_level.value - base.range_level.value == pytest.approx(20.0 * math.log10(scale), abs=1e-6)
    np.testing.assert_allclose(_values(extreme), _values(base), rtol=0, atol=1e-9)


# --- channels, determinism, immutability ------------------------------------------------------------------


def test_identical_stereo_channels_equal_mono():
    mono = _noise(70_000, 1, seed=5)
    a = third_octave_band_spectrum(mono, FS)
    b = third_octave_band_spectrum(np.hstack([mono, mono]), FS)
    assert b.range_level.value == pytest.approx(a.range_level.value, abs=1e-12)
    np.testing.assert_allclose(_values(b), _values(a), rtol=0, atol=1e-12)


def test_stereo_aggregates_mean_channel_power_and_is_channel_order_free():
    left, right = _noise(70_000, 1, seed=6), _tone(500.0, 70_000)
    stereo = third_octave_band_spectrum(np.hstack([left, right]), FS)
    swapped = third_octave_band_spectrum(np.hstack([right, left]), FS)
    reference = (_reference_band_powers(left, FS) + _reference_band_powers(right, FS)) / 2.0
    assert stereo.range_level.value == pytest.approx(10.0 * math.log10(np.sum(reference)), abs=1e-9)
    assert stereo == swapped


def test_results_are_deterministic_and_input_is_not_mutated():
    x = _noise(60_000, 2, seed=9)
    x.flags.writeable = False
    before = x.copy()
    first, second = third_octave_band_spectrum(x, FS), third_octave_band_spectrum(x, FS)
    assert first == second
    np.testing.assert_array_equal(x, before)


# --- silence, short input, Nyquist, zero band power -------------------------------------------------------


def _all_unavailable(result, fragment: str) -> None:
    assert isinstance(result.range_level, Unavailable) and fragment in result.range_level.reason
    assert len(result.relative_levels) == 26
    assert all(isinstance(item, Unavailable) and fragment in item.reason for item in result.relative_levels)


def test_digital_silence_is_unavailable_not_zero():
    _all_unavailable(third_octave_band_spectrum(np.zeros((WELCH_NPERSEG * 2, 2)), FS), "no signal power")


def test_input_shorter_than_one_segment_is_unavailable_and_one_segment_is_enough():
    _all_unavailable(third_octave_band_spectrum(_noise(WELCH_NPERSEG - 1, 1), FS), "fewer than 32768 frames")
    assert isinstance(third_octave_band_spectrum(_noise(WELCH_NPERSEG, 1), FS).range_level, MeasuredScalar)


@pytest.mark.parametrize("fs", [22_050, 28_000])
def test_grid_reaching_nyquist_makes_every_value_unavailable(fs):
    _all_unavailable(third_octave_band_spectrum(_noise(WELCH_NPERSEG, 1), fs), "Nyquist")


def test_band_without_a_welch_bin_makes_every_value_unavailable():
    _all_unavailable(third_octave_band_spectrum(_noise(WELCH_NPERSEG, 1), 768_000), "no Welch bin")


def test_zero_band_power_is_unavailable_for_that_band_only():
    powers = np.full(26, 0.01)
    powers[3] = 0.0
    result = band_levels_from_powers(powers, 0.0)
    assert isinstance(result.relative_levels[3], Unavailable) and "zero band power" in result.relative_levels[3].reason
    assert sum(isinstance(item, MeasuredScalar) for item in result.relative_levels) == 25
    assert result.range_level.value == pytest.approx(10.0 * math.log10(0.25), abs=1e-12)


def test_reference_level_offsets_only_the_range():
    powers = np.linspace(1.0, 2.0, 26)
    a, b = band_levels_from_powers(powers, 0.0), band_levels_from_powers(powers, 37.5)
    assert b.range_level.value - a.range_level.value == pytest.approx(37.5, abs=1e-12)
    assert a.relative_levels == b.relative_levels


# --- invalid and unrepresentable inputs ------------------------------------------------------------------


@pytest.mark.parametrize(
    "samples",
    [
        np.zeros((0, 1)),
        np.zeros((WELCH_NPERSEG, 3)),
        np.zeros(WELCH_NPERSEG),
        np.zeros((WELCH_NPERSEG, 1), dtype=np.float32),
        np.full((WELCH_NPERSEG, 1), math.nan),
        np.full((WELCH_NPERSEG, 1), math.inf),
        [[0.0]],
    ],
)
def test_invalid_samples_are_refused(samples):
    with pytest.raises(ValueError):
        third_octave_band_spectrum(samples, FS)


@pytest.mark.parametrize("fs", [0, -48_000, 48_000.0, True, np.int64(48_000), 10**400])
def test_invalid_sample_rates_are_refused(fs):
    with pytest.raises(ValueError):
        third_octave_band_spectrum(_noise(WELCH_NPERSEG, 1), fs)


@pytest.mark.parametrize(
    ("powers", "reference_db"),
    [
        (np.full(25, 0.1), 0.0),
        (np.full(26, -0.1), 0.0),
        (np.full(26, math.inf), 0.0),
        (np.full(26, math.nan), 0.0),
        (np.full(26, 0.1, dtype=np.float32), 0.0),
        (np.full(26, 0.1), math.inf),
        (np.full(26, 0.1), True),
        (np.full(26, 1e308), 0.0),  # the range sum overflows float64
    ],
)
def test_invalid_or_unrepresentable_band_powers_are_refused(powers, reference_db):
    with pytest.raises(ValueError):
        band_levels_from_powers(powers, reference_db)


# --- regressions (review 2026-12-07) -------------------------------------------------------------------


def test_positive_subnormal_band_power_has_a_representable_relative_level():
    """p / total would round to zero here; the level must come from log10(p) - log10(total)."""
    powers = np.full(26, 1.0)
    powers[5] = 5e-324  # smallest positive subnormal
    result = band_levels_from_powers(powers, 0.0)
    expected = 10.0 * (math.log10(5e-324) - math.log10(math.fsum(powers)))
    assert isinstance(result.relative_levels[5], MeasuredScalar)
    assert result.relative_levels[5].value == pytest.approx(expected, abs=1e-9)
    assert all(isinstance(item, MeasuredScalar) for item in result.relative_levels)


def test_genuinely_zero_band_stays_unavailable_next_to_subnormal_band():
    powers = np.full(26, 1.0)
    powers[5], powers[6] = 5e-324, 0.0
    result = band_levels_from_powers(powers, 0.0)
    assert isinstance(result.relative_levels[5], MeasuredScalar)
    assert isinstance(result.relative_levels[6], Unavailable)


@pytest.mark.parametrize("reference_db", [10**400, -(10**400)], ids=["plus-1e400", "minus-1e400"])
def test_reference_level_beyond_float_range_is_a_value_error(reference_db):
    with pytest.raises(ValueError, match="float64 range"):
        band_levels_from_powers(np.full(26, 0.1), reference_db)
