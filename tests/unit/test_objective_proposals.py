"""Objective-driven proposals, Increment 1 core (ADR-046, Proposed): records, structural validation and the gate.

Labelled contract fixtures (``decision_support``); synthetic numbers, never evaluation data. An objective-driven
proposal is an engineering action toward a producer-approved measured objective: it is not a diagnosed problem, a
masking correction or evidence of perceptual improvement. The approval's identity and time are recorded declarations,
not authenticated proof. Nothing here calls a provider or a DAW.
"""

import dataclasses

import pytest
from decision_support import (
    CONTROLLER,
    METRIC,
    O1,
    O2,
    O3,
    T1,
    T2,
    T3,
    UTC,
    observation,
    situation,
    state,
)

from autonomous_mixing.adapters.journal import record_codec
from autonomous_mixing.core.admission.decision_gate import assess_decision
from autonomous_mixing.core.ports.decision import validate_decision_response, validate_gated_decision_response
from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.artifacts import ArtifactKind
from autonomous_mixing.core.records.context import AssertionSource
from autonomous_mixing.core.records.decision import (
    ActionJustification,
    Decision,
    DecisionResponse,
    ProposeAction,
    ProposeObjectiveAction,
)
from autonomous_mixing.core.records.decision_gate import (
    InvalidResponse,
    ObjectiveGateCode,
    ObjectiveNotEstablished,
    ReadyForAdmission,
)
from autonomous_mixing.core.records.identifiers import (
    ActionId,
    ConditionId,
    CriteriaId,
    DecisionId,
    ObservationId,
    ProblemCandidateId,
    VerificationResultId,
    VersionRef,
)
from autonomous_mixing.core.records.objectives import (
    ApprovedObjective,
    ObjectiveDirection,
    ObjectiveEvidence,
    validate_objective_approvals,
)
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar, TimeRange
from autonomous_mixing.core.records.verification import (
    AcceptanceCriteria,
    AssessmentMode,
    CheckStatus,
    ComparisonOperator,
    ImprovementCondition,
    ImprovementDirection,
    MetricSelector,
    TargetCondition,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement, VerificationAssessment
from autonomous_mixing.core.records.verification_evidence import (
    MeasurementDefinition,
    SourceRequirement,
    StateEvidence,
)
from autonomous_mixing.core.verification.assessment import assess_verification

BASS = AnalysisScope((T2,), TimeRange(0.0, 60.0))
SELECTOR = MetricSelector(METRIC, BASS)
TARGET = TargetCondition(ConditionId("bass-target"), SELECTOR, ComparisonOperator.LE, MeasuredScalar(-22.0, "unit-a"))
IMPROVE = ImprovementCondition(ConditionId("bass-improve"), SELECTOR, ImprovementDirection.LOWER,
                               MeasuredScalar(0.5, "unit-a"))  # fmt: skip
CRITERIA = AcceptanceCriteria(CriteriaId("objective-criteria"), "1", (TARGET,), (IMPROVE,), ())
ALIGN = VersionRef("align", "1")
DEFINITION = MeasurementDefinition(SELECTOR, "unit-a", VersionRef("spec-x", "1"), VersionRef("analyzer", "0.1"), ALIGN,
                                   (SourceRequirement(ArtifactKind.STEM, (T2,), VersionRef("render", "1"), 48000, 2,
                                                      0.0, 48000 * 60),))  # fmt: skip
MEASUREMENTS = (ConditionMeasurement(TARGET.condition_id, DEFINITION),
                ConditionMeasurement(IMPROVE.condition_id, DEFINITION))  # fmt: skip
BASS_LEVEL = observation("o-bass", ("in-t2",), tracks=(T2,), value=-20.0)  # above -22: the target is unmet
OBSERVATIONS = (O1, O2, BASS_LEVEL)
DECLARED = AssertionSource("producer", UTC)  # a recorded declaration, not authenticated proof


def approval(**overrides) -> ApprovedObjective:
    fields = dict(condition_id=TARGET.condition_id, track_id=T2, direction=ObjectiveDirection.LOWER, metric=METRIC,
                  scope=BASS, operator=ComparisonOperator.LE, threshold=MeasuredScalar(-22.0, "unit-a"),
                  statement="Lower the bass level to the approved engineering target.", declared_by=DECLARED)  # fmt: skip
    fields.update(overrides)
    return ApprovedObjective(**fields)


def objective_situation(observations=OBSERVATIONS, **overrides):
    return situation(criteria=CRITERIA, observations=observations, **overrides)


def assessment_of(s, *, observations=None, criteria=CRITERIA, result_id="v-initial") -> VerificationAssessment:
    evidence = StateEvidence(s.state, s.observations if observations is None else observations, ALIGN)
    return VerificationAssessment(VerificationResultId(result_id), AssessmentMode.INITIAL, criteria, MEASUREMENTS,
                                  evidence, None, None)  # fmt: skip


def evidence_for(s, **kwargs) -> ObjectiveEvidence:
    assessment = assessment_of(s, **kwargs)
    return ObjectiveEvidence(approval(), assessment, assess_verification(assessment))


def objective_decision(s, *, gain_db=-4.0, track=T2, evidence=("o-bass",), objective=TARGET.condition_id):
    action = Action(ActionId("action-1"), s.state.project_id, s.state.revision, SetTrackGain(track, gain_db))
    outcome = ProposeObjectiveAction(action, "lower the bass stem level toward the approved target", objective,
                                     ActionJustification("the approved target is unmet", "uncalibrated", (), ()))  # fmt: skip
    return DecisionResponse(Decision(DecisionId("decision-1"), s.state.project_id, s.state.revision,
                                     s.context.context_id, s.context.version,
                                     tuple(ObservationId(o) for o in evidence), "objective-driven engineering action",
                                     CONTROLLER, outcome))  # fmt: skip


# --- approval records -----------------------------------------------------------------------------------------------


def test_an_approval_is_exact_single_track_and_direction_consistent():
    record = approval()
    assert record.direction is ObjectiveDirection.LOWER and record.scope.track_ids == (T2,)
    with pytest.raises(ValueError, match="direction"):
        approval(direction=ObjectiveDirection.HIGHER)  # le means lower
    with pytest.raises(ValueError, match="direction"):
        approval(operator=ComparisonOperator.GE)  # ge means higher
    with pytest.raises(ValueError, match="one track"):
        approval(scope=AnalysisScope((T1, T2), TimeRange(0.0, 60.0)))
    with pytest.raises(ValueError, match="track"):
        approval(track_id=T1)  # the scope names another track
    with pytest.raises(ValueError):
        approval(statement=" ")
    higher = approval(operator=ComparisonOperator.GT, direction=ObjectiveDirection.HIGHER)
    assert higher.direction is ObjectiveDirection.HIGHER


def test_approvals_must_equal_a_target_of_the_run_criteria_exactly():
    snapshot = state().snapshot
    validate_objective_approvals((approval(),), CRITERIA, snapshot)
    for changed in (dict(threshold=MeasuredScalar(-21.0, "unit-a")), dict(threshold=MeasuredScalar(-22.0, "dB")),
                    dict(operator=ComparisonOperator.LT), dict(metric=VersionRef("metric-a", "2")),
                    dict(scope=AnalysisScope((T2,), TimeRange(0.0, 30.0)))):  # fmt: skip
        with pytest.raises(ValueError, match="target"):
            validate_objective_approvals((approval(**changed),), CRITERIA, snapshot)
    with pytest.raises(ValueError, match="target"):  # improvements and guards are never approvable objectives
        validate_objective_approvals((approval(condition_id=IMPROVE.condition_id),), CRITERIA, snapshot)
    with pytest.raises(ValueError, match="duplicate"):
        validate_objective_approvals((approval(), approval()), CRITERIA, snapshot)


def test_objective_evidence_binds_one_assessment_to_its_own_result_and_approved_target():
    s = objective_situation()
    record = evidence_for(s)
    assert record.check.condition_id == TARGET.condition_id and record.check.status is CheckStatus.FAIL
    other = assess_verification(assessment_of(s, result_id="v-other"))
    with pytest.raises(ValueError, match="result"):
        ObjectiveEvidence(approval(), assessment_of(s), other)  # a result of another assessment
    with pytest.raises(ValueError, match="both"):
        ObjectiveEvidence(approval(), assessment_of(s), None)
    assert ObjectiveEvidence(approval(), None, None).check is None  # an unassessed objective is representable


# --- structural validation ------------------------------------------------------------------------------------------


def test_an_objective_proposal_needs_an_approval_of_this_situation():
    s = objective_situation()
    response = objective_decision(s)
    validate_decision_response(s, response, approvals=(approval(),))
    with pytest.raises(ValueError, match="approved objective"):
        validate_decision_response(s, response, approvals=())  # nothing approved: never valid
    with pytest.raises(ValueError, match="approved objective"):
        validate_decision_response(s, response)  # the default approves nothing: strict for every existing caller
    validate_gated_decision_response(s, response)  # named post-gate re-check: references, controller and track only
    unknown = objective_decision(s, objective=ConditionId("unknown-target"))
    with pytest.raises(ValueError, match="approved objective"):
        validate_decision_response(s, unknown, approvals=(approval(),))
    with pytest.raises(ValueError, match="observation"):
        objective_decision(s, evidence=())  # a proposal of either kind cites evidence
    gate = assess_decision(s, response)
    assert isinstance(gate, InvalidResponse)


def test_the_diagnosis_path_is_unchanged():
    s = situation()
    candidates = (ProblemCandidateId("cand-1"),)
    action = Action(ActionId("a"), s.state.project_id, s.state.revision, SetTrackGain(T1, -1.0))
    outcome = ProposeAction(action, "effect", candidates, ActionJustification("r", "u", (), ()))
    decision = Decision(DecisionId("d"), s.state.project_id, s.state.revision, s.context.context_id, s.context.version,
                        (ObservationId("o-1"), ObservationId("o-2")), "r", CONTROLLER, outcome)  # fmt: skip
    assert isinstance(assess_decision(s, DecisionResponse(decision)), ReadyForAdmission)


# --- the gate -------------------------------------------------------------------------------------------------------


def gate(s, response=None, evidence=None):
    return assess_decision(s, response or objective_decision(s),
                           (evidence_for(s) if evidence is None else evidence,))  # fmt: skip


def blocked(result) -> ObjectiveGateCode:
    assert isinstance(result, ObjectiveNotEstablished), result
    assert result.explanation and result.decision.outcome.objective_id == TARGET.condition_id
    return result.code


def test_a_reproducible_unmet_objective_reaches_admission_routing():
    s = objective_situation()
    result = gate(s)
    assert isinstance(result, ReadyForAdmission)  # not permission: admission, budgets and verification still decide


def test_a_satisfied_unassessed_or_ambiguous_objective_blocks():
    met = objective_situation(observations=(O1, O2, observation("o-bass", ("in-t2",), tracks=(T2,), value=-25.0)))
    assert blocked(gate(met)) is ObjectiveGateCode.NOT_UNMET
    ambiguous = objective_situation(observations=(O1, O2, O3, BASS_LEVEL))  # two matching observations
    assert blocked(gate(ambiguous)) is ObjectiveGateCode.UNASSESSED
    s = objective_situation()
    assert blocked(gate(s, evidence=ObjectiveEvidence(approval(), None, None))) is ObjectiveGateCode.UNASSESSED


def test_same_id_substitutions_and_stale_assessments_block():
    s = objective_situation()
    substituted = observation("o-bass", ("in-t2",), tracks=(T2,), value=-30.0)  # same ID, other value
    stale_observations = assessment_of(s, observations=(O1, O2, substituted))
    record = ObjectiveEvidence(approval(), stale_observations, assess_verification(stale_observations))
    assert blocked(gate(s, evidence=record)) is ObjectiveGateCode.STALE_ASSESSMENT
    later = dataclasses.replace(
        s.state, snapshot=dataclasses.replace(s.state.snapshot, captured_at=UTC.replace(hour=10))
    )
    other_state = VerificationAssessment(VerificationResultId("v-x"), AssessmentMode.INITIAL, CRITERIA, MEASUREMENTS,
                                         StateEvidence(later, OBSERVATIONS, ALIGN), None, None)  # fmt: skip
    record = ObjectiveEvidence(approval(), other_state, assess_verification(other_state))
    assert blocked(gate(s, evidence=record)) is ObjectiveGateCode.STALE_ASSESSMENT  # same revision, other content
    stricter = dataclasses.replace(CRITERIA, targets=(dataclasses.replace(TARGET, threshold=MeasuredScalar(-21.0,
                                                                                                       "unit-a")),))  # fmt: skip
    other_criteria = assessment_of(s, criteria=stricter)
    record = ObjectiveEvidence(approval(), other_criteria, assess_verification(other_criteria))
    assert blocked(gate(s, evidence=record)) is ObjectiveGateCode.STALE_ASSESSMENT  # same criteria ID, other content


def test_uncited_check_evidence_wrong_track_and_wrong_direction_block():
    s = objective_situation()
    assert blocked(gate(s, objective_decision(s, evidence=("o-1",)))) is ObjectiveGateCode.EVIDENCE_UNCITED
    assert blocked(gate(s, objective_decision(s, track=T1))) is ObjectiveGateCode.TRACK_MISMATCH
    # t2's current application gain is -2.0 dB; LOWER needs a lower absolute gain
    assert blocked(gate(s, objective_decision(s, gain_db=-1.0))) is ObjectiveGateCode.DIRECTION_MISMATCH
    assert blocked(gate(s, objective_decision(s, gain_db=-2.0))) is ObjectiveGateCode.DIRECTION_MISMATCH
    assert isinstance(gate(s, objective_decision(s, gain_db=-2.5)), ReadyForAdmission)


def test_a_protected_objective_track_still_reaches_admission_which_refuses_it():
    s = objective_situation(context=dataclasses.replace(situation().context, protected_track_ids=frozenset({T2, T3})))
    assert isinstance(gate(s), ReadyForAdmission)  # protection is admission's rule, not the gate's


# --- stored records stay readable -----------------------------------------------------------------------------------


def test_new_records_round_trip_and_existing_record_shapes_are_unchanged():
    s = objective_situation()
    response = objective_decision(s)
    for value in (approval(), evidence_for(s), response, ObjectiveNotEstablished(response.decision,
                  ObjectiveGateCode.NOT_UNMET, "labelled")):  # fmt: skip
        assert record_codec.decode(record_codec.encode(value)) == value
    names = {f.name for f in dataclasses.fields(ProposeAction)}
    assert names == {"action", "expected_effect", "candidate_ids", "justification"}
    from autonomous_mixing.core.records.decision import Situation

    assert [f.name for f in dataclasses.fields(Situation)] == [
        "state", "context", "controller", "observations", "usage", "limits", "run_id", "scope", "criteria",
        "diagnosis", "capabilities", "history"]  # fmt: skip


def test_admission_alone_never_assesses_approval_but_the_strict_validator_does():
    # Admission re-checks after the mandatory gate through the explicitly named helper; nothing else is weakened.
    from autonomous_mixing.core.admission import admission as admission_module

    names = set(vars(admission_module))
    assert "validate_gated_decision_response" in names and "validate_decision_response" not in names


# --- loop evidence: missing versus contradictory recorded evidence -----------------------------------------------------


def _progress(s, *payloads, approvals=(approval(),)):
    """Only the two fields ``objective_evidence`` reads: acknowledged trace payloads and the run's approvals."""
    from types import SimpleNamespace

    return SimpleNamespace(known=tuple(SimpleNamespace(payload=p) for p in payloads), objectives=approvals)


def test_loop_evidence_distinguishes_missing_from_contradictory_records():
    from autonomous_mixing.core.loop.objectives import objective_evidence
    from autonomous_mixing.core.records.objectives import ObjectiveEvidenceContradiction

    s = objective_situation()
    assessment = assessment_of(s)
    result = assess_verification(assessment)
    (found,) = objective_evidence(_progress(s, assessment, result), s.state)
    assert found.check.status is CheckStatus.FAIL
    (missing,) = objective_evidence(_progress(s), s.state)  # no assessment of this state: unassessed, not corrupt
    assert missing.assessment is None
    assert objective_evidence(_progress(s, assessment, result, approvals=()), s.state) == ()
    flipped = dataclasses.replace(
        result,
        checks=tuple(dataclasses.replace(c, status=CheckStatus.PASS) if c.condition_id == TARGET.condition_id
                     else c for c in result.checks),
        verdict=result.verdict,
    )  # fmt: skip
    for payloads in (
        (assessment,),  # an assessment without its recorded result
        (assessment, flipped),  # a recorded result that does not reproduce
        (assessment, result, flipped),  # two different results under one ID
    ):
        with pytest.raises(ObjectiveEvidenceContradiction):
            objective_evidence(_progress(s, *payloads), s.state)
