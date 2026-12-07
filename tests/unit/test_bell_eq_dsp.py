"""Tests for the bell (peaking) EQ kernel in ``adapters.rendering.dsp`` (EQ plan E1a).

Synthetic numerical arrays only (unit-test data, never evaluation material). What these tests establish:

- The coefficients equal an independent transcription of the W3C Audio EQ Cookbook ``peakingEQ`` formulas, and the
  response has the properties the Cookbook states for that design: exact linear gain ``10 ** (gain_db / 20)`` at the
  centre, unity at DC and Nyquist, ``H_{-g} = 1 / H_g``, the prewarped bilinear transform of the stated analog
  prototype, and midpoint-gain edges equal to the prototype's edges mapped through that transform.
- The time-domain output equals separately implemented calculations (a direct-form-I loop, ``scipy.signal.lfilter``).

These are independently implemented calculations of the same published convention: they detect implementation errors.
They are not independent validation of the published method itself, and they make no perceptual or musical claim and
no claim of equivalence with any DAW plugin.
"""

import math

import numpy as np
import pytest
import scipy.optimize
import scipy.signal

from autonomous_mixing.adapters.rendering.dsp import (
    apply_bell_eq,
    bell_eq_initial_state,
    filter_bell_eq_chunk,
    peaking_eq_sos,
)

HOSTILE = {"divide": "raise", "over": "raise", "under": "raise", "invalid": "raise"}
RATES = (44_100, 48_000)
# Representative points of the proposed envelope and of the wider tested numerical domain (plan §6).
DESIGNS = [
    (40.0, 6.0, 0.5),
    (40.0, -6.0, 6.0),
    (1000.0, 3.0, 1.0),
    (1000.0, -3.0, 2.5),
    (12_000.0, 6.0, 6.0),
    (12_000.0, -6.0, 0.5),
    (20.0, 24.0, 0.1),
    (20.0, -24.0, 20.0),
]


@pytest.fixture
def hostile_errstate():
    previous = np.seterr(**HOSTILE)
    try:
        yield
    finally:
        np.seterr(**previous)


def _noise(frames: int, channels: int, seed: int = 7) -> np.ndarray:
    return np.random.default_rng(seed).uniform(-0.5, 0.5, size=(frames, channels))


def _cookbook(f0: float, gain_db: float, q: float, fs: int) -> tuple[list[float], list[float]]:
    """Direct transcription of the Cookbook peakingEQ formulas, normalized by a0 (independent of the kernel)."""
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / fs
    alpha = math.sin(w0) / (2.0 * q)
    b = [1.0 + alpha * a, -2.0 * math.cos(w0), 1.0 - alpha * a]
    den = [1.0 + alpha / a, -2.0 * math.cos(w0), 1.0 - alpha / a]
    return [x / den[0] for x in b], [x / den[0] for x in den]


def _response(sos: np.ndarray, freqs_hz: np.ndarray, fs: int) -> np.ndarray:
    """H(e^{jw}) by direct evaluation of the polynomials in z^-1 (no scipy frequency-response helper)."""
    b, a = sos[0, :3], sos[0, 3:]
    z_inv = np.exp(-2j * np.pi * freqs_hz / fs)
    return (b[0] + b[1] * z_inv + b[2] * z_inv**2) / (a[0] + a[1] * z_inv + a[2] * z_inv**2)


def _direct_form_one(x: np.ndarray, b: list[float], a: list[float]) -> np.ndarray:
    """Plain-Python causal biquad, zero initial state, one channel."""
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for n, xn in enumerate(x):
        yn = b[0] * xn + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
        y[n] = yn
        x2, x1, y2, y1 = x1, xn, y1, yn
    return y


# --- coefficients and frequency response (Cookbook convention) ------------------------------


@pytest.mark.parametrize("fs", RATES)
@pytest.mark.parametrize(("f0", "gain_db", "q"), DESIGNS)
def test_coefficients_match_independent_cookbook_transcription(f0, gain_db, q, fs):
    sos = peaking_eq_sos(f0, gain_db, q, fs)
    b, a = _cookbook(f0, gain_db, q, fs)
    assert sos.shape == (1, 6) and sos.dtype == np.float64
    assert sos[0, 3] == 1.0  # normalized by a0
    np.testing.assert_allclose(sos[0, :3], b, rtol=1e-14, atol=1e-15)
    np.testing.assert_allclose(sos[0, 3:], a, rtol=1e-14, atol=1e-15)


