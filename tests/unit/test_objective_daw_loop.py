"""Objective-driven proposals through the real DAW loop, Increment 1 (ADR-046, Proposed).

Real adapters over tiny synthetic WAVs (unit-test data only) and a fake FL host; labelled doubles for decisions and
diagnosis. The diagnosis double supplies no problem candidate, so any action here rests on a producer-approved
measured objective only. Outcomes are objective-driven engineering outcomes: they say whether the declared measured
objective was met within the declared criteria, not that masking was corrected or that the mix improved musically.
"""

import dataclasses

import pytest
from daw_continuation_support import (
    ACCEPT,
    ALIGNMENT,
    FL_EXPORT,
    FRAMES,
    NO_IMPROVEMENT,
    RATE,
    SPEC,
    UTC,
    Continuation,
    limits,
)
from restart_support import close, durable, reopen
from test_coordinator import P1, T1, no_change

from autonomous_mixing.adapters.dsp_analysis.file_analyzer import ANALYZER, SAMPLE_RMS_DBFS
from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.artifacts import ArtifactKind
from autonomous_mixing.core.records.context import AssertionSource
from autonomous_mixing.core.records.decision import (
    ActionJustification,
    Decision,
    DecisionResponse,
    ProposeObjectiveAction,
)
from autonomous_mixing.core.records.decision_gate import (
    InvalidResponse,
    ObjectiveGateCode,
    ObjectiveNotEstablished,
    ReadyForAdmission,
)
from autonomous_mixing.core.records.diagnosis import (
    DiagnosisCoverage,
    DiagnosisCoverageStatus,
    DiagnosisReport,
    ProblemFamily,
)
from autonomous_mixing.core.records.identifiers import (
    ActionId,
    ConditionId,
    CriteriaId,
    DecisionId,
    DiagnosisCoverageId,
    VerificationResultId,
    VersionRef,
)
from autonomous_mixing.core.records.objectives import ApprovedObjective, ObjectiveApprovalSet, ObjectiveDirection
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar, TimeRange
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.run_report import RunReport, RunSuspended
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.core.records.verification import (
    AcceptanceCriteria,
    ComparisonOperator,
    ImprovementCondition,
    ImprovementDirection,
    MetricSelector,
    TargetCondition,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition, SourceRequirement

# The controlled track t1's stem: baseline amplitude 0.3 (about -10.46 dBFS). The approved engineering target is
# <= -12 dBFS, so it is unmet initially; an exported stem at 0.2 (about -13.98 dBFS) meets it. Thresholds are
# structural fixture values, not calibrated or musical thresholds.
STEM_SCOPE = AnalysisScope((T1,), TimeRange(0.0, 1.0))
STEM_SELECTOR = MetricSelector(SAMPLE_RMS_DBFS, STEM_SCOPE)
STEM_DEFINITION = MeasurementDefinition(STEM_SELECTOR, "dBFS", SPEC, ANALYZER, ALIGNMENT,
                                        (SourceRequirement(ArtifactKind.STEM, (T1,), FL_EXPORT, RATE, 2, 0.0,
                                                           FRAMES),))  # fmt: skip


def criteria(operator=ComparisonOperator.LE, threshold=-12.0, direction=ImprovementDirection.LOWER):
    return AcceptanceCriteria(
        CriteriaId("objective-criteria"), "1",
        (TargetCondition(ConditionId("stem-target"), STEM_SELECTOR, operator, MeasuredScalar(threshold, "dBFS")),),
        (ImprovementCondition(ConditionId("stem-improve"), STEM_SELECTOR, direction, MeasuredScalar(1.0, "dBFS")),),
        (),
    )  # fmt: skip


MEASUREMENTS = (ConditionMeasurement(ConditionId("stem-target"), STEM_DEFINITION),
                ConditionMeasurement(ConditionId("stem-improve"), STEM_DEFINITION))  # fmt: skip


def approval(operator=ComparisonOperator.LE, threshold=-12.0, direction=ObjectiveDirection.LOWER):
    return ApprovedObjective(ConditionId("stem-target"), T1, direction, SAMPLE_RMS_DBFS, STEM_SCOPE, operator,
                             MeasuredScalar(threshold, "dBFS"), "Approved engineering level objective for t1.",
                             AssertionSource("producer", UTC))  # a recorded declaration  # fmt: skip


class NoCandidates:
    """Labelled diagnosis double: masking is assessed and supplies no problem candidate."""

    def __init__(self):
        self.requests = []

    def diagnose(self, request):
        self.requests.append(request)
        state = request.state
        coverage = DiagnosisCoverage(DiagnosisCoverageId("cov-1"), ProblemFamily.MASKING, request.scope,
                                     DiagnosisCoverageStatus.ASSESSED, VersionRef("labelled-method", "0"),
                                     "labelled coverage without candidates")  # fmt: skip
        return Success(DiagnosisReport(state.project_id, state.revision, (coverage,), ()))


def objective(gain_db, *, objective_id="stem-target"):
    """Labelled decision double: one objective-driven proposal citing the stem's current level observation."""

    def respond(situation, number):
        stem = [o.observation_id for o in situation.observations
                if o.scope.track_ids == (T1,) and o.metric == SAMPLE_RMS_DBFS]  # fmt: skip
        action = Action(ActionId(f"action-{number}"), P1, situation.state.revision, SetTrackGain(T1, gain_db))
        outcome = ProposeObjectiveAction(action, "lower t1's exported stem level toward the approved objective",
                                         ConditionId(objective_id),
                                         ActionJustification("labelled", "labelled", (), ()))  # fmt: skip
        decision = Decision(DecisionId(f"decision-{number}"), P1, situation.state.revision,
                            situation.context.context_id, situation.context.version, tuple(stem),
                            "labelled objective-driven engineering action", situation.controller, outcome)  # fmt: skip
        return Success(DecisionResponse(decision))

    return respond


@pytest.fixture
def harness(tmp_path):
    made = []

    def make(*, decisions, objectives=(approval(),), crit=None, **kwargs):
        made.append(Continuation(tmp_path, decisions=decisions, criteria=crit or criteria(),
                                 measurements=MEASUREMENTS, definitions=(STEM_DEFINITION,), objectives=objectives,
                                 diagnosis=NoCandidates(), **kwargs))  # fmt: skip
        return made[-1]

    yield make
    for item in made:
        item.close()


def payloads(events, kind):
    return [e.payload for e in events if isinstance(e.payload, kind)]


def writes(h):
    return h.sent("set_gain_db")


def test_an_unmet_approved_objective_is_written_exported_verified_and_accepted(harness):
    h = harness(decisions=(objective(0.0),))  # t1's application gain is 2.0 dB: 0.0 dB lowers it
    suspended = h.start()
    assert isinstance(suspended, RunSuspended), suspended
    events = suspended.trace.events
    (recorded,) = payloads(events, ObjectiveApprovalSet)
    assert recorded.approvals == (approval(),) and recorded.run_id == h.request.run_id
    (route,) = payloads(events, ReadyForAdmission)
    assert isinstance(route.decision.outcome, ProposeObjectiveAction)
    assert h.decider.situations[0].diagnosis.candidates == ()  # no diagnosis was invented from the target
    assert len(writes(h)) == 1
    report = h.resume(suspended, h.operator_export(suspended, ACCEPT, stem=0.2))  # approvals reload from the trace
    assert isinstance(report, RunReport), report
    run = report.final_run
    assert (run.termination_reason, run.final_project_state) == (R.CANDIDATE_CRITERIA_MET,
                                                                 FinalProjectState.ACCEPTED_EDITS_RETAINED)  # fmt: skip


def test_an_export_that_does_not_meet_the_objective_is_rejected_and_restored(harness):
    h = harness(decisions=(objective(0.0), no_change))  # after the restore the loop asks again; keep the state
    suspended = h.start()
    report = h.resume(suspended, h.operator_export(suspended, NO_IMPROVEMENT, stem=0.3))  # the stem did not change
    assert isinstance(report, RunReport), report
    assert report.final_run.final_project_state is not FinalProjectState.ACCEPTED_EDITS_RETAINED
    assert len(h.sent("restore_gain")) == 1  # the existing exact-target recovery restored the fader


def test_a_wrong_direction_proposal_is_blocked_before_any_write(harness):
    # A HIGHER objective (>= -8 dBFS, unmet at -10.46) with a proposal that lowers the gain
    crit = criteria(ComparisonOperator.GE, -8.0, ImprovementDirection.HIGHER)
    h = harness(decisions=(objective(0.0),), crit=crit,
                objectives=(approval(ComparisonOperator.GE, -8.0, ObjectiveDirection.HIGHER),))  # fmt: skip
    report = h.start()
    assert isinstance(report, RunReport), report
    (route,) = payloads(report.trace.events, ObjectiveNotEstablished)
    assert route.code is ObjectiveGateCode.DIRECTION_MISMATCH
    assert report.final_run.termination_reason is R.INSUFFICIENT_EVIDENCE and writes(h) == []


def test_without_an_approval_an_objective_proposal_is_an_invalid_response(harness):
    h = harness(decisions=(objective(0.0),), objectives=())
    report = h.start()
    assert isinstance(report, RunReport)
    assert payloads(report.trace.events, InvalidResponse) and writes(h) == []
    assert payloads(report.trace.events, ObjectiveApprovalSet) == []  # nothing recorded without approvals
    assert report.final_run.termination_reason is R.INVALID_DECISION_RESPONSE


def test_a_zero_write_budget_refuses_before_any_write(harness):
    h = harness(decisions=(objective(0.0),), budget=limits(max_daw_writes=0))
    report = h.start()
    assert isinstance(report, RunReport) and writes(h) == []
    assert report.final_run.usage.daw_writes == 0


def test_approvals_that_differ_from_the_run_criteria_are_refused_at_the_start(harness):
    h = harness(decisions=(objective(0.0),), objectives=(approval(threshold=-11.0),))
    with pytest.raises(ValueError, match="target"):
        h.start()
    assert writes(h) == []


def test_a_restarted_run_reloads_the_recorded_approvals_without_repeating_its_write(tmp_path):
    options = dict(criteria=criteria(), measurements=MEASUREMENTS, definitions=(STEM_DEFINITION,),
                   diagnosis=NoCandidates())  # fmt: skip
    first = durable(tmp_path, decisions=(objective(0.0),), fresh=True, objectives=(approval(),), **options)
    try:
        suspended = first.start()
        assert isinstance(suspended, RunSuspended), suspended
    finally:
        close(first)
    second = durable(tmp_path, decisions=(objective(0.0),), fresh=False, identity_start=1000, **options)  # no approvals
    try:
        reloaded = reopen(second)
        assert isinstance(reloaded, RunSuspended)
        assert payloads(reloaded.trace.events, ObjectiveApprovalSet)[0].approvals == (approval(),)
        report = second.resume(reloaded, second.operator_export(reloaded, ACCEPT, stem=0.2))
        assert isinstance(report, RunReport), report
        assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET
        assert len(second.world.host.volumes.writes) == 1  # one write across both processes
    finally:
        close(second)


def test_after_an_accepted_intermediate_export_the_next_round_uses_the_accepted_states_assessment(harness):
    # The first export lowers t1's stem to about -11.70 dBFS: improvement >= 1 dB passes, the target (<= -12) is still
    # unmet, so the candidate is accepted and the loop asks again. The second objective proposal must be established
    # from the recorded ATTEMPT assessment of the now-accepted state, not the stale INITIAL one.
    h = harness(decisions=(objective(0.0), objective(-0.5)))
    first = h.start()
    assert isinstance(first, RunSuspended), first
    second = h.resume(first, h.operator_export(first, ACCEPT, stem=0.26))
    assert isinstance(second, RunSuspended), second  # a second write and export are pending
    routes = payloads(second.trace.events, ReadyForAdmission)
    assert [type(r.decision.outcome) for r in routes] == [ProposeObjectiveAction, ProposeObjectiveAction]
    assert payloads(second.trace.events, ObjectiveNotEstablished) == []
    assert len(writes(h)) == 2


def test_a_contradictory_recorded_assessment_stops_the_run_before_any_decision_call(harness, monkeypatch):
    # The recorded INITIAL result no longer reproduces from its recorded assessment (a mismatched pair). The run must
    # stop as an integrity failure before the decision maker is called, and nothing is written.
    import autonomous_mixing.core.loop.objectives as objectives_module

    real = objectives_module.assess_verification

    def different(assessment):
        result = real(assessment)
        return dataclasses.replace(result, validation_result_id=VerificationResultId("not-the-recorded-one"))

    monkeypatch.setattr(objectives_module, "assess_verification", different)
    h = harness(decisions=(objective(0.0),))
    report = h.start()
    assert isinstance(report, RunReport), report
    assert report.final_run.termination_reason is R.RUNTIME_CONTRACT_FAILED
    assert "objective evidence" in report.final_run.termination_explanation
    assert h.decider.situations == [] and writes(h) == []  # no decision call, no write
