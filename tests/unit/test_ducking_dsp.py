"""D0 Kick-controlled Bass band ducking kernel (dynamic-EQ plan §10, 2026-12-13).

Synthetic numerical signals only: they check the stated numerical contract, never musical quality.
"""

import math

import numpy as np
import pytest

from autonomous_mixing.adapters.rendering.dsp import apply_bell_eq
from autonomous_mixing.adapters.rendering.ducking import DuckingResult, duck_band, ducking_weight

FS = 1000


def params(**changes):
    base = dict(
        sample_rate_hz=FS,
        centre_frequency_hz=100.0,
        q=1.0,
        depth_db=6.0,
        threshold_dbfs=-20.0,
        detector_window_s=0.001,
        attack_s=0.01,
        release_s=0.05,
    )
    base.update(changes)
    return base


def weight_params(**changes):
    keys = ("sample_rate_hz", "threshold_dbfs", "detector_window_s", "attack_s", "release_s")
    full = params(**changes)
    return {k: full[k] for k in keys}


def burst(frames=1000, start=100, stop=600, amplitude=0.5, channels=1):
    kick = np.zeros((frames, channels))
    kick[start:stop, 0] = amplitude
    return kick


def noise(frames=1000, channels=1, seed=1):
    return np.random.default_rng(seed).uniform(-0.5, 0.5, (frames, channels))


def reference_weight(kick, fs, threshold_dbfs, window_s, attack_s, release_s):
    """Naive frame-by-frame reference of the stated recursion (slow, for comparison only)."""
    power = np.mean(kick**2, axis=1)
    n = max(1, round(window_s * fs))
    padded = np.concatenate([np.zeros(n - 1), power])
    threshold = 10 ** (threshold_dbfs / 10)
    a_up = 0.0 if attack_s == 0 else math.exp(-1 / (attack_s * fs))
    a_down = 0.0 if release_s == 0 else math.exp(-1 / (release_s * fs))
    w, out = 0.0, []
    for i in range(len(power)):
        gate = 1.0 if padded[i : i + n].sum() / n >= threshold else 0.0
        a = a_up if gate > w else a_down
        w = a * w + (1 - a) * gate
        out.append(w)
    return np.array(out)


# --- weight -----------------------------------------------------------------------------------------------------------


def test_instant_times_give_exactly_the_gate():
    w = ducking_weight(burst(), **weight_params(attack_s=0, release_s=0))
    expected = np.zeros(1000)
    expected[100:600] = 1.0
    assert np.array_equal(w, expected)


def test_attack_and_release_reach_one_minus_one_over_e_after_their_time_constant():
    w = ducking_weight(burst(), **weight_params(attack_s=0.01, release_s=0.05))
    assert w[99] == 0.0
    assert w[100 + 9] == pytest.approx(1 - math.exp(-1), rel=1e-12)  # 10 frames = attack_s
    peak = w[599]
    assert w[599 + 50] == pytest.approx(peak * math.exp(-1), rel=1e-12)  # 50 frames = release_s


def test_weight_matches_naive_recursion_on_irregular_input():
    rng = np.random.default_rng(7)
    kick = np.where(rng.uniform(size=(3000, 2)) > 0.6, rng.uniform(-1, 1, (3000, 2)), 0.0)
    kwargs = weight_params(threshold_dbfs=-12.0, detector_window_s=0.004, attack_s=0.003, release_s=0.02)
    w = ducking_weight(kick, **kwargs)
    ref = reference_weight(kick, FS, -12.0, 0.004, 0.003, 0.02)
    assert np.allclose(w, ref, rtol=1e-12, atol=1e-15)


def test_weight_is_bounded_read_only_and_one_dimensional():
    w = ducking_weight(noise(), **weight_params(threshold_dbfs=-15.0))
    assert w.shape == (1000,) and w.dtype == np.float64
    assert w.min() >= 0.0 and w.max() <= 1.0
    assert not w.flags.writeable


def test_trailing_window_starts_from_zeros_and_is_normalized_by_its_full_length():
    kick = np.full((50, 1), 0.5)  # power 0.25; a 5-frame window holds 0.05, 0.10, 0.15 ... at frames 0, 1, 2
    w = ducking_weight(kick, **weight_params(threshold_dbfs=10 * math.log10(0.075), detector_window_s=0.005,
                                             attack_s=0, release_s=0))  # fmt: skip
    assert w[0] == 0.0 and np.all(w[1:] == 1.0)


@pytest.mark.parametrize(("threshold", "opens"), [(-8.0, False), (-10.0, True)])
def test_stereo_detector_averages_channel_power(threshold, opens):
    kick = burst(channels=2)  # left only: mean power 0.125 = -9.03 dBFS (the louder channel alone is -6.02)
    w = ducking_weight(kick, **weight_params(threshold_dbfs=threshold, attack_s=0, release_s=0))
    assert bool(w[300]) is opens


def test_detector_is_causal():
    early, late = burst(), burst()
    late[800:900, 0] = 0.9
    w_early = ducking_weight(early, **weight_params())
    w_late = ducking_weight(late, **weight_params())
    assert np.array_equal(w_early[:800], w_late[:800])


