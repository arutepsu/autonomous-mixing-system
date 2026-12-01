"""E1 (ADR-052): the exploratory proposal, guard-only criteria, their gate, routing and loop behavior (core only).

Labelled controlled collaborators and, for both gain directions, real file rendering and measurement of synthetic WAVs. A
retained candidate passed the declared technical guards; nothing here says that a mix improved. The simulated ranges are
labelled test capabilities, not a DAW profile or a supported live boost.
"""

import hashlib
from dataclasses import replace

import pytest
import test_offline_gain_closed_loop as offline
from test_coordinator import (
    Clock,
    Diagnosis,
    Harness,
    abstain,
    no_change,
    operations,
    outcome,
    payloads,
    request_with,
    usage_counts,
)
from test_coordinator import propose as propose_diagnosed
from test_hypothesis_agent_interface import HypothesisDiagnosis
from test_run_recording_contracts import (
    ANALYSIS_DEFINITIONS,
    CRITERIA,
    P1,
    POLICY,
    SELECTOR,
    T1,
    T2,
    UNIT,
    _measurement,
)

from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.admission.decision_gate import assess_decision
from autonomous_mixing.core.loop.verification_routing import route_verification
from autonomous_mixing.core.ports.decision import validate_decision_response
from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.admission import TrackGainPermission
from autonomous_mixing.core.records.decision import (
    AbstentionReason,
    ActionJustification,
    Decision,
    DecisionResponse,
    ProposeExploratoryAction,
)
from autonomous_mixing.core.records.decision_gate import (
    EvidenceBlocked,
    ExploratoryBlocked,
    InvalidResponse,
    ReadyForAdmission,
)
from autonomous_mixing.core.records.feedback import DecisionFeedback
from autonomous_mixing.core.records.identifiers import (
    ActionId,
    ConditionId,
    CriteriaId,
    DecisionId,
    ObservationId,
    VerificationResultId,
    VersionRef,
)
from autonomous_mixing.core.records.objectives import validate_objective_approvals
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run import FinalProjectState, RunOutcome
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.core.records.verification import (
    AbsoluteGuard,
    AcceptanceCriteria,
    AssessmentMode,
    CheckResult,
    CheckStatus,
    ComparisonOperator,
    ExploratoryCriteria,
    TargetStatus,
    Verdict,
    VerificationResult,
)
from autonomous_mixing.core.records.verification_routing import VerificationRoute
from autonomous_mixing.core.verification.consistency import validate_verification_references

# Labelled fixture guards without musical meaning: metric-a <= 3.0, and within 2.0 of the initial value.
CEILING = AbsoluteGuard(ConditionId("ceiling"), SELECTOR, ComparisonOperator.LE, MeasuredScalar(3.0, UNIT))
DELTA = CRITERIA.guards[0]
EXPLORE = ExploratoryCriteria(CriteriaId("explore"), "1", (), (), (CEILING, DELTA))
BOTH_WAYS = replace(POLICY, gain_permissions=(TrackGainPermission(T1, -6.0, 6.0),))  # labelled simulated range


def exploratory_request(*, guards=(CEILING, DELTA), policy=BOTH_WAYS, protected=frozenset(), **limits):
    base = request_with(**limits)
    criteria = replace(EXPLORE, guards=guards)
    context = replace(base.configuration.context, protected_track_ids=protected)
    return replace(base, configuration=replace(base.configuration, criteria=criteria, context=context), policy=policy,
                   measurements=tuple(_measurement(str(g.condition_id)) for g in guards))  # fmt: skip


def explore(gain_db, track=T1, evidence=None):
    def respond(situation, number=1):
        action = Action(ActionId(f"action-{number}"), P1, situation.state.revision, SetTrackGain(track, gain_db))
        trial = ProposeExploratoryAction(action, "labelled expected effect",
                                         ActionJustification("labelled", "uncertain", ("assumed",), ("limited",)))  # fmt: skip
        cited = tuple(o.observation_id for o in situation.observations) if evidence is None else evidence
        return Success(DecisionResponse(Decision(
            DecisionId(f"decision-{number}"), situation.state.project_id, situation.state.revision,
            situation.context.context_id, situation.context.version, cited, "labelled controlled response",
            situation.controller, trial)))  # fmt: skip

    return respond


