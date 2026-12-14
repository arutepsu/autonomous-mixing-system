"""The decision gate: route one decision after PLAN/DECIDE and before ACT.

Standalone: it reads only the supplied records and is not yet called by a loop. It does not apply
scope, capability or gain-permission rules, call admission, infer missing musical context, render,
charge budgets or persist anything.
"""

from typing import assert_never

from autonomous_mixing.core.ports.decision import validate_decision_response
from autonomous_mixing.core.records.decision import (
    Abstain,
    AbstentionReason,
    Decision,
    DecisionResponse,
    NoChange,
    ProposeAction,
    ProposeExploratoryAction,
    ProposeObjectiveAction,
    ProposeVerificationAction,
    Situation,
)
from autonomous_mixing.core.records.decision_gate import (
    DecisionGateResult,
    DeclineAction,
    EvidenceBlocked,
    ExploratoryBlocked,
    InvalidResponse,
    KeepState,
    ObjectiveGateCode,
    ObjectiveNotEstablished,
    ReadyForAdmission,
    RequestContext,
)
from autonomous_mixing.core.records.diagnosis import ProblemCandidate
from autonomous_mixing.core.records.ducking import SetTrackDucking
from autonomous_mixing.core.records.equalization import SetTrackBellEq
from autonomous_mixing.core.records.identifiers import ObservationId
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.masking_diagnosis import EXPERIMENTAL_HYPOTHESIS_METHOD_NAME
from autonomous_mixing.core.records.objectives import ObjectiveDirection, ObjectiveEvidence
from autonomous_mixing.core.records.observation import Observation, Unavailable
from autonomous_mixing.core.records.project import ProjectState
from autonomous_mixing.core.records.verification import CheckStatus


def _lacks_available_evidence(candidate: ProblemCandidate, observations: dict[ObservationId, Observation]) -> bool:
    """Informational hypotheses never establish action authority; other candidates need available evidence."""
    if candidate.method.name == EXPERIMENTAL_HYPOTHESIS_METHOD_NAME or candidate.evidence.insufficient_evidence:
        return True
    return all(isinstance(observations[o].result, Unavailable) for o in candidate.evidence_ids)


def _current_gain_db(state: ProjectState, track) -> float | None:
    """The track's current absolute application gain: the DAW selection on the DAW path, else the offline gain."""
    if state.daw is not None:
        gains = {t.track_id: t.selected_gain_db for t in state.daw.tracks}
    else:
        gains = {t.track_id: t.gain_db for t in state.processing.track_gains}
    return gains.get(track)


def _same_observations(left: tuple[Observation, ...], right: tuple[Observation, ...]) -> bool:
    """Equal as complete records keyed by ID (order-free); a same-ID substitution differs."""
    return len(left) == len(right) and {o.observation_id: o for o in left} == {o.observation_id: o for o in right}


def _objective_route(situation: Situation, decision: Decision, evidence: ObjectiveEvidence) -> DecisionGateResult:
    """ADR-046: the approved objective is unmet in the recorded assessment of exactly this state, and the action
    addresses it (its track, and the limited direction assumption). A route is not permission."""
    outcome = decision.outcome

    def blocked(code: ObjectiveGateCode, explanation: str) -> ObjectiveNotEstablished:
        return ObjectiveNotEstablished(decision, code, explanation)

    if isinstance(outcome.action.operation, SetTrackBellEq):
        return blocked(ObjectiveGateCode.UNSUPPORTED_OPERATION, "objective direction rules support gain only, not EQ")
    if isinstance(outcome.action.operation, SetTrackDucking):  # ADR-074
        return blocked(
            ObjectiveGateCode.UNSUPPORTED_OPERATION, "objective direction rules support gain only, not ducking"
        )
    approval, assessment, check = evidence.approval, evidence.assessment, evidence.check
    if assessment is None or check is None:
        return blocked(ObjectiveGateCode.UNASSESSED, "no reproducible recorded assessment of the current state")
    if (
        assessment.assessed.state != situation.state
        or assessment.criteria != situation.criteria
        or not _same_observations(assessment.assessed.observations, situation.observations)
    ):
        return blocked(ObjectiveGateCode.STALE_ASSESSMENT, "the recorded assessment is not bound to this decision's "
                       "exact state, criteria and observations")  # fmt: skip
    if check.status is CheckStatus.PASS:
        return blocked(ObjectiveGateCode.NOT_UNMET, f"the approved objective {approval.condition_id} is met")
    if check.status is not CheckStatus.FAIL:
        return blocked(ObjectiveGateCode.UNASSESSED, f"the approved objective's check is {check.status.value}")
    uncited = [str(o) for o in check.evidence_ids if o not in set(decision.evidence_ids)]
    if uncited:
        return blocked(ObjectiveGateCode.EVIDENCE_UNCITED, f"the proposal does not cite the objective's check "
                       f"evidence: {', '.join(uncited)}")  # fmt: skip
    operation = outcome.action.operation
    if operation.track_id != approval.track_id:
        return blocked(ObjectiveGateCode.TRACK_MISMATCH, f"the action targets {operation.track_id}, the approved "
                       f"objective {approval.track_id}")  # fmt: skip
    current = _current_gain_db(situation.state, operation.track_id)
    lower = approval.direction is ObjectiveDirection.LOWER
    if current is None or (operation.value_db >= current if lower else operation.value_db <= current):
        return blocked(ObjectiveGateCode.DIRECTION_MISMATCH, f"the proposed gain {operation.value_db!r} dB does not "
                       f"move {approval.direction.value} than the current {current!r} dB (a limited assumption; "
                       "the export and verification decide the result)")  # fmt: skip
    return ReadyForAdmission(decision)


