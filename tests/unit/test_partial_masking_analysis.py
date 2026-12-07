"""Partial completion reporting through the real directional analyzer (P1 partial reporting, ADR-059 Proposed).

Temporary synthetic numerical WAVs only, never musical, study or evaluation data. Values are combinatorial
completions of an experimental dist10 classification: not confidence, audibility or a balance target. No driver,
provider, MIDI or rendering object is constructed here.
"""

import dataclasses
import hashlib
import json

import numpy as np
import pytest
from masking_diagnosis_support import experimental_policy, experimental_request, scalars
from masking_support import TA, TB, Tokens, World, fixture_counts, state_of
from test_experimental_masking import change_source, experimental_world, measure, policy, small_world

from autonomous_mixing.adapters.dsp_analysis.directional_analysis import (
    EXPERIMENTAL_METRICS,
    EXPERIMENTAL_ROBUST_EXCEEDANCE_CELLS,
    EXPERIMENTAL_SIGNED_MARGIN_MEDIAN_DB,
    EXPERIMENTAL_SUPPORT_CELLS,
    PARTIAL_METRICS,
    RAW_GEOMETRIC_SUPPORT_CELLS,
    RAW_SIGNED_MARGIN_MEDIAN_DB,
)
from autonomous_mixing.adapters.journal import record_codec
from autonomous_mixing.core.diagnosis.masking import diagnose_experimental_masking
from autonomous_mixing.core.records.analysis import AnalysisEvidenceReference, AnalysisRequest
from autonomous_mixing.core.records.identifiers import ObservationId, VersionRef
from autonomous_mixing.core.records.masking_diagnosis import EXPERIMENTAL_DIAGNOSIS_METRICS
from autonomous_mixing.core.records.masking_measurement import (
    P1_FLOAT64_PROFILE,
    P1_PARTIAL_COMPLETION_REPORT,
    P1_PARTIAL_METRICS,
)
from autonomous_mixing.core.records.observation import AnalysisScope, AnalysisSpec, MeasuredScalar, Unavailable
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, Success

VALID, UNKNOWN, KNOWN, MAXIMUM, LOWER, UPPER = (m for m, _ in P1_PARTIAL_METRICS)
PARTIAL = (VALID, UNKNOWN, KNOWN, MAXIMUM, LOWER, UPPER)
LEGACY = tuple(EXPERIMENTAL_METRICS)
UNITS = {**EXPERIMENTAL_METRICS, **dict(P1_PARTIAL_METRICS)}
SAMPLES = np.arange(34560)
NO_SUPPORT = "experimental fixed support has no cells: the completion fraction is undefined"


def tone(amplitude):
    return np.rint(amplitude * np.sin(2 * np.pi * 1000 * SAMPLES / 44100)).astype(np.int16)


def request(w, plan):
    """``plan`` lists (masker, target, metrics) groups in request order."""
    interval = w.plan.prepared.supports[0].time_range
    definitions = tuple(w.job(m, a, b, time_range=interval, unit=UNITS[m]) for a, b, metrics in plan for m in metrics)
    metrics = tuple(dict.fromkeys(d.selector.metric for d in definitions))
    return AnalysisRequest(w.stems.state, AnalysisScope((TA, TB), interval), AnalysisSpec(w.spec, metrics),
                           definitions, w.stems.bindings)  # fmt: skip


def analyze(w, plan, analyzer=None):
    result = (analyzer or w.analyzer).analyze(request(w, plan))
    assert isinstance(result, Success), result
    return result.value


def by_metric(response, masker=TA):
    return {o.metric: o.result for o in response.observations if o.scope.track_ids[0] == masker}


def document(w, response, metric, masker=TA):
    obs = next(o for o in response.observations if o.metric == metric and o.scope.track_ids[0] == masker)
    ref = next(r for r in response.evidence if r.observation_id == obs.observation_id)
    return ref, json.loads((w.evidence_dir / f"{ref.content_sha256}.json").read_bytes())


def scalar(results, metric):
    value = results[metric]
    assert isinstance(value, MeasuredScalar), value
    return value.value