def test_coefficient_array_is_read_only():
    sos = peaking_eq_sos(1000.0, 3.0, 1.0, 48_000)
    with pytest.raises(ValueError):
        sos[0, 0] = 2.0


def _rounding_tolerance(f0: float, q: float, fs: int) -> float:
    """Relative tolerance for response identities evaluated from rounded float64 coefficients.

    Near z = 1 the numerator and denominator sums cancel to O(w0^2) (and alpha shrinks with Q), so coefficient
    rounding is amplified roughly as eps * Q / w0^2. The factor 16 is a margin over the largest deviation measured
    in this test grid (1.6e-9 at 20 Hz, Q 20, 48 kHz); it is an empirical scaling, not a proven error bound.
    """
    w0 = 2.0 * math.pi * f0 / fs
    return max(1e-12, 16.0 * np.finfo(np.float64).eps * max(1.0, q) / (w0 * w0))


@pytest.mark.parametrize("fs", RATES)
@pytest.mark.parametrize(("f0", "gain_db", "q"), DESIGNS)
def test_response_has_exact_centre_gain_and_unity_at_dc_and_nyquist(f0, gain_db, q, fs):
    sos = peaking_eq_sos(f0, gain_db, q, fs)
    h = _response(sos, np.array([0.0, f0, fs / 2.0]), fs)
    tolerance = _rounding_tolerance(f0, q, fs)
    np.testing.assert_allclose(abs(h[1]), 10.0 ** (gain_db / 20.0), rtol=tolerance)
    np.testing.assert_allclose(abs(h[0]), 1.0, rtol=tolerance)
    np.testing.assert_allclose(abs(h[2]), 1.0, rtol=tolerance)


@pytest.mark.parametrize(("f0", "gain_db", "q"), DESIGNS)
def test_opposite_gain_is_the_exact_inverse_response(f0, gain_db, q):
    fs = 48_000
    freqs = np.geomspace(10.0, 23_900.0, 200)
    boost = _response(peaking_eq_sos(f0, gain_db, q, fs), freqs, fs)
    cut = _response(peaking_eq_sos(f0, -gain_db, q, fs), freqs, fs)
    np.testing.assert_allclose(boost * cut, 1.0, rtol=_rounding_tolerance(f0, q, fs))


@pytest.mark.parametrize(("f0", "gain_db", "q"), DESIGNS)
def test_equals_prewarped_bilinear_transform_of_cookbook_analog_prototype(f0, gain_db, q):
    """H(s) = (s^2 + s A/Q + 1) / (s^2 + s/(A Q) + 1), s = (1/tan(w0/2)) (1 - z^-1) / (1 + z^-1)."""
    fs = 44_100
    a_lin = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / fs
    k = 1.0 / math.tan(w0 / 2.0)
    # Substitution of s into a s^2 + b s + c, multiplied by (1 + z^-1)^2; coefficients in powers of z^-1.

    def substitute(c2: float, c1: float, c0: float) -> np.ndarray:
        return np.array([c2 * k * k + c1 * k + c0, 2.0 * (c0 - c2 * k * k), c2 * k * k - c1 * k + c0], dtype=np.float64)

    num = substitute(1.0, a_lin / q, 1.0)
    den = substitute(1.0, 1.0 / (a_lin * q), 1.0)
    sos = peaking_eq_sos(f0, gain_db, q, fs)
    np.testing.assert_allclose(sos[0, :3], num / den[0], rtol=1e-11, atol=1e-13)
    np.testing.assert_allclose(sos[0, 3:], den / den[0], rtol=1e-11, atol=1e-13)


@pytest.mark.parametrize(("f0", "gain_db", "q"), [(1000.0, 6.0, 1.0), (250.0, -6.0, 3.0), (4000.0, 4.0, 0.7),
                                               (12_000.0, 6.0, 6.0), (40.0, -6.0, 0.5)])  # fmt: skip
def test_midpoint_gain_edges_are_prewarped_analog_prototype_edges(f0, gain_db, q):
    """The analog prototype's |H| = A edges satisfy W_hi - W_lo = 1/Q and W_hi * W_lo = 1 (normalized to the
    centre); the prewarped bilinear transform maps W to w = 2 atan(W tan(w0/2)). The digital edges are located by
    root finding and must equal those mapped edges. (The Cookbook's digital bandwidth relation with the w0/sin(w0)
    term is an approximation for this filter and is deliberately not asserted.)"""
    fs = 48_000
    sos = peaking_eq_sos(f0, gain_db, q, fs)
    w0 = 2.0 * math.pi * f0 / fs

    def excess(w: float) -> float:
        level = 20.0 * math.log10(abs(_response(sos, np.array([w * fs / (2.0 * math.pi)]), fs)[0]))
        return abs(level) - abs(gain_db) / 2.0

    low = scipy.optimize.brentq(excess, 1e-9, w0, xtol=1e-15, rtol=1e-14)
    high = scipy.optimize.brentq(excess, w0, math.pi - 1e-9, xtol=1e-15, rtol=1e-14)
    w_high = (1.0 / q + math.sqrt(1.0 / q**2 + 4.0)) / 2.0
    expected = [2.0 * math.atan(w * math.tan(w0 / 2.0)) for w in (1.0 / w_high, w_high)]
    np.testing.assert_allclose([low, high], expected, rtol=1e-9)