class NoCandidates(Diagnosis):
    """The labelled fixture source without any candidate: exploration needs no diagnosed problem."""

    def diagnose(self, request):
        return Success(replace(super().diagnose(request).value, candidates=()))


def harness(*decisions, analysis=(1.5, 1.4), diagnosis=None, request=None, **kwargs):
    return Harness(analysis=analysis, decisions=decisions, request=request or exploratory_request(),
                   diagnosis=diagnosis or NoCandidates(), **kwargs)  # fmt: skip


# --- records ------------------------------------------------------------------------------------------------------------


def test_exploratory_criteria_are_guard_only_and_have_their_own_codec_tag():
    assert isinstance(EXPLORE, AcceptanceCriteria) and EXPLORE != replace(CRITERIA, criteria_id=EXPLORE.criteria_id)
    stored = encode(EXPLORE)
    assert stored["$t"] == "verification.ExploratoryCriteria" and set(stored["f"]) == set(encode(CRITERIA)["f"])
    assert decode(loads(dumps(stored))) == EXPLORE and type(decode(stored)) is ExploratoryCriteria


@pytest.mark.parametrize(
    "changes, reason",
    [
        (dict(guards=()), "guards"),
        (dict(targets=CRITERIA.targets), "targets"),
        (dict(improvements=CRITERIA.improvements), "improvements"),
        (dict(guards=(CEILING, CEILING)), "duplicate"),
        (dict(guards=(CRITERIA.targets[0],)), "guards"),
        (dict(guards=[CEILING]), "guards"),
        (dict(version=" "), "version"),
    ],
)
def test_exploratory_criteria_accept_nothing_but_technical_guards(changes, reason):
    with pytest.raises(ValueError, match=reason):
        replace(EXPLORE, **changes)


def test_ordinary_criteria_still_need_a_target_and_an_improvement():
    for empty in ("targets", "improvements"):
        with pytest.raises(ValueError, match=empty):
            replace(CRITERIA, **{empty: ()})


def test_old_criteria_and_results_are_stored_byte_for_byte_as_before():
    """Digests of the canonical text at 7b1b2bb, before this increment."""
    result = VerificationResult(
        VerificationResultId("v"), CriteriaId("c"), "1", AssessmentMode.ATTEMPT,
        (CheckResult(ConditionId("t"), CheckStatus.PASS, "x", (ObservationId("o"),)),), Verdict.ACCEPTED,
        TargetStatus.SATISFIED,
    )  # fmt: skip
    pinned = {
        CRITERIA: "229bf4710850e2964fc0becf1f457d26decea940ed874429bc9a7bccf01f6180",
        result: "bfafdd12c3b0ad9a4713ff0981b1c6f4b39ea57dcb67d8501488bd4797172a12",
    }
    for record, digest in pinned.items():
        assert hashlib.sha256(dumps(encode(record)).encode()).hexdigest() == digest
        assert decode(loads(dumps(encode(record)))) == record


def test_the_exploratory_outcome_holds_an_action_and_its_justification_and_no_problem_or_objective():
    situation = first_situation()
    decision = explore(1.0)(situation).value.decision
    assert set(encode(decision.outcome)["f"]) == {"action", "expected_effect", "justification"}
    assert decode(loads(dumps(encode(decision)))) == decision
    with pytest.raises(ValueError, match="observation"):
        replace(decision, evidence_ids=())
    with pytest.raises(ValueError):
        replace(decision.outcome, expected_effect=" ")


# --- verification result, consistency and routing --------------------------------------------------------------------------


def result(criteria, mode, statuses, verdict, target_status):
    conditions = (*criteria.targets, *criteria.improvements, *criteria.guards)
    checks = tuple(
        CheckResult(c.condition_id, s, "labelled",
                    (ObservationId("o"),) if s in (CheckStatus.PASS, CheckStatus.FAIL) else ())
        for c, s in zip(conditions, statuses, strict=True)
    )  # fmt: skip
    return VerificationResult(VerificationResultId("v"), criteria.criteria_id, criteria.version, mode, checks, verdict,
                              target_status)  # fmt: skip


PASS, FAIL, MISSING, DEFERRED = (
    CheckStatus.PASS, CheckStatus.FAIL, CheckStatus.UNAVAILABLE, CheckStatus.NOT_APPLICABLE)  # fmt: skip
INITIAL, ATTEMPT = AssessmentMode.INITIAL, AssessmentMode.ATTEMPT
NOT_CONFIGURED = TargetStatus.NOT_CONFIGURED