def assert_consistent(results, n):
    v, u, k = scalar(results, VALID), scalar(results, UNKNOWN), scalar(results, KNOWN)
    assert v + u == n and 0 <= k <= v and scalar(results, MAXIMUM) == k + u
    assert (scalar(results, LOWER), scalar(results, UPPER)) == (k / n, (k + u) / n)
    assert scalar(results, EXPERIMENTAL_SUPPORT_CELLS) == n
    return v, u, k


# --- B1: legacy-only controls (pinned on the unmodified tree, 2026-12-07) --------------------------------------------

PINS = {
    "experimental_pcm": (
        ["460307996e5d5a21dce2ae2e122112a30db0d36283d45b4d48de78f915fa01ae"],
        ["3"],
        "13d54e9fd8075a271c4d72d5eee571b823989f3b9cffc6c9bdd1e7414dd63a05",
    ),
    "experimental_float": (
        ["e0a26e2ea9fb1844c93a558420b708d248404665e71c54124cb7c8fa3b625e84"],
        ["4"],
        "7200b9e9b1bcd6fb8effe124491f129e851943c45c80a6ce31bf919162c5506b",
    ),
    "raw": (
        ["5fb03afabd1a26664c5c74b62a8797c1e9c0362b898d318d1eaedbd863cbbc89"],
        ["1"],
        "bfa1837245a0203a022fa2fa658c0b0dac34e5c7af91e0582b97e55ecd66fd80",
    ),
}


def pins(response):
    encoded = record_codec.dumps(record_codec.encode(response)).encode()
    return (
        sorted({r.content_sha256 for r in response.evidence}),
        sorted({r.schema.version for r in response.evidence}),
        hashlib.sha256(encoded).hexdigest(),
    )


def test_legacy_only_requests_keep_evidence_bytes_and_record_encodings(tmp_path):
    for name in ("pcm", "float", "raw"):
        (tmp_path / name).mkdir()
    assert pins(measure(experimental_world(tmp_path / "pcm")).value) == PINS["experimental_pcm"]
    float_world = experimental_world(tmp_path / "float", profile=P1_FLOAT64_PROFILE)
    assert pins(measure(float_world).value) == PINS["experimental_float"]
    w = World(tmp_path / "raw", {TA: fixture_counts("masker_1k_a8192"), TB: fixture_counts("target_2k_a1024")})
    raw = w.analyzer.analyze(w.request([w.job(RAW_SIGNED_MARGIN_MEDIAN_DB), w.job(RAW_GEOMETRIC_SUPPORT_CELLS)]))
    assert pins(raw.value) == PINS["raw"]


# --- B2/B3: identities ----------------------------------------------------------------------------------------------


def test_evidence_reference_accepts_schema_five_only_as_the_next_version():
    schema = "autonomous_mixing.p1_directional_evidence"
    AnalysisEvidenceReference(ObservationId("o"), VersionRef(schema, "5"), "a" * 64, "b" * 64)
    with pytest.raises(ValueError, match="unsupported analysis evidence schema"):
        AnalysisEvidenceReference(ObservationId("o"), VersionRef(schema, "6"), "a" * 64, "b" * 64)


def test_partial_catalogue_is_separate_from_the_legacy_and_diagnosis_vocabulary():
    assert P1_PARTIAL_COMPLETION_REPORT == VersionRef("p1.experimental.partial_completion", "1")
    assert [(m.name, m.version, unit) for m, unit in P1_PARTIAL_METRICS] == [
        ("p1.experimental.partial.valid_support_cells", "1", "cells"),
        ("p1.experimental.partial.unknown_support_cells", "1", "cells"),
        ("p1.experimental.partial.known_robust_cells", "1", "cells"),
        ("p1.experimental.partial.maximum_possible_robust_cells", "1", "cells"),
        ("p1.experimental.partial.robust_fraction_lower", "1", "fraction"),
        ("p1.experimental.partial.robust_fraction_upper", "1", "fraction"),
    ]
    assert PARTIAL_METRICS == dict(P1_PARTIAL_METRICS)
    assert not set(PARTIAL_METRICS) & set(EXPERIMENTAL_METRICS)
    assert [(m.name, unit) for m, unit in EXPERIMENTAL_DIAGNOSIS_METRICS] == [
        ("p1.experimental.support_cells", "cells"),
        ("p1.experimental.robust_exceedance_cells", "cells"),
        ("p1.experimental.longest_robust_run_seconds", "s"),
    ]


