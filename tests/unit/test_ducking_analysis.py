"""Numerical checks for the D1 gate-conditioned measurements."""

from dataclasses import replace

import numpy as np
import pytest

from autonomous_mixing.adapters.dsp_analysis.ducking import control_gate, control_weight, measure_ducking
from autonomous_mixing.adapters.rendering.ducking import duck_band, ducking_weight
from autonomous_mixing.core.records.ducking import DuckingDetector, DuckingProfile
from autonomous_mixing.core.records.observation import Unavailable

FS = 1000
PROFILE = DuckingProfile("fixture", DuckingDetector.TRAILING_RMS_GATE_ONE_POLE_V1, 100, 1, 0.025, 0.005, 0.1, -24)


def _detector_args():
    return {
        "sample_rate_hz": FS,
        "threshold_dbfs": PROFILE.threshold_dbfs,
        "detector_window_s": PROFILE.detector_window_s,
    }


@pytest.mark.parametrize("channels", [1, 2])
@pytest.mark.parametrize("frames", [5, 25, 1000])
def test_analysis_gate_matches_renderer_without_smoothing(channels, frames):
    kick = np.random.default_rng(42).normal(0, 0.08, (frames, channels))
    expected = ducking_weight(kick, **_detector_args(), attack_s=0, release_s=0)
    np.testing.assert_array_equal(control_gate(kick, FS, PROFILE), expected)


@pytest.mark.parametrize("attack,release", [(0, 0), (0, 0.1), (0.005, 0), (0.005, 0.1)])
def test_analysis_envelope_matches_renderer_with_attack_and_release(attack, release):
    kick = np.zeros((FS, 2))
    kick[100:300, 0] = 0.5
    kick[400:520, 1] = -0.5
    profile = replace(PROFILE, attack_s=attack, release_s=release)
    expected = ducking_weight(kick, **_detector_args(), attack_s=attack, release_s=release)
    np.testing.assert_allclose(control_weight(kick, FS, profile), expected, atol=3e-13, rtol=0.0)


def test_fixed_cut_lowers_open_band_and_keeps_closed_band_at_zero_smoothing():
    n = 4000
    kick = np.zeros((n, 1))
    kick[1000:3000] = 0.5
    bass = (0.25 * np.sin(2 * np.pi * PROFILE.centre_frequency_hz * np.arange(n) / FS))[:, None]
    rendered = duck_band(
        kick, bass, **_detector_args(), centre_frequency_hz=100, q=1, depth_db=6, attack_s=0, release_s=0
    )
    before = measure_ducking(kick, bass, FS, PROFILE)
    after = measure_ducking(kick, rendered.output, FS, PROFILE)
    assert 0 < before.activation_fraction == after.activation_fraction < 1
    assert after.gate_open_band_rms.value - before.gate_open_band_rms.value == pytest.approx(-6, abs=0.1)
    # A continuous analysis filter can ring briefly after a gate boundary.
    assert after.gate_closed_band_rms.value - before.gate_closed_band_rms.value == pytest.approx(0, abs=0.1)


def test_silent_control_leaves_the_open_region_unavailable():
    kick = np.zeros((100, 1))
    result = measure_ducking(kick, np.ones_like(kick), FS, PROFILE)
    assert result.activation_fraction == 0
    assert result.gate_open_band_rms == Unavailable("empty_time_selection")


@pytest.mark.parametrize("threshold", [-20.0, 0.0])
def test_analysis_and_render_share_the_inclusive_threshold_boundary(threshold):
    profile = replace(PROFILE, detector_window_s=1 / FS, threshold_dbfs=threshold)
    amplitude = 10.0 ** (threshold / 20.0)
    control = np.full((32, 1), amplitude)
    expected = ducking_weight(
        control, sample_rate_hz=FS, threshold_dbfs=threshold, detector_window_s=1 / FS, attack_s=0, release_s=0
    )
    np.testing.assert_array_equal(control_gate(control, FS, profile), expected)
    # The exact unity boundary is representable in power; no tolerance widens the >= contract.
    if threshold == 0.0:
        np.testing.assert_array_equal(expected, np.ones(32))