@pytest.mark.parametrize(
    "mode, statuses, verdict, route",
    [
        (INITIAL, (PASS, DEFERRED), Verdict.ACCEPTED, VerificationRoute.CHECK_BASELINE_READINESS),
        (INITIAL, (FAIL, DEFERRED), Verdict.REJECTED, VerificationRoute.FINISH_INITIAL_GUARD_FAILED),
        (INITIAL, (MISSING, DEFERRED), Verdict.INCONCLUSIVE, VerificationRoute.FINISH_INITIAL_INCONCLUSIVE),
        (ATTEMPT, (PASS, PASS), Verdict.ACCEPTED, VerificationRoute.COMMIT_THEN_FINISH),
        (ATTEMPT, (PASS, FAIL), Verdict.REJECTED, VerificationRoute.RESTORE_THEN_CONSIDER_ITERATION),
        (ATTEMPT, (PASS, MISSING), Verdict.INCONCLUSIVE, VerificationRoute.RECONCILE_THEN_FINISH_INCONCLUSIVE),
    ],
)
def test_exploratory_results_route_without_any_initial_success(mode, statuses, verdict, route):
    assert route_verification(result(EXPLORE, mode, statuses, verdict, NOT_CONFIGURED), EXPLORE) is route


@pytest.mark.parametrize("status", [TargetStatus.SATISFIED, TargetStatus.UNMET, TargetStatus.UNKNOWN])
def test_an_exploratory_result_never_claims_a_target_status(status):
    verdict = Verdict.INCONCLUSIVE if status is TargetStatus.UNKNOWN else Verdict.ACCEPTED
    with pytest.raises(ValueError, match="target"):
        validate_verification_references(result(EXPLORE, ATTEMPT, (PASS, PASS), verdict, status), EXPLORE)


@pytest.mark.parametrize("verdict", list(Verdict))
def test_target_based_criteria_refuse_the_not_configured_status(verdict):
    statuses = (PASS, PASS, FAIL if verdict is Verdict.REJECTED else PASS)
    with pytest.raises(ValueError, match="target"):
        validate_verification_references(result(CRITERIA, ATTEMPT, statuses, verdict, NOT_CONFIGURED), CRITERIA)


def test_an_accepted_exploratory_result_cannot_hide_a_failed_or_missing_guard():
    for statuses in ((PASS, FAIL), (PASS, MISSING)):
        with pytest.raises(ValueError):
            validate_verification_references(
                result(EXPLORE, ATTEMPT, statuses, Verdict.ACCEPTED, NOT_CONFIGURED), EXPLORE
            )
    with pytest.raises(ValueError):
        result(EXPLORE, INITIAL, (FAIL, DEFERRED), Verdict.ACCEPTED, NOT_CONFIGURED)


def test_objectives_cannot_be_approved_under_exploratory_criteria():
    from test_objective_proposals import approval

    situation = first_situation()
    with pytest.raises(ValueError, match="target"):
        validate_objective_approvals((approval(),), EXPLORE, situation.state.snapshot)


# --- the gate -------------------------------------------------------------------------------------------------------------


def first_situation(diagnosis=None, criteria=None):
    h = harness(no_change, diagnosis=diagnosis)
    h.run()
    (situation,) = h.decider.situations
    return situation if criteria is None else replace(situation, criteria=criteria)


@pytest.mark.parametrize("gain", [-3.0, -0.05, 0.05, 3.0])
def test_available_cited_evidence_is_enough_in_either_direction_and_at_any_size(gain):
    """No candidate, hypothesis, objective or minimum change is required; bounds are admission's, not the gate's."""
    situation = first_situation()
    assert situation.diagnosis.candidates == ()
    assert isinstance(assess_decision(situation, explore(gain)(situation).value), ReadyForAdmission)


def test_an_exploratory_proposal_under_ordinary_criteria_is_an_invalid_response():
    situation = first_situation(criteria=CRITERIA)
    gated = assess_decision(situation, explore(1.0)(situation).value)
    assert isinstance(gated, InvalidResponse) and "exploratory" in gated.explanation
    with pytest.raises(ValueError, match="exploratory"):
        validate_decision_response(situation, explore(1.0)(situation).value)