def test_poles_stay_strictly_inside_unit_circle_across_tested_domain():
    for fs in RATES:
        for f0 in np.geomspace(20.0, 0.45 * fs, 25):
            for gain_db in (-24.0, -6.0, -0.5, 0.5, 6.0, 24.0):
                for q in (0.1, 0.5, 1.0, 6.0, 20.0):
                    poles = np.roots(peaking_eq_sos(float(f0), gain_db, q, fs)[0, 3:])
                    assert np.max(np.abs(poles)) < 1.0


# --- time domain: causal processing, state, edges ----------------------------------------------


@pytest.mark.parametrize(("f0", "gain_db", "q"), DESIGNS[:6])
def test_output_matches_direct_form_loop_and_lfilter(f0, gain_db, q):
    fs = 48_000
    x = _noise(2_000, 1)
    y = apply_bell_eq(x, centre_frequency_hz=f0, gain_db=gain_db, q=q, sample_rate_hz=fs)
    b, a = _cookbook(f0, gain_db, q, fs)
    np.testing.assert_allclose(y[:, 0], _direct_form_one(x[:, 0], b, a), rtol=0, atol=1e-12)
    np.testing.assert_allclose(y[:, 0], scipy.signal.lfilter(b, a, x[:, 0]), rtol=0, atol=1e-12)


def test_zero_initial_state_first_sample_is_b0_times_input():
    x = _noise(10, 2)
    sos = peaking_eq_sos(500.0, 6.0, 2.0, 44_100)
    y = apply_bell_eq(x, centre_frequency_hz=500.0, gain_db=6.0, q=2.0, sample_rate_hz=44_100)
    np.testing.assert_array_equal(y[0], sos[0, 0] * x[0])


def test_impulse_response_is_causal_and_matches_lfilter():
    x = np.zeros((64, 1))
    x[10, 0] = 1.0
    y = apply_bell_eq(x, centre_frequency_hz=2000.0, gain_db=-6.0, q=1.0, sample_rate_hz=48_000)
    assert np.all(y[:10] == 0.0)
    b, a = _cookbook(2000.0, -6.0, 1.0, 48_000)
    np.testing.assert_allclose(y[:, 0], scipy.signal.lfilter(b, a, x[:, 0]), rtol=0, atol=1e-15)


def test_length_preserved_and_tail_truncated_at_input_end():
    """The ringing after the last input sample is discarded: output equals the head of a zero-padded run."""
    x = _noise(1_000, 2)
    kwargs = {"centre_frequency_hz": 80.0, "gain_db": 6.0, "q": 6.0, "sample_rate_hz": 44_100}
    y = apply_bell_eq(x, **kwargs)
    padded = apply_bell_eq(np.vstack([x, np.zeros((5_000, 2))]), **kwargs)
    assert y.shape == x.shape
    np.testing.assert_array_equal(y, padded[:1_000])
    assert np.any(padded[1_000:] != 0.0)  # a tail exists and is not part of the output


@pytest.mark.parametrize("gain_db", [0.0, -0.0, 0])
@pytest.mark.parametrize(("f0", "q"), [(40.0, 0.5), (12_000.0, 6.0), (1.0, 100.0)])
def test_zero_gain_is_exact_bypass_with_fresh_array(gain_db, f0, q):
    x = _noise(500, 2)
    y = apply_bell_eq(x, centre_frequency_hz=f0, gain_db=gain_db, q=q, sample_rate_hz=48_000)
    np.testing.assert_array_equal(y, x)
    assert y.dtype == np.float64 and not np.shares_memory(y, x)


def test_zero_gain_coefficients_are_identity():
    sos = peaking_eq_sos(1000.0, 0.0, 1.0, 48_000)
    np.testing.assert_array_equal(sos, [[1.0, sos[0, 1], sos[0, 2], 1.0, sos[0, 4], sos[0, 5]]])
    np.testing.assert_array_equal(sos[0, :3], sos[0, 3:])


