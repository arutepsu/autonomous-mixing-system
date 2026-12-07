"""Partial completion of the experimental fixed-support classification (pure helper, P1 partial reporting).

Synthetic flag/margin vectors only, never audio or evaluation data. The exhaustive enumeration checks combinatorial
arithmetic over an experimental classification, not perceptual validity, confidence or audibility.
"""

import itertools
import math

import numpy as np
import pytest

from autonomous_mixing.adapters.dsp_analysis.partial_masking import classify_partial

DEADBAND = 0.02
KEYS = (
    "masker_silent",
    "target_silent",
    "masker_low_energy",
    "target_low_energy",
    "quiet_elevation_insufficient",
    "quiet_floor",
    "nonfinite",
)


def cell(margin=1.0, **flags):
    row = dict.fromkeys(KEYS, False)
    row.update(flags)
    return row, margin


def run(*cells, deadband=DEADBAND):
    flags = {k: np.array([c[0][k] for c in cells], dtype=bool) for k in KEYS}
    margins = np.array([c[1] for c in cells], dtype=np.float64)
    return classify_partial(flags, margins, deadband)


def counts(result):
    return (result.cell_count, result.valid, result.unknown, result.known_robust, result.maximum_possible_robust)


def test_fully_valid_support_is_an_exact_count():
    r = run(cell(1.0), cell(0.5), cell(-3.0))
    assert counts(r) == (3, 3, 0, 2, 2)
    assert r.cell_classes == ("robust", "robust", "not_robust")
    assert r.fraction_lower == r.fraction_upper == 2 / 3


def test_mixed_and_single_unknown_keep_the_original_denominator():
    r = run(cell(1.0), cell(1.0, target_silent=True), cell(-1.0), cell(float("nan")))
    assert counts(r) == (4, 2, 2, 1, 3)
    assert (r.fraction_lower, r.fraction_upper) == (1 / 4, 3 / 4)
    one = run(cell(1.0), cell(1.0), cell(1.0, target_low_energy=True))
    assert counts(one) == (3, 2, 1, 2, 3)
    assert (one.fraction_lower, one.fraction_upper) == (2 / 3, 1.0)


def test_all_unknown_is_explicitly_uninformative():
    r = run(cell(1.0, target_silent=True), cell(1.0, nonfinite=True))
    assert counts(r) == (2, 0, 2, 0, 2)
    assert (r.fraction_lower, r.fraction_upper) == (0.0, 1.0)


def test_empty_support_has_zero_counts_and_no_fraction():
    r = run()
    assert counts(r) == (0, 0, 0, 0, 0)
    assert r.fraction_lower is None and r.fraction_upper is None
    assert r.cell_classes == ()


def test_deadband_equality_is_not_robust_and_next_float_is():
    r = run(cell(DEADBAND), cell(math.nextafter(DEADBAND, math.inf)))
    assert r.cell_classes == ("not_robust", "robust")


def test_masker_validity_mirrors_the_current_quiet_floor_exception():
    r = run(
        cell(-5.0, masker_silent=True, quiet_floor=True, masker_low_energy=True),  # exact silent at floor: valid
        cell(-5.0, masker_silent=True),  # silent but not at the quiet floor
        cell(-5.0, masker_low_energy=True),  # nonzero masker below the energy screen
        cell(-5.0, masker_low_energy=True, quiet_floor=True),  # floor alone does not excuse a nonzero masker
    )
    assert r.cell_classes == ("not_robust", "unknown", "unknown", "unknown")
    assert dict(r.unknown_predicates)["invalid_masker"] == 3


def test_target_and_nonfinite_predicates_make_cells_unknown():
    r = run(
        cell(1.0, target_silent=True),
        cell(1.0, target_low_energy=True),
        cell(1.0, nonfinite=True),
        cell(float("nan")),
        cell(float("inf")),
    )
    assert r.cell_classes == ("unknown",) * 5
    assert dict(r.unknown_predicates) == {"target_silent": 1, "target_low_energy": 1, "invalid_masker": 0,
                                          "nonfinite": 3}  # fmt: skip


def test_overlapping_predicates_are_counted_per_predicate_but_cells_once():
    r = run(cell(1.0, target_silent=True, target_low_energy=True, masker_low_energy=True))
    assert r.unknown == 1
    assert dict(r.unknown_predicates) == {"target_silent": 1, "target_low_energy": 1, "invalid_masker": 1,
                                          "nonfinite": 0}  # fmt: skip


def test_quiet_elevation_screen_alone_is_deliberately_not_a_current_predicate():
    r = run(cell(1.0, quiet_elevation_insufficient=True))
    assert r.cell_classes == ("robust",)


@pytest.mark.parametrize(
    "flags,margins,deadband",
    [
        ({k: np.zeros(2, bool) for k in KEYS if k != "nonfinite"}, np.zeros(2), DEADBAND),
        ({k: np.zeros(3, bool) for k in KEYS}, np.zeros(2), DEADBAND),
        ({k: np.zeros(2) for k in KEYS}, np.zeros(2), DEADBAND),
        ({k: np.zeros(2, bool) for k in KEYS}, np.zeros((2, 1)), DEADBAND),
        ({k: np.zeros(2, bool) for k in KEYS}, np.zeros(2), float("nan")),
        ({k: np.zeros(2, bool) for k in KEYS}, np.zeros(2), True),
    ],
)
def test_malformed_inputs_are_wiring_errors(flags, margins, deadband):
    with pytest.raises(ValueError):
        classify_partial(flags, margins, deadband)


# --- exhaustive arithmetic check against an independent oracle -------------------------------------------------------

UNKNOWN_KINDS = (
    dict(margin=1.0, target_silent=True),
    dict(margin=1.0, target_low_energy=True),
    dict(margin=1.0, masker_low_energy=True),
    dict(margin=1.0, masker_silent=True),
    dict(margin=1.0, nonfinite=True),
    dict(margin=float("nan")),
)


def representative(kind: str, index: int):
    if kind == "R":
        return cell(DEADBAND + 1.0)
    if kind == "N":
        return cell(DEADBAND if index % 2 else -1.0)
    return cell(**UNKNOWN_KINDS[index % len(UNKNOWN_KINDS)])


def test_every_small_ternary_pattern_and_binary_completion():
    patterns = completions = 0
    for n in range(1, 7):
        for pattern in itertools.product("RNU", repeat=n):
            patterns += 1
            r = run(*(representative(kind, i) for i, kind in enumerate(pattern)))
            k, u = pattern.count("R"), pattern.count("U")
            v = n - u
            assert r.cell_classes == tuple({"R": "robust", "N": "not_robust", "U": "unknown"}[c] for c in pattern)
            assert counts(r) == (n, v, u, k, k + u)
            assert r.valid + r.unknown == r.cell_count and 0 <= r.known_robust <= r.valid
            assert (r.fraction_lower, r.fraction_upper) == (k / n, (k + u) / n)
            seen = set()
            for completion in itertools.product((False, True), repeat=u):
                completions += 1
                robust = k + sum(completion)
                assert r.known_robust <= robust <= r.maximum_possible_robust
                assert r.fraction_lower <= robust / n <= r.fraction_upper
                seen.add(robust)
            assert min(seen) == r.known_robust and max(seen) == r.maximum_possible_robust
    assert (patterns, completions) == (1092, 5460)