# --- band ducking ------------------------------------------------------------------------------------------------------


def test_silent_kick_and_zero_depth_return_a_bit_identical_new_copy():
    bass = noise()
    bass[5, 0] = -0.0
    for kick, depth in ((np.zeros((1000, 1)), 6.0), (burst(), 0.0)):
        result = duck_band(kick, bass, **params(depth_db=depth))
        assert isinstance(result, DuckingResult)
        assert result.output is not bass
        assert np.array_equal(result.output, bass)
        assert np.array_equal(np.signbit(result.output), np.signbit(bass))


def test_zero_depth_still_reports_the_detector_weight():
    result = duck_band(burst(), noise(), **params(depth_db=0.0))
    assert np.array_equal(result.weight, ducking_weight(burst(), **weight_params()))


def test_full_activation_equals_the_bell_cut_and_inactive_frames_stay_dry():
    kick = burst(start=0, stop=500)
    bass = noise()
    result = duck_band(kick, bass, **params(attack_s=0, release_s=0))
    cut = apply_bell_eq(bass, centre_frequency_hz=100.0, gain_db=-6.0, q=1.0, sample_rate_hz=FS)
    assert np.array_equal(result.output[:500], cut[:500])
    assert np.array_equal(result.output[500:], bass[500:])


def test_partial_weight_mixes_dry_and_cut_linearly():
    bass = noise()
    result = duck_band(burst(), bass, **params())
    cut = apply_bell_eq(bass, centre_frequency_hz=100.0, gain_db=-6.0, q=1.0, sample_rate_hz=FS)
    w = result.weight[:, None]
    assert np.allclose(result.output, bass + w * (cut - bass), rtol=0, atol=1e-15)


@pytest.mark.parametrize(("frequency", "low", "high"), [(100.0, -6.1, -5.9), (5000.0, -0.1, 0.0)])
def test_cut_acts_on_the_band_not_full_range(frequency, low, high):
    fs, frames = 48000, 48000
    t = np.arange(frames) / fs
    bass = (0.5 * np.sin(2 * math.pi * frequency * t))[:, None]
    kick = np.full((frames, 1), 0.5)
    result = duck_band(kick, bass, **params(sample_rate_hz=fs, attack_s=0, release_s=0))
    tail = slice(frames // 2, None)
    change_db = 20 * math.log10(np.sqrt(np.mean(result.output[tail] ** 2)) / np.sqrt(np.mean(bass[tail] ** 2)))
    assert low <= change_db <= high


def test_both_bass_channels_get_the_same_weight():
    mono = noise()
    bass = np.hstack([mono, mono])
    result = duck_band(burst(channels=2), bass, **params())
    assert np.array_equal(result.output[:, 0], result.output[:, 1])


def test_inputs_are_not_modified_and_read_only_inputs_work():
    kick, bass = burst(), noise()
    kick_copy, bass_copy = kick.copy(), bass.copy()
    kick.flags.writeable = bass.flags.writeable = False
    first = duck_band(kick, bass, **params())
    second = duck_band(kick, bass, **params())
    assert np.array_equal(kick, kick_copy) and np.array_equal(bass, bass_copy)
    assert np.array_equal(first.output, second.output) and np.array_equal(first.weight, second.weight)


def test_mono_kick_controls_stereo_bass_and_stereo_kick_controls_mono_bass():
    assert duck_band(burst(), noise(channels=2), **params()).output.shape == (1000, 2)
    assert duck_band(burst(channels=2), noise(), **params()).output.shape == (1000, 1)


# --- validation -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        dict(depth_db=-1.0),
        dict(depth_db=True),
        dict(depth_db=math.inf),
        dict(threshold_dbfs=math.nan),
        dict(threshold_dbfs=np.float64(-20.0)),
        dict(detector_window_s=0.0),
        dict(detector_window_s=0.0004),  # rounds to zero frames at 1 kHz
        dict(detector_window_s=-0.01),
        dict(attack_s=-0.001),
        dict(release_s=math.nan),
        dict(centre_frequency_hz=500.0),
        dict(q=0.0),
        dict(sample_rate_hz=1000.0),
    ],
)
def test_invalid_parameters_are_refused(change):
    with pytest.raises(ValueError):
        duck_band(burst(), noise(), **params(**change))


@pytest.mark.parametrize(
    ("kick", "bass"),
    [
        (burst(frames=999), noise()),
        (burst().astype(np.float32), noise()),
        (burst(), np.full((1000, 1), np.nan)),
        (np.zeros((1000, 3)), noise()),
        (burst()[:, 0], noise()),
        (np.zeros((0, 1)), np.zeros((0, 1))),
    ],
)
def test_invalid_signals_are_refused(kick, bass):
    with pytest.raises(ValueError):
        duck_band(kick, bass, **params())


def test_gate_opens_at_exactly_the_threshold_power():
    kick = burst(amplitude=1.0)  # power exactly 1.0 = 0 dBFS; a one-frame window sums integers exactly
    w = ducking_weight(kick, **weight_params(threshold_dbfs=0.0, attack_s=0, release_s=0))
    assert w[300] == 1.0 and w[50] == 0.0