@pytest.mark.parametrize("channels", [1, 2])
def test_each_channel_equals_its_single_channel_result(channels):
    x = _noise(3_000, channels, seed=11)
    kwargs = {"centre_frequency_hz": 3000.0, "gain_db": 4.5, "q": 3.0, "sample_rate_hz": 44_100}
    y = apply_bell_eq(x, **kwargs)
    for c in range(channels):
        np.testing.assert_array_equal(y[:, c], apply_bell_eq(x[:, c : c + 1].copy(), **kwargs)[:, 0])


def test_stereo_channels_are_linked_with_identical_coefficients():
    left = _noise(1_000, 1, seed=3)
    x = np.hstack([left, left])
    y = apply_bell_eq(x, centre_frequency_hz=700.0, gain_db=-5.0, q=1.5, sample_rate_hz=48_000)
    np.testing.assert_array_equal(y[:, 0], y[:, 1])


@pytest.mark.parametrize("splits", [(1,), (17, 500), (1_023, 1_024, 2_999), (2_999,)])
def test_chunked_processing_with_state_carry_equals_whole_clip(splits):
    x = _noise(3_000, 2, seed=5)
    fs, f0, gain_db, q = 48_000, 150.0, 6.0, 4.0
    whole = apply_bell_eq(x, centre_frequency_hz=f0, gain_db=gain_db, q=q, sample_rate_hz=fs)
    sos = peaking_eq_sos(f0, gain_db, q, fs)
    state = bell_eq_initial_state(2)
    pieces = []
    for chunk in np.split(x, splits):
        out, state = filter_bell_eq_chunk(np.ascontiguousarray(chunk), sos, state)
        pieces.append(out)
    np.testing.assert_array_equal(np.vstack(pieces), whole)


def test_initial_state_is_zero_and_read_only():
    state = bell_eq_initial_state(2)
    assert state.shape == (1, 2, 2) and state.dtype == np.float64
    assert not state.any()
    with pytest.raises(ValueError):
        state[0, 0, 0] = 1.0


def test_chunk_filter_returns_new_state_and_leaves_given_state_unchanged():
    sos = peaking_eq_sos(1000.0, 3.0, 1.0, 48_000)
    state = bell_eq_initial_state(1)
    out, final = filter_bell_eq_chunk(_noise(100, 1), sos, state)
    assert not state.any() and final.any()
    assert not final.flags.writeable and not np.shares_memory(final, state)


@pytest.mark.parametrize(("f0", "gain_db", "q"), DESIGNS)
def test_output_is_finite_under_hostile_errstate(hostile_errstate, f0, gain_db, q):
    x = _noise(4_000, 2)
    y = apply_bell_eq(x, centre_frequency_hz=f0, gain_db=gain_db, q=q, sample_rate_hz=44_100)
    assert np.isfinite(y).all()


def test_values_above_full_scale_are_preserved_not_clipped():
    x = np.full((2_000, 1), 0.99)
    x[::2] = -0.99
    y = apply_bell_eq(x, centre_frequency_hz=20_000.0, gain_db=24.0, q=1.0, sample_rate_hz=48_000)
    assert np.max(np.abs(y)) > 1.0


# --- immutability and input validation -------------------------------------------------------------


def test_input_is_not_mutated_and_read_only_input_is_accepted():
    x = _noise(800, 2)
    x.flags.writeable = False
    before = x.copy()
    y = apply_bell_eq(x, centre_frequency_hz=900.0, gain_db=3.0, q=2.0, sample_rate_hz=48_000)
    np.testing.assert_array_equal(x, before)
    assert y.flags.writeable and not np.shares_memory(y, x)


def test_chunk_input_is_not_mutated():
    x = _noise(200, 2)
    before = x.copy()
    filter_bell_eq_chunk(x, peaking_eq_sos(900.0, 3.0, 2.0, 48_000), bell_eq_initial_state(2))
    np.testing.assert_array_equal(x, before)