def test_a_proposal_whose_cited_evidence_is_all_unavailable_is_blocked():
    situation = first_situation()
    missing = tuple(replace(o, result=Unavailable("labelled")) for o in situation.observations)
    situation = replace(situation, observations=missing)
    response = explore(1.0)(situation).value
    gated = assess_decision(situation, response)
    assert isinstance(gated, ExploratoryBlocked) and gated.decision is response.decision
    assert decode(loads(dumps(encode(gated)))) == gated


def test_an_available_observation_that_is_not_cited_supports_nothing():
    situation = first_situation()
    (observed,) = situation.observations
    missing = replace(observed, observation_id=ObservationId("missing"), result=Unavailable("labelled"),
                      metric=VersionRef("metric-b", "1"))  # fmt: skip
    situation = replace(situation, observations=(observed, missing))
    cited = explore(1.0, evidence=(missing.observation_id,))(situation).value
    assert isinstance(assess_decision(situation, cited), ExploratoryBlocked)
    both = explore(1.0, evidence=(missing.observation_id, observed.observation_id))(situation).value
    assert isinstance(assess_decision(situation, both), ReadyForAdmission)


def test_references_still_have_to_be_real_and_bound():
    situation = first_situation()
    response = explore(1.0, evidence=(ObservationId("invented"),))(situation).value
    assert isinstance(assess_decision(situation, response), InvalidResponse)


def test_a_hypothesis_still_justifies_no_diagnosis_based_action_in_an_exploratory_run():
    situation = first_situation(HypothesisDiagnosis())
    assert isinstance(assess_decision(situation, propose_diagnosed(-1.0)(situation, 1).value), EvidenceBlocked)
    assert isinstance(assess_decision(situation, explore(-1.0)(situation).value), ReadyForAdmission)


# --- the loop ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("gain", [-3.0, 3.0])
@pytest.mark.parametrize("diagnosis", [NoCandidates, HypothesisDiagnosis, Diagnosis])
def test_a_trial_in_either_direction_is_retained_technically_and_ends_the_run(gain, diagnosis):
    h = harness(explore(gain), diagnosis=diagnosis())
    report = h.run()
    assert outcome(report) == (RunOutcome.TECHNICALLY_ACCEPTED, R.EXPLORATORY_CANDIDATE_RETAINED)
    assert report.final_run.final_project_state is FinalProjectState.ACCEPTED_EDITS_RETAINED
    assert report.verified == report.authoritative and report.authoritative.sequence == 1
    assert usage_counts(report) == (1, 1, 1, 0)
    (before, after) = payloads(report, VerificationResult)
    assert before.target_status is after.target_status is NOT_CONFIGURED
    text = report.final_run.termination_explanation
    assert "technically accepted exploratory candidate" in text and "target" not in text
    assert "improved" not in text.replace("no claim that the mix improved", "")


def test_passing_baseline_guards_continue_to_a_decision_instead_of_a_musical_success():
    h = harness(no_change)
    report = h.run()
    assert len(h.decider.situations) == 1
    assert outcome(report) == (RunOutcome.ABSTAINED, R.NO_CHANGE_PROPOSED)


@pytest.mark.parametrize("response, reason", [
    (no_change, R.NO_CHANGE_PROPOSED),
    (abstain(AbstentionReason.NO_JUSTIFIED_ACTION), R.NO_JUSTIFIED_ACTION),
    (abstain(AbstentionReason.INSUFFICIENT_EVIDENCE), R.INSUFFICIENT_EVIDENCE),
])  # fmt: skip
def test_no_change_and_abstention_stay_normal(response, reason):
    h = harness(response)
    report = h.run()
    assert outcome(report) == (RunOutcome.ABSTAINED, reason)
    assert h.renderer.requests == [] and report.final_run.final_project_state is FinalProjectState.UNCHANGED


def test_a_failing_baseline_guard_stops_before_diagnosis_and_decision():
    h = harness(explore(-1.0), analysis=(3.5,))
    report = h.run()
    assert outcome(report) == (RunOutcome.FAILED, R.INITIAL_GUARD_FAILED)
    assert "ceiling" in report.final_run.termination_explanation
    assert h.decider.situations == [] and h.diagnosis.requests == [] and h.renderer.requests == []


def test_an_unavailable_baseline_guard_is_inconclusive():
    report = harness(explore(-1.0), analysis=(Unavailable("labelled"),)).run()
    assert outcome(report) == (RunOutcome.FAILED, R.INITIAL_ASSESSMENT_INCONCLUSIVE)