# --- B4-B7: values through the real analyzer ------------------------------------------------------------------------


def test_fully_valid_support_agrees_with_the_legacy_robust_count(tmp_path):
    w = experimental_world(tmp_path)
    n = w.plan.prepared.experimental_supports[0].cell_count
    results = by_metric(analyze(w, [(TA, TB, LEGACY + PARTIAL)]))
    v, u, k = assert_consistent(results, n)
    assert (v, u) == (n, 0) and k == scalar(results, EXPERIMENTAL_ROBUST_EXCEEDANCE_CELLS) > 0


def test_cut_into_the_masker_reports_partial_values_while_legacy_stays_unavailable(tmp_path):
    w = experimental_world(tmp_path)
    n = w.plan.prepared.experimental_supports[0].cell_count
    before = by_metric(analyze(w, [(TA, TB, LEGACY)]))
    cut = tone(8192)
    cut[len(cut) // 2 :] = tone(1)[len(cut) // 2 :]
    change_source(w, TA, cut)
    results = by_metric(analyze(w, [(TA, TB, LEGACY + PARTIAL)]))
    v, u, k = assert_consistent(results, n)
    assert 0 < u < n
    for metric in LEGACY:
        if metric != EXPERIMENTAL_SUPPORT_CELLS:
            assert results[metric] == Unavailable(
                "current nonzero masker leaves the experimental band-energy screen, or silent masker is not at quiet floor"
            )
    assert isinstance(before[EXPERIMENTAL_ROBUST_EXCEEDANCE_CELLS], MeasuredScalar)
    # Restoring the masker is a validity transition back to a complete classification.
    change_source(w, TA, tone(8192))
    restored = by_metric(analyze(w, [(TA, TB, LEGACY + PARTIAL)]))
    v, u, k = assert_consistent(restored, n)
    assert u == 0 and k == scalar(restored, EXPERIMENTAL_ROBUST_EXCEEDANCE_CELLS)


def test_boosted_target_values_are_reported_as_measured_without_assumed_direction(tmp_path):
    w = experimental_world(tmp_path)
    n = w.plan.prepared.experimental_supports[0].cell_count
    change_source(w, TB, tone(4096))
    results = by_metric(analyze(w, [(TA, TB, LEGACY + PARTIAL)]))
    v, u, k = assert_consistent(results, n)
    if u == 0:
        assert k == scalar(results, EXPERIMENTAL_ROBUST_EXCEEDANCE_CELLS)
    else:
        assert isinstance(results[EXPERIMENTAL_ROBUST_EXCEEDANCE_CELLS], Unavailable)


def test_support_below_the_legacy_minimum_still_has_descriptive_counts(tmp_path):
    w = experimental_world(tmp_path, p=policy(minimum_cells=10000))
    n = w.plan.prepared.experimental_supports[0].cell_count
    results = by_metric(analyze(w, [(TA, TB, LEGACY + PARTIAL)]))
    assert 0 < n < 10000
    assert_consistent(results, n)
    assert isinstance(results[EXPERIMENTAL_SIGNED_MARGIN_MEDIAN_DB], Unavailable)


def test_empty_frozen_support_has_zero_counts_and_unavailable_fractions(tmp_path):
    w = experimental_world(tmp_path, silent=True)
    results = by_metric(analyze(w, [(TA, TB, LEGACY + PARTIAL)]))
    assert scalar(results, EXPERIMENTAL_SUPPORT_CELLS) == 0
    assert [scalar(results, m) for m in (VALID, UNKNOWN, KNOWN, MAXIMUM)] == [0.0] * 4
    assert results[LOWER] == results[UPPER] == Unavailable(NO_SUPPORT)


def test_gapped_cells_follow_the_same_frozen_order_and_legacy_validity(tmp_path):
    from autonomous_mixing.adapters.dsp_analysis.directional_analysis import _experimental_values, _partial_completion
    from autonomous_mixing.adapters.dsp_analysis.front_end import dist10_clip_to_bands
    from autonomous_mixing.adapters.dsp_analysis.masking import directional_masking_margin_db
    from autonomous_mixing.adapters.dsp_analysis.masking_preparation import (
        noise_reference_digest,
        quiet_floor_bands,
        rounding_noise_band_energy,
    )
    from autonomous_mixing.core.records.masking_measurement import ExperimentalSupport

    w = experimental_world(tmp_path)
    a = dist10_clip_to_bands(tone(8192), sample_rate_hz=44100)
    b = dist10_clip_to_bands(tone(2048), sample_rate_hz=44100)
    cells = ((2, 6), (3, 6), (4, 6), (6, 6), (7, 6))  # gap at call 5
    t = a.thm.copy()
    for (call, band), m in zip(cells, (0.2, 0.5, 0.5, 0.5, 0.5), strict=True):
        t[call, band] = b.en[call, band] * 10 ** (m / 10)
    a = dataclasses.replace(a, thm=t)
    equal = float(directional_masking_margin_db(a.thm, b.en).margin_db[2, 6])
    p = policy(minimum_cells=1, margin_deadband_db=equal)
    noise, quiet = rounding_noise_band_energy(), quiet_floor_bands()
    fixed = ExperimentalSupport(w.plan.prepared.supports[0], p.digest, noise_reference_digest(noise), cells)
    legacy, audit = _experimental_values(a, b, fixed, p, noise, quiet)
    partial = _partial_completion(a, b, fixed, p, noise, quiet)
    assert audit["comparison_available"] and partial.unknown == 0
    assert partial.cell_classes == ("not_robust", "robust", "robust", "robust", "robust")
    assert partial.known_robust == legacy[EXPERIMENTAL_ROBUST_EXCEEDANCE_CELLS].value == 4
    e = b.en.copy()
    e[6, 6] = 0.0  # one target cell leaves the energy screen
    b = dataclasses.replace(b, en=e)
    legacy, audit = _experimental_values(a, b, fixed, p, noise, quiet)
    partial = _partial_completion(a, b, fixed, p, noise, quiet)
    assert not audit["comparison_available"]
    assert partial.cell_classes == ("not_robust", "robust", "robust", "unknown", "robust")
    assert (partial.known_robust, partial.maximum_possible_robust) == (3, 4)


# --- B8: non-interference -------------------------------------------------------------------------------------------


def test_supplemental_metrics_do_not_change_legacy_observations(tmp_path):
    w = experimental_world(tmp_path)
    alone = by_metric(analyze(w, [(TA, TB, LEGACY)], w.make()))
    mixed = by_metric(analyze(w, [(TA, TB, LEGACY + PARTIAL)], w.make()))
    assert {m: mixed[m] for m in LEGACY} == alone


def test_extra_partial_observations_do_not_change_experimental_diagnosis():
    pol = experimental_policy()
    values = [(100, 25, 4 * 576 / 44100), (100, 0, 0.0)]
    base = experimental_request(pol, values)
    extra = []
    for observation in scalars(pol, values):
        for metric, unit in P1_PARTIAL_METRICS:
            extra.append(dataclasses.replace(observation, observation_id=ObservationId(
                f"{observation.observation_id}-{metric.name}"), metric=metric, result=MeasuredScalar(1.0, unit)))  # fmt: skip
        break
    widened = dataclasses.replace(base, observations=base.observations + tuple(extra))
    first = diagnose_experimental_masking(base, policy=pol, identities=Tokens("id"))
    second = diagnose_experimental_masking(widened, policy=pol, identities=Tokens("id"))
    assert first == second


# --- B9/B10: schema-5 evidence ---------------------------------------------------------------------------------------


def compare_with_legacy(mixed, legacy, legacy_count):
    assert (mixed["schema_version"], "partial" not in legacy) == (5, True)
    unchanged = set(legacy) - {"schema_version", "observations"}
    assert set(mixed) - {"partial"} == set(legacy)
    assert {k: mixed[k] for k in unchanged} == {k: legacy[k] for k in unchanged}
    assert mixed["observations"][:legacy_count] == legacy["observations"]
    added = mixed["observations"][legacy_count:]
    assert [entry["metric"] for entry in added] == [[m.name, m.version] for m in PARTIAL]


@pytest.mark.parametrize("profile", [None, P1_FLOAT64_PROFILE])
def test_mixed_group_writes_schema_five_and_other_groups_keep_their_version(tmp_path, profile):
    w = experimental_world(tmp_path, profile=profile)
    old = "4" if profile else "3"
    legacy = analyze(w, [(TA, TB, LEGACY)], w.make())
    mixed = analyze(w, [(TA, TB, LEGACY + PARTIAL), (TB, TA, LEGACY)], w.make())
    ref5, doc5 = document(w, mixed, VALID)
    ref_old, doc_old = document(w, legacy, EXPERIMENTAL_SUPPORT_CELLS)
    assert (ref5.schema.version, ref_old.schema.version) == ("5", old)
    assert {r.schema.version for r in mixed.evidence if r.content_sha256 == ref5.content_sha256} == {"5"}
    reverse_ref, reverse_doc = document(w, mixed, EXPERIMENTAL_SUPPORT_CELLS, masker=TB)
    assert reverse_ref.schema.version == old and "partial" not in reverse_doc
    compare_with_legacy(doc5, doc_old, len(LEGACY))
    if profile:
        assert all(len(s["analysis_sha256"]) == 64 and s["analysis_transform"] for s in doc5["sources"].values())
    block, results = doc5["partial"], by_metric(mixed)
    fixed = w.plan.prepared.experimental_supports[0]
    assert block["report"] == [P1_PARTIAL_COMPLETION_REPORT.name, P1_PARTIAL_COMPLETION_REPORT.version]
    assert (block["support_digest"], block["policy_digest"]) == (fixed.digest, fixed.policy_digest)
    assert block["cell_count"] == len(block["cell_class"]) == fixed.cell_count
    assert block["cell_class"].count("unknown") == block["unknown"] == scalar(results, UNKNOWN)
    assert block["cell_class"].count("robust") == block["known_robust"] == scalar(results, KNOWN)
    assert (block["valid"], block["maximum_possible_robust"]) == (scalar(results, VALID), scalar(results, MAXIMUM))
    assert (block["fraction_lower"], block["fraction_upper"]) == (scalar(results, LOWER), scalar(results, UPPER))
    w.make().verify_evidence(mixed, state=w.stems.state)  # B10: restart on a new analyzer instance


def test_partial_metrics_require_an_explicit_experimental_policy_before_read(tmp_path, monkeypatch):
    import autonomous_mixing.adapters.dsp_analysis.directional_analysis as analysis

    w = small_world(tmp_path)
    monkeypatch.setattr(analysis, "read_dist10_member", lambda *a, **k: pytest.fail("read without policy"))
    definitions = (w.job(VALID, unit="cells"),)
    result = w.analyzer.analyze(w.request(definitions))
    assert isinstance(result, PortFailure) and "explicit experimental policy" in result.message
    wrong_unit = w.analyzer.analyze(w.request((w.job(LOWER, unit="cells"),)))
    assert isinstance(wrong_unit, PortFailure) and wrong_unit.code is PortFailureCode.UNSUPPORTED


# --- B11: tampering with re-hashed files reaches the semantic checks --------------------------------------------------


def rewrite(w, response, sha, mutate, *, version=None):
    doc = json.loads((w.evidence_dir / f"{sha}.json").read_bytes())
    mutate(doc)
    payload = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    digest = hashlib.sha256(payload).hexdigest()
    (w.evidence_dir / f"{digest}.json").write_bytes(payload)
    evidence = tuple(
        dataclasses.replace(r, content_sha256=digest, schema=VersionRef(r.schema.name, version or r.schema.version))
        if r.content_sha256 == sha
        else r
        for r in response.evidence
    )
    return dataclasses.replace(response, evidence=evidence)


def first_valid_target_cell(doc):
    flags = doc["experimental"]["current_flags"]
    i = next(i for i, c in enumerate(doc["partial"]["cell_class"]) if c != "unknown" and not flags["target_silent"][i])
    return i, doc["experimental"]["cells"][i]


def _set(doc, path, value):
    *parents, last = path
    for key in parents:
        doc = doc[key]
    doc[last] = value


def _flip_class(doc):
    classes = doc["partial"]["cell_class"]
    classes[0] = "unknown" if classes[0] != "unknown" else "robust"


def _flip_flag(doc):
    flags = doc["experimental"]["current_flags"]["target_low_energy"]
    flags[0] = not flags[0]


def _margin(doc):
    call, band = doc["experimental"]["cells"][0]
    doc["margin_db"][call][band] = (doc["margin_db"][call][band] or 0.0) + 1.0


def _energy(doc):
    i, (call, band) = first_valid_target_cell(doc)
    doc["target_energy"][call][band] = 1e-30  # far below the energy screen; stored flags and block left unchanged


TAMPER = [
    (lambda d: _set(d, ("partial", "known_robust"), d["partial"]["known_robust"] + 1), "partial completion differs"),
    (lambda d: _set(d, ("partial", "cell_count"), d["partial"]["cell_count"] + 1), "partial completion differs"),
    (_flip_class, "partial completion differs"),
    (lambda d: _set(d, ("partial", "report"), ["p1.experimental.partial_completion", "2"]), "partial report"),
    (_flip_flag, "current flags differ from recomputation"),
    (_margin, "margins differ from recomputation"),
    (_energy, "current flags differ from recomputation"),
    (lambda d: _set(d, ("experimental", "cells"), d["experimental"]["cells"][1:]), "differs from manifest"),
    (lambda d: _set(d, ("experimental", "support_digest"), "0" * 64), "differs from manifest"),
    (lambda d: d.pop("partial"), "schema-five evidence requires a partial block"),
]


@pytest.mark.parametrize("mutate,reason", TAMPER)
def test_tampered_schema_five_evidence_is_refused_for_its_reason(tmp_path, mutate, reason):
    w = experimental_world(tmp_path)
    response = analyze(w, [(TA, TB, LEGACY + PARTIAL)])
    ref, _ = document(w, response, VALID)
    changed = rewrite(w, response, ref.content_sha256, mutate)
    with pytest.raises(ValueError, match=reason):
        w.make().verify_evidence(changed, state=w.stems.state)


def test_consistent_rewrite_that_flips_nothing_is_not_claimed_detectable(tmp_path):
    """Scope pin: the verifier checks internal consistency, not authenticity (no waveform reanalysis).

    An off-support energy edit with a consistently recomputed margin grid changes no flag, class, count or
    observation, so it passes. An inconsistent version of the same edit is caught.
    """
    from autonomous_mixing.adapters.dsp_analysis.masking import directional_masking_margin_db

    w = experimental_world(tmp_path)
    response = analyze(w, [(TA, TB, LEGACY + PARTIAL)])
    ref, doc = document(w, response, VALID)
    on_support = {tuple(c) for c in doc["experimental"]["cells"]}
    call, band = next((k, b) for k in range(len(doc["target_energy"])) for b in range(21)
                      if (k, b) not in on_support and doc["target_energy"][k][b] > 0)  # fmt: skip

    def nudge(d, *, consistent):
        d["target_energy"][call][band] *= 2.0
        if consistent:
            grid = directional_masking_margin_db(np.array(d["masker_threshold"]), np.array(d["target_energy"]))
            d["margin_db"] = [[float(v) if np.isfinite(v) else None for v in row] for row in grid.margin_db]

    passes = rewrite(w, response, ref.content_sha256, lambda d: nudge(d, consistent=True))
    w.make().verify_evidence(passes, state=w.stems.state)
    caught = rewrite(w, response, ref.content_sha256, lambda d: nudge(d, consistent=False))
    with pytest.raises(ValueError, match="margins differ from recomputation"):
        w.make().verify_evidence(caught, state=w.stems.state)


def _overflow(doc, key):
    doc[key][0][0] = 10**400  # a canonical JSON integer beyond binary64 range


@pytest.mark.parametrize(
    "mutate,reason",
    [
        (lambda d: d.update(partial=[]), "partial block must be an object"),
        (lambda d: d.update(partial="partial"), "partial block must be an object"),
        (lambda d: d.update(partial=None), "partial block must be an object"),
        (lambda d: _overflow(d, "masker_threshold"), "stored masker threshold is not a finite numeric grid"),
        (lambda d: _overflow(d, "masker_energy"), "stored masker energy is not a finite numeric grid"),
        (lambda d: _overflow(d, "target_energy"), "stored target energy is not a finite numeric grid"),
    ],
)
def test_malformed_schema_five_values_are_refused_as_evidence_errors(tmp_path, mutate, reason):
    """Malformed stored data is a verification failure (ValueError), never an escaping AttributeError/OverflowError."""
    w = experimental_world(tmp_path)
    response = analyze(w, [(TA, TB, LEGACY + PARTIAL)])
    ref, _ = document(w, response, VALID)
    changed = rewrite(w, response, ref.content_sha256, mutate)
    with pytest.raises(ValueError, match=reason):
        w.make().verify_evidence(changed, state=w.stems.state)


@pytest.mark.parametrize("field", ["value", "unit"])
def test_partial_observation_not_matching_recomputation_is_refused(tmp_path, field):
    w = experimental_world(tmp_path)
    response = analyze(w, [(TA, TB, LEGACY + PARTIAL)])
    target = next(o for o in response.observations if o.metric == KNOWN)
    result = MeasuredScalar(target.result.value + 1, "cells") if field == "value" else MeasuredScalar(
        target.result.value, "fraction")  # fmt: skip
    observations = tuple(dataclasses.replace(o, result=result) if o == target else o for o in response.observations)
    with pytest.raises(ValueError, match="partial observation differs from recomputation"):
        w.make().verify_evidence(dataclasses.replace(response, observations=observations), state=w.stems.state)


def test_changed_source_hash_is_refused_for_schema_five(tmp_path):
    w = experimental_world(tmp_path)
    response = analyze(w, [(TA, TB, LEGACY + PARTIAL)])
    first = w.stems.state.audio.artifacts[0]
    changed = state_of((dataclasses.replace(first, content_hash="0" * 64), *w.stems.state.audio.artifacts[1:]))
    with pytest.raises(ValueError, match="evidence source hash differs"):
        w.make().verify_evidence(response, state=changed)


def test_partial_observation_cannot_be_backed_by_older_evidence(tmp_path):
    w = experimental_world(tmp_path)
    response = analyze(w, [(TA, TB, LEGACY + PARTIAL)])
    ref, _ = document(w, response, VALID)

    def downgrade(doc):
        doc.pop("partial")
        doc["schema_version"] = 3

    changed = rewrite(w, response, ref.content_sha256, downgrade, version="3")
    with pytest.raises(ValueError, match="partial metric requires schema-five evidence"):
        w.make().verify_evidence(changed, state=w.stems.state)


def test_older_evidence_cannot_carry_a_partial_block(tmp_path):
    w = experimental_world(tmp_path)
    legacy = analyze(w, [(TA, TB, LEGACY)], w.make())
    mixed = analyze(w, [(TA, TB, LEGACY + PARTIAL)], w.make())
    _, doc5 = document(w, mixed, VALID)
    ref, _ = document(w, legacy, EXPERIMENTAL_SUPPORT_CELLS)
    changed = rewrite(w, legacy, ref.content_sha256, lambda d: d.update(partial=doc5["partial"]))
    with pytest.raises(ValueError, match="only schema-five evidence carries a partial block"):
        w.make().verify_evidence(changed, state=w.stems.state)


# --- B12: failure paths stay failures --------------------------------------------------------------------------------


def evidence_files(w):
    return sorted(p.name for p in w.evidence_dir.glob("*.json"))


def test_geometry_change_is_a_failure_without_partial_values(tmp_path):
    w = experimental_world(tmp_path)
    before = evidence_files(w)
    change_source(w, TA, tone(8192)[:-576])
    result = w.analyzer.analyze(request(w, [(TA, TB, LEGACY + PARTIAL)]))
    assert isinstance(result, PortFailure) and result.code is PortFailureCode.INVALID_INPUT
    assert evidence_files(w) == before


def test_missing_manifest_or_unreadable_source_is_a_failure_without_partial_values(tmp_path):
    w = experimental_world(tmp_path)
    before = evidence_files(w)
    (w.stems.root / f"{w.stems.artifacts[TB].location}").unlink()
    unreadable = w.analyzer.analyze(request(w, [(TA, TB, LEGACY + PARTIAL)]))
    assert isinstance(unreadable, PortFailure) and unreadable.code is PortFailureCode.UNAVAILABLE
    (w.plans_dir / f"{w.plan.prepared_digest}.json").unlink()
    missing = w.make().analyze(request(w, [(TA, TB, LEGACY + PARTIAL)]))
    assert isinstance(missing, PortFailure)
    assert evidence_files(w) == before