@pytest.mark.parametrize(
    ("f0", "gain_db", "q", "fs"),
    [
        (0.0, 3.0, 1.0, 48_000),
        (-10.0, 3.0, 1.0, 48_000),
        (24_000.0, 3.0, 1.0, 48_000),  # at Nyquist
        (30_000.0, 3.0, 1.0, 48_000),
        (1000.0, 3.0, 0.0, 48_000),
        (1000.0, 3.0, -1.0, 48_000),
        (math.nan, 3.0, 1.0, 48_000),
        (1000.0, math.inf, 1.0, 48_000),
        (1000.0, 3.0, math.nan, 48_000),
        (1000.0, 3.0, 1.0, 0),
    ],
)
def test_out_of_domain_parameters_are_refused(f0, gain_db, q, fs):
    with pytest.raises(ValueError):
        peaking_eq_sos(f0, gain_db, q, fs)
    with pytest.raises(ValueError):
        apply_bell_eq(_noise(10, 1), centre_frequency_hz=f0, gain_db=gain_db, q=q, sample_rate_hz=fs)


@pytest.mark.parametrize(
    ("f0", "gain_db", "q", "fs"),
    [
        (True, 3.0, 1.0, 48_000),
        (np.float64(1000.0), 3.0, 1.0, 48_000),
        (1000.0, np.float32(3.0), 1.0, 48_000),
        (1000.0, 3.0, "1", 48_000),
        (1000.0, 3.0, 1.0, 48_000.0),
        (1000.0, 3.0, 1.0, True),
        (1000.0, 3.0, 1.0, np.int64(48_000)),
    ],
)
def test_parameter_types_are_exact_builtins(f0, gain_db, q, fs):
    with pytest.raises(ValueError):
        peaking_eq_sos(f0, gain_db, q, fs)


def test_zero_gain_still_validates_frequency_and_q():
    with pytest.raises(ValueError):
        apply_bell_eq(_noise(10, 1), centre_frequency_hz=30_000.0, gain_db=0.0, q=1.0, sample_rate_hz=48_000)


@pytest.mark.parametrize(
    "samples",
    [
        np.zeros((0, 1)),
        np.zeros((10, 3)),
        np.zeros(10),
        np.zeros((10, 1), dtype=np.float32),
        np.array([[0.0], [math.nan]]),
        [[0.0]],
    ],
)
def test_sample_array_rules_match_existing_kernels(samples):
    with pytest.raises(ValueError):
        apply_bell_eq(samples, centre_frequency_hz=1000.0, gain_db=3.0, q=1.0, sample_rate_hz=48_000)


def test_chunk_filter_refuses_mismatched_state_and_foreign_coefficients():
    sos = peaking_eq_sos(1000.0, 3.0, 1.0, 48_000)
    with pytest.raises(ValueError):
        filter_bell_eq_chunk(_noise(10, 2), sos, bell_eq_initial_state(1))
    with pytest.raises(ValueError):
        filter_bell_eq_chunk(_noise(10, 1), np.ones((2, 6)), bell_eq_initial_state(1))
    with pytest.raises(ValueError):
        filter_bell_eq_chunk(_noise(10, 1), sos, np.full((1, 2, 1), math.nan))
    with pytest.raises(ValueError):
        bell_eq_initial_state(3)


# --- regression: conversion and coefficient failures are ValueError (review 2026-12-07) ----------------

CONVERSION_AND_COEFFICIENT_FAILURES = [
    pytest.param(10**400, 3.0, 1.0, 48_000, "centre_frequency_hz", id="int-f0-beyond-float"),
    pytest.param(1000.0, 10**400, 1.0, 48_000, "gain_db", id="int-gain-beyond-float"),
    pytest.param(1000.0, 3.0, 10**400, 48_000, "q", id="int-q-beyond-float"),
    pytest.param(1000.0, 3.0, 1.0, 10**400, "sample_rate_hz", id="sample-rate-beyond-float"),
    pytest.param(1000.0, 1e5, 1.0, 48_000, "gain_db", id="gain-power-overflow"),
    pytest.param(1000.0, -1e5, 1.0, 48_000, "gain_db", id="gain-power-underflow-to-zero"),
    # controls: already refused as ValueError before this regression set
    pytest.param(1000.0, 3.0, 5e-324, 48_000, "not finite", id="q-subnormal-nonfinite-coefficients"),
    pytest.param(5e-324, 3.0, 1.0, 48_000, "unit circle", id="f0-subnormal-pole-on-unit-circle"),
]


@pytest.mark.parametrize(("f0", "gain_db", "q", "fs", "message"), CONVERSION_AND_COEFFICIENT_FAILURES)
def test_unrepresentable_designs_raise_clear_value_error(f0, gain_db, q, fs, message):
    with pytest.raises(ValueError, match=message):
        peaking_eq_sos(f0, gain_db, q, fs)
    with pytest.raises(ValueError, match=message):
        apply_bell_eq(_noise(8, 1), centre_frequency_hz=f0, gain_db=gain_db, q=q, sample_rate_hz=fs)