def test_an_unavailable_comparison_baseline_stops_a_delta_only_run():
    h = harness(explore(-1.0), analysis=(Unavailable("labelled"),), request=exploratory_request(guards=(DELTA,)))
    report = h.run()
    assert outcome(report) == (RunOutcome.FAILED, R.REQUIRED_BASELINE_UNAVAILABLE) and h.decider.situations == []


@pytest.mark.parametrize("candidate", [4.0, 3.9, -0.6])
def test_a_failed_candidate_guard_is_restored_and_the_next_round_is_bounded(candidate):
    h = harness(explore(3.0), no_change, analysis=(1.5, candidate))
    report = h.run()
    assert outcome(report) == (RunOutcome.ABSTAINED, R.NO_CHANGE_PROPOSED)
    assert report.authoritative.sequence == 0
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED
    assert len(h.decider.situations) == 2 and h.decider.situations[1].history.entries


def test_an_unavailable_candidate_guard_is_never_retained():
    report = harness(explore(3.0), analysis=(1.5, Unavailable("labelled"))).run()
    assert report.final_run.termination_reason is R.VERIFICATION_INCONCLUSIVE
    assert report.authoritative.sequence == 0


def test_a_technical_acceptance_needs_a_verified_known_state_within_the_time_limit():
    report = harness(explore(3.0)).run()
    with pytest.raises(ValueError, match="TECHNICALLY_ACCEPTED"):
        replace(report.final_run, final_project_state=FinalProjectState.UNKNOWN)
    with pytest.raises(ValueError, match="TECHNICALLY_ACCEPTED"):
        replace(report, final_run=replace(report.final_run, usage=replace(report.final_run.usage, elapsed_seconds=60.0)),
                completion=replace(report.completion, monotonic_seconds=60.0))  # fmt: skip
    reads = harness(explore(3.0))
    reads.run()
    late = harness(explore(3.0), clock=Clock(values={reads.clock.reads - 1: 1000.0})).run()
    assert outcome(late) == (RunOutcome.LIMIT_REACHED, R.ELAPSED_TIME_LIMIT)
    assert late.authoritative.sequence == 1  # the committed state stays authoritative; only the claim is withdrawn


def test_an_uncertain_commit_claims_no_technical_acceptance():
    from test_coordinator import FaultyJournal

    h = harness(explore(3.0), journal=lambda j: FaultyJournal(j, commit_fault="unknown-before-write",
                                                              query_fault="unknown"))  # fmt: skip
    report = h.run()
    assert outcome(report) == (RunOutcome.FAILED, R.ACCEPTANCE_COMMIT_UNCERTAIN)


@pytest.mark.parametrize("case", ["protected", "above", "below", "no permission"])
def test_protected_tracks_and_supported_bounds_still_refuse(case):
    gain, track, protected = {"protected": (1.0, T1, frozenset({T1})), "above": (6.5, T1, frozenset()),
                              "below": (-6.5, T1, frozenset()), "no permission": (1.0, T2, frozenset())}[case]  # fmt: skip
    h = harness(explore(gain, track), no_change, request=exploratory_request(protected=protected))
    report = h.run()
    assert h.renderer.requests == [] and report.authoritative.sequence == 0
    (feedback, *_) = payloads(report, DecisionFeedback)
    assert feedback.outcome.disposition.value == "rejected"


def test_unavailable_cited_evidence_is_recorded_as_insufficient_and_executes_nothing(monkeypatch):
    real = assess_decision

    def blocked(situation, response, objectives=()):
        missing = tuple(replace(o, result=Unavailable("labelled")) for o in situation.observations)
        return real(replace(situation, observations=missing), response, objectives)

    monkeypatch.setattr("autonomous_mixing.core.loop.decision_round.assess_decision", blocked)
    h = harness(explore(1.0))
    report = h.run()
    assert outcome(report) == (RunOutcome.ABSTAINED, R.INSUFFICIENT_EVIDENCE)
    (feedback,) = payloads(report, DecisionFeedback)
    assert feedback.outcome.reason_code == "insufficient_evidence"
    assert payloads(report, ExploratoryBlocked) and h.renderer.requests == []
    assert usage_counts(report) == (1, 1, 0, 0)  # the attempt is charged before the gate, as for every proposal