def assess_decision(
    situation: Situation, response: DecisionResponse, objectives: tuple[ObjectiveEvidence, ...] = ()
) -> DecisionGateResult:
    """Validate a response structurally, then route it.

    A structural failure (``ValueError`` from ``validate_decision_response``) becomes ``InvalidResponse``
    with the original message; other exceptions propagate. NoChange routes to ``KeepState``, a
    MISSING_CONTEXT abstention to ``RequestContext`` and any other abstention to ``DeclineAction``. For a
    proposal, each selected candidate is checked against its own evidence only: it is blocked if its
    method is an informational interaction hypothesis, its evidence is marked insufficient or none of its own observations has a result other than
    ``Unavailable`` (a measured zero is available; partial availability passes). Blocked candidates are
    reported in proposal order as ``EvidenceBlocked``; otherwise the result is ``ReadyForAdmission``,
    which is not permission to act. An objective-driven proposal (ADR-046) is checked against its approval's
    ``ObjectiveEvidence`` (one per approval in ``objectives``) and routes to ``ObjectiveNotEstablished`` or
    ``ReadyForAdmission``; without approvals it is an ``InvalidResponse``.
    """
    require_instance(situation, Situation, "situation")
    require_instance(response, DecisionResponse, "response")
    try:
        validate_decision_response(situation, response, tuple(e.approval for e in objectives))
    except ValueError as error:
        return InvalidResponse(str(error))

    decision = response.decision
    outcome = decision.outcome
    match outcome:
        case NoChange():
            return KeepState(decision)
        case Abstain():
            if outcome.reason is AbstentionReason.MISSING_CONTEXT:
                return RequestContext(decision)
            return DeclineAction(decision)
        case ProposeAction():
            candidates = {candidate.candidate_id: candidate for candidate in situation.diagnosis.candidates}
            observations = {o.observation_id: o for o in situation.observations}
            blocked = tuple(
                candidate_id
                for candidate_id in outcome.candidate_ids
                if _lacks_available_evidence(candidates[candidate_id], observations)
            )
            return EvidenceBlocked(decision, blocked) if blocked else ReadyForAdmission(decision)
        case ProposeObjectiveAction():
            (evidence,) = [e for e in objectives if e.approval.condition_id == outcome.objective_id]
            return _objective_route(situation, decision, evidence)
        case ProposeVerificationAction():
            # Current target references were checked structurally; musical direction remains controller-owned.
            return ReadyForAdmission(decision)
        case ProposeExploratoryAction():
            # ADR-052: exploratory criteria are checked structurally above. Some cited measurement must be available; the
            # gate judges neither the musical choice nor its direction or size. Admission checks scope and bounds next.
            cited = set(decision.evidence_ids)
            available = any(o.observation_id in cited and not isinstance(o.result, Unavailable)
                            for o in situation.observations)  # fmt: skip
            return ReadyForAdmission(decision) if available else ExploratoryBlocked(decision)
        case _:
            assert_never(outcome)
