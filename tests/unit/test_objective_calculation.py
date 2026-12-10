"""Synthetic C1 objective-calculation contracts. No study data, provider, audio or host operation."""

import hashlib
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction

import decision_support as ds
import pytest

from autonomous_mixing.adapters.decision_agent.config import ClaudeConfig
from autonomous_mixing.adapters.decision_agent.prompt import build_claude_request
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.admission.capabilities import build_action_capability_view
from autonomous_mixing.core.loop.objective_calculation import calculate_objective_gain, project_objective_gain
from autonomous_mixing.core.records.admission import ActionAdmissionPolicy, TrackGainPermission
from autonomous_mixing.core.records.capabilities import GainBounds, RendererCapabilities
from autonomous_mixing.core.records.context import AssertionSource
from autonomous_mixing.core.records.identifiers import (
    ConditionId,
    CriteriaId,
    ObservationId,
    VerificationResultId,
    VersionRef,
)
from autonomous_mixing.core.records.mix import (
    EqRule,
    GainRule,
    LevelPolicy,
    NumericalPrecision,
    OutputContainer,
    ProcessingSpec,
    SampleEncoding,
    SummationOrder,
)
from autonomous_mixing.core.records.objective_calculation import (
    OBJECTIVE_GAIN_ALGORITHM,
    ObjectiveGainCalculation,
    ObjectiveGainInputs,
    ObjectiveGainProjection,
    ProjectedObjectiveCondition,
)
from autonomous_mixing.core.records.objective_calculation import ObjectiveGainReason as R
from autonomous_mixing.core.records.objective_calculation import ObjectiveGainStatus as S
from autonomous_mixing.core.records.objective_calculation import ProjectedConditionStatus as PS
from autonomous_mixing.core.records.objectives import ApprovedObjective, ObjectiveDirection, ObjectiveEvidence
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar, TimeRange, Unavailable
from autonomous_mixing.core.records.verification import (
    AbsoluteGuard,
    AcceptanceCriteria,
    AssessmentMode,
    BaselineReference,
    CheckStatus,
    ComparisonOperator,
    DeltaGuard,
    ImprovementCondition,
    ImprovementDirection,
    MetricSelector,
    TargetCondition,
    TargetStatus,
    Verdict,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement, VerificationAssessment
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition, SourceRequirement, StateEvidence
from autonomous_mixing.core.verification.assessment import assess_verification

RMS = VersionRef("audio.sample_rms_dbfs", "1")
ALIGN = VersionRef("synthetic-alignment", "1")
TARGET = ConditionId("calculator-target")
IMPROVE = ConditionId("calculator-improve")
GUARD = ConditionId("calculator-floor")


def scene(
    *,
    level=-20.0,
    target=-20.75,
    current=0.0,
    low=-6.0,
    high=6.0,
    minimum=0.01,
    operator=ComparisonOperator.LE,
    metric=RMS,
    unit="dBFS",
    scope=None,
):
    scope = scope or AnalysisScope((ds.T2,), TimeRange(0.0, 60.0))
    st = ds.state(gains=(0.0, current, 0.0))
    observation = replace(
        ds.observation("calculator-observation", ("in-t2",), tracks=(ds.T2,), value=level),
        metric=metric,
        scope=scope,
        result=MeasuredScalar(level, unit),
    )
    selector = MetricSelector(metric, scope)
    lower = operator in (ComparisonOperator.LE, ComparisonOperator.LT)
    t = TargetCondition(TARGET, selector, operator, MeasuredScalar(target, unit))
    improvement = ImprovementCondition(
        IMPROVE,
        selector,
        ImprovementDirection.LOWER if lower else ImprovementDirection.HIGHER,
        MeasuredScalar(minimum, unit),
    )
    guard = AbsoluteGuard(
        GUARD,
        selector,
        ComparisonOperator.GE if lower else ComparisonOperator.LE,
        MeasuredScalar(target - 0.05 if lower else target + 0.05, unit),
    )
    criteria = AcceptanceCriteria(CriteriaId("calculator-criteria"), "1", (t,), (improvement,), (guard,))
    policy = ActionAdmissionPolicy(
        VersionRef("calculator-policy", "1"), st.project_id, (TrackGainPermission(ds.T2, low, high),)
    )
    renderer = RendererCapabilities(VersionRef("calculator-renderer", "1"), GainBounds(low, high))
    processing = ProcessingSpec(
        VersionRef("calculator-processing", "1"),
        NumericalPrecision.FLOAT64,
        GainRule.DB_AMPLITUDE,
        SummationOrder.RECIPE_SEQUENTIAL,
        LevelPolicy.PRESERVE,
        OutputContainer.WAV,
        SampleEncoding.FLOAT64,
    )
    s = ds.situation(
        entries=(), state=st, observations=(observation,), criteria=criteria, diagnosis=ds.diagnosis(candidates=False)
    )
    s = replace(
        s,
        capabilities=build_action_capability_view(
            state=st, scope=s.scope, context=s.context, policy=policy, renderer=renderer
        ),
    )
    source = st.audio.artifact_for(observation.artifact_ids[0])
    definition = MeasurementDefinition(
        selector,
        unit,
        observation.analysis_spec,
        observation.analyzer,
        ALIGN,
        (
            SourceRequirement(
                source.kind,
                source.source_track_ids,
                source.render_spec,
                source.sample_rate_hz,
                source.channel_count,
                source.timeline_start_seconds,
                source.frame_count,
            ),
        ),
    )
    assessment = VerificationAssessment(
        VerificationResultId("calculator-assessment"),
        AssessmentMode.INITIAL,
        criteria,
        tuple(ConditionMeasurement(cid, definition) for cid in (TARGET, IMPROVE, GUARD)),
        StateEvidence(st, s.observations, ALIGN),
        None,
        None,
    )
    approval = ApprovedObjective(
        TARGET,
        ds.T2,
        ObjectiveDirection.LOWER if lower else ObjectiveDirection.HIGHER,
        metric,
        scope,
        operator,
        t.threshold,
        "Synthetic numerical objective, not a musical judgement.",
        AssertionSource("labelled-fixture", ds.UTC),
    )
    return dict(
        situation=s,
        objectives=(ObjectiveEvidence(approval, assessment, assess_verification(assessment)),),
        policy=policy,
        renderer=renderer,
        processing_spec=processing,
    )


def reseal(data, *, situation=None, approval=None, assessment=None):
    data = dict(data)
    s = situation or data["situation"]
    ev = data["objectives"][0]
    a = assessment or replace(
        ev.assessment,
        criteria=s.criteria,
        assessed=replace(ev.assessment.assessed, state=s.state, observations=s.observations),
    )
    data.update(situation=s, objectives=(ObjectiveEvidence(approval or ev.approval, a, assess_verification(a)),))
    return data


def recap(data, **changes):
    d = {**data, **changes}
    s = d["situation"]
    return {
        **d,
        "situation": replace(
            s,
            capabilities=build_action_capability_view(
                state=s.state, scope=s.scope, context=s.context, policy=d["policy"], renderer=d["renderer"]
            ),
        ),
    }


def legacy_bytes():
    d = scene()
    s = d["situation"]
    ev = d["objectives"][0]
    request = build_claude_request(
        s,
        config=ClaudeConfig("claude-sonnet-4-6", "2023-06-01", 2048, 0.0, 60.0, 262144, 1048576),
        exchange_id="calculator-compatibility",
        requested_at=ds.UTC,
        objectives=(ev,),
    )
    values = {
        name: dumps(encode(value)).encode()
        for name, value in [
            ("state", s.state),
            ("criteria", s.criteria),
            ("policy", d["policy"]),
            ("renderer", d["renderer"]),
            ("processing", d["processing_spec"]),
            ("objective", ev),
            ("request", request),
        ]
    }
    return {**values, "provider_body": request.request_text.encode(), "packet": request.packet.payload.encode()}


LEGACY_PINS = {
    "state": "37130d85891f8852d8bdc54257edb07e0aafa8d1e22a4a9a3de5c7cb871f75bd",
    "criteria": "8508fd7c22266e6c181d9a06d0617934703797c6b7fdca711e71f5502474a334",
    "policy": "c6000d67d3e5dc66c9a9314b837601f33c345ecd789c6dff98998e7c507088d0",
    "renderer": "8ccfed300cfcfe2aef7bd9e1ec65086c1365d3ae7d8e885446e491c3857a3342",
    "processing": "149bd539198eeea69c21398bc3ca5dded601d6fc56c7ef9f7f0044a34a3b389e",
    "objective": "da7a9a95ec90d237cdb5a56d9b547853d7a0cfaf15f12544b683d1887f1c42b0",
    "request": "6f50790684e212c7fb6cb78c55e3f11c82131b66c24f7172dd78870c0d04f134",
    "provider_body": "6898b37a23b1c5e6cbf456540a132693f546604c5d34e55a4f917d98fb9e1420",
    "packet": "400c5a37f1c90f65d9e45b271703f7d2baa70539cf0634ba55d083f3e62a6147",
}


def conditions(projection):
    return {c.condition_id: c for c in projection.conditions}


def test_legacy_bytes_are_pinned_before_implementation():
    assert {k: hashlib.sha256(v).hexdigest() for k, v in legacy_bytes().items()} == LEGACY_PINS


@pytest.mark.parametrize(
    "level,target,current,operator,expected",
    [
        (-20.0, -20.75, 0.0, ComparisonOperator.LE, -0.75),
        (-20.0, -17.75, 0.0, ComparisonOperator.GE, 2.25),
        (-20.0, -23.0, 0.0, ComparisonOperator.LE, -3.0),
        (-18.5, -20.0, 1.5, ComparisonOperator.LE, 0.0),
        (-21.5, -20.0, -1.5, ComparisonOperator.GE, 0.0),
        (-20.0, -20.25, 2.0, ComparisonOperator.LE, 1.75),
        (-20.0, -19.75, -2.0, ComparisonOperator.GE, -1.75),
        (-20.0, -20.001, 0.0, ComparisonOperator.LE, -0.001),
    ],
)
def test_absolute_arithmetic_and_legitimate_zero_resets(level, target, current, operator, expected):
    d = scene(level=level, target=target, current=current, operator=operator)
    before = dumps(encode(d["situation"]))
    r = calculate_objective_gain(**d)
    assert r.status is S.COMPUTED and r.offered_gain_db == pytest.approx(expected, abs=1e-12)
    assert r.projection.predicted_rms_dbfs == pytest.approx(target, abs=1e-12)
    assert r.inputs.current_gain_db == current and dumps(encode(d["situation"])) == before
    assert r.algorithm == OBJECTIVE_GAIN_ALGORITHM


@pytest.mark.parametrize("current", [-2.0, 0.0, 2.0])
@pytest.mark.parametrize("delta", [-2.0, -0.5, 0.25, 1.75])
def test_fraction_oracle_independent_of_case_ids(current, delta):
    op = ComparisonOperator.LE if delta < 0 else ComparisonOperator.GE
    d = scene(level=-18.0, target=-18.0 + delta, current=current, operator=op)
    r = calculate_objective_gain(**d)
    expected = float(Fraction(current) + Fraction(delta))
    assert r.status is S.COMPUTED and r.offered_gain_db == expected


@pytest.mark.parametrize(
    "target,operator", [(-19.0, ComparisonOperator.LE), (-21.0, ComparisonOperator.GE), (-20.0, ComparisonOperator.LE)]
)
def test_already_met_inequality_does_not_move_to_boundary(target, operator):
    r = calculate_objective_gain(**scene(target=target, operator=operator))
    assert r.status is S.TARGET_MET and r.offered_gain_db is None and r.projection is None


def test_projector_evaluates_met_objective_without_making_it_actionable():
    d = scene(target=-20.0)
    p = project_objective_gain(**d, candidate_absolute_gain_db=-0.02)
    assert p.status is S.COMPUTED and p.inputs.target_met is True
    assert calculate_objective_gain(**d).status is S.TARGET_MET


def test_interior_and_overshoot_and_wrong_side_keep_raw_checks_separate():
    d = scene()
    inside = project_objective_gain(**d, candidate_absolute_gain_db=-0.78)
    over = project_objective_gain(**d, candidate_absolute_gain_db=-1.25)
    near = project_objective_gain(**d, candidate_absolute_gain_db=-0.725)
    assert conditions(inside)[TARGET].status is conditions(inside)[GUARD].status is PS.SATISFIED
    assert conditions(over)[TARGET].status is PS.SATISFIED and conditions(over)[GUARD].status is PS.VIOLATED
    assert conditions(near)[TARGET].status is PS.VIOLATED and abs(near.predicted_rms_dbfs - (-20.75)) < 0.05
    assert inside.candidate_gain_db != calculate_objective_gain(**d).offered_gain_db


@pytest.mark.parametrize("low,high,offered", [(-0.75, 0.0, True), (-0.74, 0.0, False), (-6.0, -0.8, False)])
def test_central_solution_bounds_are_exact_and_never_clamped(low, high, offered):
    d = scene(low=low, high=high)
    r = calculate_objective_gain(**d)
    assert (r.status is S.COMPUTED) == offered
    if not offered:
        assert r.reason is R.OUTSIDE_BOUNDS and r.offered_gain_db is None
        assert r.projection.candidate_gain_db == -0.75 and not r.projection.within_gain_bounds


def test_an_out_of_bounds_projection_reports_actual_candidate():
    p = project_objective_gain(**scene(), candidate_absolute_gain_db=-7.0)
    assert p.status is S.COMPUTED and p.candidate_gain_db == -7.0 and not p.within_gain_bounds


def test_known_absolute_guard_conflict_does_not_claim_global_infeasibility():
    d = scene()
    s = d["situation"]
    g = replace(s.criteria.guards[0], threshold=MeasuredScalar(-20.5, "dBFS"))
    s = replace(s, criteria=replace(s.criteria, guards=(g,)))
    d = reseal(d, situation=s)
    r = calculate_objective_gain(**d)
    assert r.status is S.UNAVAILABLE and r.reason is R.ABSOLUTE_GUARD_CONFLICT and r.offered_gain_db is None
    assert conditions(r.projection)[GUARD].status is PS.VIOLATED


def test_improvement_failure_is_not_new_rejection_of_reached_target():
    d = scene(minimum=2.0)
    r = calculate_objective_gain(**d)
    assert r.status is S.COMPUTED and conditions(r.projection)[IMPROVE].status is PS.VIOLATED
    # Existing real ATTEMPT verifier: target reached, guard passes, available improvement fails -> accepted.
    s = d["situation"]
    ev = d["objectives"][0]
    st = replace(
        s.state,
        snapshot=replace(s.state.snapshot, revision=ds.Revision("r3")),
        processing=replace(s.state.processing, revision=ds.Revision("r3")),
        audio=replace(s.state.audio, revision=ds.Revision("r3")),
    )
    obs = replace(
        s.observations[0], observation_id=ObservationId("candidate-observation"), result=MeasuredScalar(-20.75, "dBFS")
    )
    a = replace(
        ev.assessment,
        mode=AssessmentMode.ATTEMPT,
        assessed=StateEvidence(st, (obs,), ALIGN),
        before=ev.assessment.assessed,
    )
    actual = assess_verification(a)
    assert (
        actual.verdict is Verdict.ACCEPTED
        and next(c for c in actual.checks if c.condition_id == IMPROVE).status is CheckStatus.FAIL
    )


def test_combined_peak_and_delta_guards_are_not_projected():
    d = scene()
    ev = d["objectives"][0]
    s = d["situation"]
    selector = MetricSelector(VersionRef("audio.sample_peak_dbfs", "1"), ds.SCOPE)
    peak = AbsoluteGuard(ConditionId("mix-peak"), selector, ComparisonOperator.LE, MeasuredScalar(-1.0, "dBFS"))
    delta = DeltaGuard(
        ConditionId("delta"), s.criteria.targets[0].selector, BaselineReference.ATTEMPT, MeasuredScalar(0.5, "dBFS")
    )
    source = s.state.audio.artifact_for(ds.ArtifactId("mix"))
    definition = MeasurementDefinition(
        selector,
        "dBFS",
        VersionRef("spec-x", "1"),
        VersionRef("analyzer", "0.1"),
        ALIGN,
        (
            SourceRequirement(
                source.kind,
                source.source_track_ids,
                source.render_spec,
                source.sample_rate_hz,
                source.channel_count,
                source.timeline_start_seconds,
                source.frame_count,
            ),
        ),
    )
    s = replace(s, criteria=replace(s.criteria, guards=(*s.criteria.guards, peak, delta)))
    a = replace(
        ev.assessment,
        criteria=s.criteria,
        measurements=(
            *ev.assessment.measurements,
            ConditionMeasurement(peak.condition_id, definition),
            ConditionMeasurement(delta.condition_id, ev.assessment.measurements[0].definition),
        ),
    )
    d = reseal(d, situation=s, assessment=a)
    p = calculate_objective_gain(**d).projection
    assert conditions(p)[peak.condition_id].status is conditions(p)[delta.condition_id].status is PS.NOT_PROJECTED
    assert conditions(p)[peak.condition_id].predicted is None


@pytest.mark.parametrize("change", ["observations", "criteria", "state"])
def test_stale_bound_records_raise_value_error(change):
    d = scene()
    s = d["situation"]
    if change == "observations":
        s = replace(s, observations=(replace(s.observations[0], result=MeasuredScalar(-19.0, "dBFS")),))
    elif change == "criteria":
        s = replace(s, criteria=replace(s.criteria, version="2"))
    else:
        s = replace(
            s, state=replace(s.state, snapshot=replace(s.state.snapshot, captured_at=ds.UTC + ds.timedelta(seconds=1)))
        )
    with pytest.raises(ValueError):
        calculate_objective_gain(**{**d, "situation": s})


def test_forged_met_result_is_recomputed_not_trusted():
    d = scene()
    ev = d["objectives"][0]
    checks = tuple(replace(c, status=CheckStatus.PASS) if c.condition_id == TARGET else c for c in ev.result.checks)
    result = replace(ev.result, checks=checks, target_status=TargetStatus.SATISFIED, verdict=Verdict.REJECTED)
    forged = replace(ev, result=result)
    with pytest.raises(ValueError, match="does not reproduce"):
        calculate_objective_gain(**{**d, "objectives": (forged,)})


def test_reordering_identical_observations_is_not_staleness():
    d = scene()
    s = replace(d["situation"], observations=(*d["situation"].observations, ds.O1))
    d = reseal(d, situation=s)
    s = replace(s, observations=tuple(reversed(s.observations)))
    assert calculate_objective_gain(**{**d, "situation": s}).status is S.COMPUTED


@pytest.mark.parametrize(
    "variant,reason",
    [
        ("missing", R.MEASUREMENT_MISSING),
        ("duplicate", R.MEASUREMENT_AMBIGUOUS),
        ("unavailable", R.RESULT_UNAVAILABLE),
        ("unit", R.UNIT_MISMATCH),
        ("settings", R.SETTINGS_MISMATCH),
        ("source", R.SUBJECT_MISMATCH),
    ],
)
def test_existing_matcher_failures_remain_unavailable(variant, reason):
    d = scene()
    s = d["situation"]
    o = s.observations[0]
    obs = (o,)
    if variant == "missing":
        obs = ()
    elif variant == "duplicate":
        obs = (o, replace(o, observation_id=ObservationId("duplicate")))
    elif variant == "unavailable":
        obs = (replace(o, result=Unavailable("labelled unavailable")),)
    elif variant == "unit":
        obs = (replace(o, result=MeasuredScalar(-20.0, "other")),)
    elif variant == "settings":
        obs = (replace(o, analyzer=VersionRef("different", "1")),)
    elif variant == "source":
        obs = (replace(o, artifact_ids=(ds.ArtifactId("mix"),)),)
    d = reseal(d, situation=replace(s, observations=obs))
    r = calculate_objective_gain(**d)
    assert r.status is S.UNAVAILABLE and r.reason is reason and r.offered_gain_db is None


def test_unassessed_evidence_is_unavailable_not_met():
    d = scene()
    ev = d["objectives"][0]
    r = calculate_objective_gain(**{**d, "objectives": (replace(ev, assessment=None, result=None),)})
    assert r.status is S.UNAVAILABLE and r.reason is R.UNASSESSED


@pytest.mark.parametrize("count", [0, 2])
def test_no_or_multiple_objectives_are_unsupported(count):
    d = scene()
    r = calculate_objective_gain(**{**d, "objectives": d["objectives"] * count})
    assert r.status is S.UNSUPPORTED and r.reason is R.OBJECTIVE_COUNT


@pytest.mark.parametrize(
    "kwargs",
    [
        {"operator": ComparisonOperator.LT},
        {"metric": VersionRef("unknown", "1")},
        {"unit": "unit-a"},
        {"scope": AnalysisScope((ds.T2,), TimeRange(1.0, 60.0))},
    ],
)
def test_unsupported_objective_metric_operator_or_window(kwargs):
    assert calculate_objective_gain(**scene(**kwargs)).status is S.UNSUPPORTED


def test_eq_processing_is_unsupported():
    d = scene()
    d["processing_spec"] = replace(
        d["processing_spec"], eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN
    )
    assert calculate_objective_gain(**d).reason is R.UNSUPPORTED_EQ


def test_native_state_is_unsupported_without_transport():
    from autonomous_mixing.core.records.daw_binding import DawFaderReading, DawTrackBinding
    from autonomous_mixing.core.records.project import DawParameterState, DawTrackParameter

    d = scene()
    s = d["situation"]
    reading = DawFaderReading(0.7, 0.0)
    binding = DawTrackBinding(
        VersionRef("synthetic-native", "1"), s.state.project_id, ds.T2, "synthetic", 2, "track", 0.0, reading
    )
    st = replace(
        s.state,
        processing=replace(
            s.state.processing, track_gains=tuple(g for g in s.state.processing.track_gains if g.track_id != ds.T2)
        ),
        daw=DawParameterState(s.state.project_id, s.state.revision, (DawTrackParameter(binding, 0.0, reading),)),
    )
    assert calculate_objective_gain(**{**d, "situation": replace(s, state=st)}).reason is R.UNSUPPORTED_NATIVE


def test_capability_values_are_checked_not_only_references():
    d = scene()
    policy = replace(d["policy"], gain_permissions=(TrackGainPermission(ds.T2, -5.0, 5.0),))
    with pytest.raises(ValueError):
        calculate_objective_gain(**{**d, "policy": policy})


def test_protection_removes_offer_even_if_policy_has_permission():
    d = scene()
    s = d["situation"]
    s = replace(s, context=replace(s.context, protected_track_ids=s.context.protected_track_ids | {ds.T2}))
    d = recap(d, situation=s)
    d = reseal(d)
    r = calculate_objective_gain(**d)
    assert r.status is S.UNAVAILABLE and r.reason is R.GAIN_CONTROL_MISSING


def test_absent_current_gain_is_unavailable():
    d = scene()
    s = d["situation"]
    st = replace(
        s.state,
        processing=replace(
            s.state.processing, track_gains=tuple(g for g in s.state.processing.track_gains if g.track_id != ds.T2)
        ),
    )
    d = reseal(d, situation=replace(s, state=st))
    d = recap(d)
    assert calculate_objective_gain(**d).reason is R.CURRENT_GAIN_MISSING


def test_old_production_members_are_not_rejected_as_stale():
    d = scene()
    assert d["situation"].state.audio.artifacts[0].revision != d["situation"].state.revision
    assert calculate_objective_gain(**d).status is S.COMPUTED


@pytest.mark.parametrize("value", [True, None, "-0.75", float("nan"), float("inf"), 10**400])
def test_invalid_candidate_values_raise_clear_value_error(value):
    with pytest.raises(ValueError):
        project_objective_gain(**scene(), candidate_absolute_gain_db=value)


def test_finite_arithmetic_overflow_is_unavailable_not_a_magic_gain():
    d = scene(level=-1e308, target=1e308, operator=ComparisonOperator.GE, low=-1e308, high=1e308)
    r = calculate_objective_gain(**d)
    assert r.status is S.UNAVAILABLE and r.reason is R.UNREPRESENTABLE and r.offered_gain_db is None


def test_projection_overflow_is_unavailable():
    d = scene(level=1e308, target=-20.0, current=-1e308, low=-1e308, high=1e308)
    p = project_objective_gain(**d, candidate_absolute_gain_db=1e308)
    assert p.status is S.UNAVAILABLE and p.predicted_rms_dbfs is None


def test_records_are_immutable_and_round_trip_without_new_old_field_defaults():
    r = calculate_objective_gain(**scene())
    assert decode(loads(dumps(encode(r)))) == r
    with pytest.raises(FrozenInstanceError):
        r.offered_gain_db = 1.5
    assert (
        isinstance(r, ObjectiveGainCalculation)
        and isinstance(r.inputs, ObjectiveGainInputs)
        and isinstance(r.projection, ObjectiveGainProjection)
    )
    assert all(isinstance(c, ProjectedObjectiveCondition) for c in r.projection.conditions)
    assert not hasattr(r, "action") and not hasattr(r, "verdict")


@pytest.mark.parametrize(
    "changes", [{"offered_gain_db": None}, {"reason": R.OUTSIDE_BOUNDS}, {"algorithm": VersionRef("wrong", "1")}]
)
def test_record_status_invariants(changes):
    with pytest.raises(ValueError):
        replace(calculate_objective_gain(**scene()), **changes)


def test_unavailable_never_offers_a_candidate_and_not_projected_is_not_zero():
    r = calculate_objective_gain(**scene(low=-0.5, high=0.0))
    with pytest.raises(ValueError):
        replace(r, offered_gain_db=0.0)
    c = ProjectedObjectiveCondition(ConditionId("pending"), PS.NOT_PROJECTED, None, None, "Unprojected mix guard")
    with pytest.raises(ValueError):
        replace(c, predicted=MeasuredScalar(0.0, "dBFS"))


def test_invalid_source_membership_is_refused_by_situation_constructor():
    d = scene()
    s = d["situation"]
    bad = replace(s.observations[0], artifact_ids=(ds.ArtifactId("not-present"),))
    with pytest.raises(ValueError, match="missing source"):
        replace(s, observations=(bad,))


@pytest.mark.parametrize("field,value", [("predicted_rms_dbfs", -99.0), ("within_gain_bounds", False)])
def test_computed_projection_rechecks_its_numeric_relations(field, value):
    p = project_objective_gain(**scene(), candidate_absolute_gain_db=-0.75)
    with pytest.raises(ValueError):
        replace(p, **{field: value})


def test_calculated_offer_cannot_be_relabelled_interior_candidate():
    d = scene()
    r = calculate_objective_gain(**d)
    p = project_objective_gain(**d, candidate_absolute_gain_db=-0.78)
    with pytest.raises(ValueError):
        replace(r, offered_gain_db=-0.78, projection=p)


def test_source_metadata_mismatch_uses_existing_matcher_reason():
    d = scene()
    ev = d["objectives"][0]
    definition = ev.assessment.measurements[0].definition
    definition = replace(definition, sources=(replace(definition.sources[0], sample_rate_hz=48001),))
    a = replace(
        ev.assessment, measurements=tuple(replace(m, definition=definition) for m in ev.assessment.measurements)
    )
    r = calculate_objective_gain(**reseal(d, assessment=a))
    assert r.status is S.UNAVAILABLE and r.reason is R.SOURCE_METADATA_MISMATCH


def test_valid_mix_source_is_unsupported_rather_than_assumed_single_stem():
    d = scene()
    s = d["situation"]
    ev = d["objectives"][0]
    mix = s.state.audio.artifact_for(ds.ArtifactId("mix"))
    o = replace(s.observations[0], artifact_ids=(mix.artifact_id,))
    s = replace(s, observations=(o,))
    definition = replace(
        ev.assessment.measurements[0].definition,
        sources=(
            SourceRequirement(
                mix.kind,
                mix.source_track_ids,
                mix.render_spec,
                mix.sample_rate_hz,
                mix.channel_count,
                mix.timeline_start_seconds,
                mix.frame_count,
            ),
        ),
    )
    a = replace(
        ev.assessment,
        assessed=replace(ev.assessment.assessed, observations=(o,)),
        measurements=tuple(replace(m, definition=definition) for m in ev.assessment.measurements),
    )
    r = calculate_objective_gain(**reseal(d, situation=s, assessment=a))
    assert r.status is S.UNSUPPORTED and r.reason is R.UNSUPPORTED_SOURCE


@pytest.mark.parametrize("met", [False, True])
def test_no_renderer_gain_control_does_not_invent_permission(met):
    d = scene(target=-20.0 if met else -20.75)
    d = recap(d, renderer=replace(d["renderer"], gain_bounds=None))
    r = calculate_objective_gain(**d)
    assert r.status is (S.TARGET_MET if met else S.UNAVAILABLE) and r.offered_gain_db is None
    if not met:
        assert r.reason is R.GAIN_CONTROL_MISSING


@pytest.mark.parametrize("name", ["situation", "objectives", "policy", "renderer", "processing_spec"])
def test_malformed_top_level_inputs_are_value_errors(name):
    d = scene()
    d[name] = None
    with pytest.raises(ValueError):
        calculate_objective_gain(**d)


def test_unrepresentable_current_gain_step_does_not_get_rounded_into_a_proposal():
    d = scene(current=1e308, low=-1e308, high=1e308)
    r = calculate_objective_gain(**d)
    assert r.status is S.UNAVAILABLE and r.reason is R.CENTRAL_BOUNDARY_MISS and r.offered_gain_db is None


@pytest.mark.parametrize("kwargs", [{"target": -20.0}, {"low": -0.5, "high": 0.0}, {"operator": ComparisonOperator.LT}])
def test_noncomputed_calculation_records_round_trip(kwargs):
    r = calculate_objective_gain(**scene(**kwargs))
    assert decode(loads(dumps(encode(r)))) == r


def test_unsupported_projector_is_an_explicit_report():
    p = project_objective_gain(**scene(operator=ComparisonOperator.LT), candidate_absolute_gain_db=-1.0)
    assert p.status is S.UNSUPPORTED and p.predicted_rms_dbfs is None and not p.conditions


def test_missing_current_control_does_not_prevent_hypothetical_projection():
    d = recap(scene(), renderer=replace(scene()["renderer"], gain_bounds=None))
    p = project_objective_gain(**d, candidate_absolute_gain_db=-0.75)
    assert p.status is S.COMPUTED and not p.within_gain_bounds


def test_forged_recorded_check_explanation_requires_exact_recomputation():
    d = scene()
    ev = d["objectives"][0]
    checks = tuple(
        replace(c, explanation="A different recorded explanation") if c.condition_id == GUARD else c
        for c in ev.result.checks
    )
    forged = replace(ev, result=replace(ev.result, checks=checks))
    with pytest.raises(ValueError, match="does not reproduce"):
        calculate_objective_gain(**{**d, "objectives": (forged,)})