def test_budgets_are_unchanged():
    report = harness(explore(1.0), request=exploratory_request(max_attempts=0)).run()
    assert report.final_run.termination_reason is R.ATTEMPT_LIMIT and "render" not in {
        o.value for o in operations(report)
    }
    report = harness(explore(1.0), request=exploratory_request(max_render_calls=0)).run()
    assert report.final_run.termination_reason is R.RENDER_CALL_LIMIT


def test_an_exploratory_proposal_in_an_ordinary_run_is_refused_by_the_loop():
    h = Harness(decisions=(explore(-1.0),), diagnosis=NoCandidates())
    report = h.run()
    assert report.final_run.termination_reason is R.INVALID_DECISION_RESPONSE and h.renderer.requests == []


def test_the_diagnosed_route_keeps_its_gate_in_an_exploratory_run():
    """Existing gates are not changed; technical retention is still all that its guards can establish."""
    report = harness(propose_diagnosed(-1.0), diagnosis=Diagnosis()).run()
    assert outcome(report) == (RunOutcome.TECHNICALLY_ACCEPTED, R.EXPLORATORY_CANDIDATE_RETAINED)
    report = harness(propose_diagnosed(-1.0), diagnosis=Diagnosis(insufficient=True)).run()
    assert outcome(report) == (RunOutcome.ABSTAINED, R.INSUFFICIENT_EVIDENCE)


# --- both directions on real synthetic files (offline renderer, measurement and integrity) ----------------------------------


def offline_exploration(tmp_path, monkeypatch, gain, *, ending=no_change, delta=10.0):
    """The existing offline engineering composition with guard-only criteria and a labelled simulated range."""
    real_run = offline.run
    seen = {}

    def run(request, **collaborators):
        (guard,) = request.configuration.criteria.guards
        guard = replace(guard, maximum_absolute_delta=MeasuredScalar(delta, "dBFS"))
        ceiling = AbsoluteGuard(
            ConditionId("ceiling"), guard.selector, ComparisonOperator.LE, MeasuredScalar(0.0, "dBFS")
        )
        definition = request.measurements[0].definition
        request = replace(
            request,
            configuration=replace(request.configuration, criteria=ExploratoryCriteria(
                CriteriaId("explore"), "1", (), (), (ceiling, guard))),
            measurements=tuple(replace(m, condition_id=g.condition_id, definition=definition)
                               for m, g in zip(request.measurements, (ceiling, guard), strict=False)),
            policy=BOTH_WAYS,
        )  # fmt: skip
        seen["request"] = request
        collaborators["diagnosis_source"] = NoCandidates()
        collaborators["journal"] = offline.InMemoryRunJournal(
            request.run_id, offline.AcceptedReference(request.initial_state, 0)
        )
        seen["report"] = real_run(request, **collaborators)
        return seen["report"]

    monkeypatch.setattr(offline, "run", run)
    monkeypatch.setattr(offline, "propose", explore)
    offline.execute(tmp_path / "run", gains=(gain,), ending=ending)
    return seen["report"]


@pytest.mark.parametrize("gain", [-3.0, 3.0])
def test_a_real_render_in_either_direction_is_measured_and_retained_technically(tmp_path, monkeypatch, gain):
    report = offline_exploration(tmp_path, monkeypatch, gain)
    assert outcome(report) == (RunOutcome.TECHNICALLY_ACCEPTED, R.EXPLORATORY_CANDIDATE_RETAINED)
    (track,) = [g for g in report.authoritative.state.processing.track_gains if g.track_id == T1]
    assert track.gain_db == gain and report.authoritative.sequence == 1
    check = {c.condition_id.value: c for c in payloads(report, VerificationResult)[-1].checks}["guard"]
    assert check.status is PASS and len(check.evidence_ids) == 2  # a fresh measurement compared with the initial one


@pytest.mark.parametrize("gain", [-3.0, 3.0])
def test_a_real_render_beyond_a_guard_is_rejected_and_restored(tmp_path, monkeypatch, gain):
    report = offline_exploration(tmp_path, monkeypatch, gain, delta=1.0)
    assert outcome(report) == (RunOutcome.ABSTAINED, R.NO_CHANGE_PROPOSED)
    assert report.authoritative.sequence == 0
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED


assert ANALYSIS_DEFINITIONS  # the shared fixture's one definition serves every guard above
