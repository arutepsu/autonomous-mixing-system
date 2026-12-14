"""The decision port and the checks on its responses and decision references."""

from collections.abc import Iterable
from typing import Protocol

from autonomous_mixing.core.records.context import MusicalContext
from autonomous_mixing.core.records.controller_assessment import ActionBasis
from autonomous_mixing.core.records.decision import (
    ACTION_PROPOSALS,
    Decision,
    DecisionResponse,
    ProposeAction,
    ProposeExploratoryAction,
    ProposeObjectiveAction,
    ProposeVerificationAction,
    Situation,
)
from autonomous_mixing.core.records.ducking import SetTrackDucking
from autonomous_mixing.core.records.identifiers import ObservationId
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.objectives import (
    ApprovedObjective,
    ObjectiveEvidence,
    validate_objective_approvals,
)
from autonomous_mixing.core.records.observation import MeasuredScalar, Observation
from autonomous_mixing.core.records.project import ProjectSnapshot
from autonomous_mixing.core.records.results import PortResult
from autonomous_mixing.core.records.verification import ExploratoryCriteria, ProblemFeedbackCriteria


class DecisionMaker(Protocol):
    """Proposes one action or an abstention for a decision request.

    Implementations return expected failures as ``PortFailure``; callers validate successful
    responses with ``validate_decision_response``. A response is a proposal, not permission to
    execute.
    """

    def decide(
        self, request: Situation, objectives: tuple[ObjectiveEvidence, ...] = ()
    ) -> PortResult[DecisionResponse]: ...


def validate_decision_response(
    request: Situation, response: DecisionResponse, approvals: tuple[ApprovedObjective, ...] = ()
) -> None:
    """Check a decision's structural references and controller identity against its request.

    For a proposed action, every selected candidate must exist in ``request.diagnosis`` and all of its
    evidence must be among the decision's evidence IDs (extra evidence is allowed; unselected candidates
    impose nothing). An objective-driven proposal (ADR-046) must name one of ``approvals``, which must equal targets
    of ``request.criteria`` exactly; the default ``()`` approves nothing, so such a proposal is invalid for every
    caller that does not pass the run's approvals. NoChange and Abstain pass this structural
    check. This is not a semantic evidence gate: it does not judge whether the evidence is sufficient, an objective
    unmet, the action justified or permitted.
    """
    _validate_structure(request, response)
    decision = response.decision
    if isinstance(decision.outcome, ProposeObjectiveAction):
        validate_objective_approvals(approvals, request.criteria, request.state.snapshot)
        if decision.outcome.objective_id not in {a.condition_id for a in approvals}:
            raise ValueError(f"objective-driven proposal names {decision.outcome.objective_id}, which is not an "
                             "approved objective of this run")  # fmt: skip


def validate_gated_decision_response(request: Situation, response: DecisionResponse) -> None:
    """The structural re-check after the mandatory decision gate (admission, its preflight and DAW reruns).

    It checks references, controller, selected candidates and the action's track exactly as
    ``validate_decision_response`` does, but it does not assess objective approval (ADR-046): the gate, which
    always receives the run's approvals, established that before admission. Never use it in place of the gate.
    """
    _validate_structure(request, response)


def _validate_structure(request: Situation, response: DecisionResponse) -> None:
    require_instance(request, Situation, "request")
    require_instance(response, DecisionResponse, "response")
    decision = response.decision
    validate_decision_references(decision, request.state.snapshot, request.context, request.observations)
    if decision.controller != request.controller:
        raise ValueError(
            f"decision controller {decision.controller.name}@{decision.controller.version} does not match "
            f"the requested controller {request.controller.name}@{request.controller.version}"
        )
    assessment = response.assessment
    if assessment is not None:
        if (assessment.project_id, assessment.revision, assessment.context_id, assessment.context_version) != (
            request.state.project_id,
            request.state.revision,
            request.context.context_id,
            request.context.version,
        ):
            raise ValueError("controller assessments have stale state/context bindings")
        action = isinstance(decision.outcome, ACTION_PROPOSALS)
        if action == (assessment.action_basis is ActionBasis.NONE):
            raise ValueError("assessment action basis contradicts the selected outcome")
        current = {o.observation_id: o for o in request.observations}
        facts = set() if request.context.structured is None else {f.fact_id for f in request.context.structured.facts}
        for item in assessment.entries:
            item.scope.validate_against(request.state.snapshot)
            inner, outer = item.scope, request.scope
            if (
                not set(inner.track_ids) <= set(outer.track_ids)
                or inner.time_range.start_seconds < outer.time_range.start_seconds
                or inner.time_range.end_seconds > outer.time_range.end_seconds
                or outer.frequency_range is not None
                and (
                    inner.frequency_range is None
                    or inner.frequency_range.low_hz < outer.frequency_range.low_hz
                    or inner.frequency_range.high_hz > outer.frequency_range.high_hz
                )
            ):
                raise ValueError("controller assessment lies outside the run scope")
            if not set(item.evidence_ids) <= current.keys() or not set(item.context_fact_ids) <= facts:
                raise ValueError("controller assessment cites unknown current evidence/context")
            if not set(item.evidence_ids) <= set(decision.evidence_ids):
                raise ValueError("decision must cite its assessment evidence")
            if item.assessment_id in assessment.addressed_assessment_ids:
                operation = decision.outcome.action.operation
                target = operation.target_track_id if isinstance(operation, SetTrackDucking) else operation.track_id
                if target not in inner.track_ids:
                    raise ValueError("addressed assessment does not cover the action target")
    if (
        isinstance(request.criteria, ProblemFeedbackCriteria)
        and isinstance(decision.outcome, ACTION_PROPOSALS)
        and not isinstance(decision.outcome, ProposeVerificationAction)
    ):
        raise ValueError("problem-feedback mode requires an explicit verification proposal")
    if isinstance(decision.outcome, ProposeVerificationAction):
        if not isinstance(request.criteria, ProblemFeedbackCriteria) or request.state.daw is not None:
            raise ValueError("verification proposals require an explicit offline problem-feedback contract")
        targets = {t.condition_id: t for t in request.criteria.targets}
        op = decision.outcome.action.operation
        track = op.target_track_id if isinstance(op, SetTrackDucking) else op.track_id
        cited = set(decision.evidence_ids)
        for cid in decision.outcome.target_ids:
            if cid not in targets or track not in targets[cid].selector.scope.track_ids:
                raise ValueError("verification target is unknown or does not include the action target")
            selector = targets[cid].selector
            matches = [o for o in request.observations if o.metric == selector.metric and o.scope == selector.scope]
            if (
                len(matches) != 1
                or matches[0].observation_id not in cited
                or not isinstance(matches[0].result, MeasuredScalar)
                or matches[0].result.unit != targets[cid].threshold.unit
            ):
                raise ValueError("verification proposal requires its exact available current target evidence")
    if isinstance(decision.outcome, ProposeExploratoryAction) and not isinstance(request.criteria, ExploratoryCriteria):
        raise ValueError("an exploratory proposal needs a run with exploratory criteria")
    if isinstance(decision.outcome, ProposeAction):
        candidates = {candidate.candidate_id: candidate for candidate in request.diagnosis.candidates}
        unknown = [str(c) for c in decision.outcome.candidate_ids if c not in candidates]
        if unknown:
            raise ValueError(f"proposed action cites candidates not in the diagnosis report: {', '.join(unknown)}")
        cited = set(decision.evidence_ids)
        for candidate_id in decision.outcome.candidate_ids:
            uncited = [str(o) for o in candidates[candidate_id].evidence_ids if o not in cited]
            if uncited:
                raise ValueError(
                    f"proposed action selects candidate {candidate_id} but does not cite its evidence: "
                    f"{', '.join(uncited)}"
                )


def validate_decision_references(
    decision: Decision,
    snapshot: ProjectSnapshot,
    context: MusicalContext,
    observations: Iterable[Observation],
) -> None:
    """Check a decision's structural references against a snapshot, context and observations.

    This does not verify source-audio provenance (use ``validate_observation_sources``), whether
    the evidence justifies the action, or any protection, capability or bound. Supplied
    observations not referenced by the decision are ignored.
    """
    if decision.project_id != snapshot.project_id:
        raise ValueError(f"decision project {decision.project_id} does not match snapshot {snapshot.project_id}")
    if decision.expected_revision != snapshot.revision:
        raise ValueError(f"decision expects revision {decision.expected_revision}, snapshot is {snapshot.revision}")
    if decision.context_id != context.context_id or decision.context_version != context.version:
        raise ValueError(
            f"decision context {decision.context_id}@{decision.context_version} does not match "
            f"supplied context {context.context_id}@{context.version}"
        )
    context.validate_against(snapshot)

    by_id: dict[ObservationId, Observation] = {}
    for observation in observations:
        require_instance(observation, Observation, "observation")
        if observation.observation_id in by_id:
            raise ValueError(f"duplicate observation ID supplied: {observation.observation_id}")
        by_id[observation.observation_id] = observation
    missing = [str(o) for o in decision.evidence_ids if o not in by_id]
    if missing:
        raise ValueError(f"missing referenced observations: {', '.join(missing)}")
    for observation_id in decision.evidence_ids:
        by_id[observation_id].scope.validate_against(snapshot)

    if isinstance(decision.outcome, ACTION_PROPOSALS):
        operation = decision.outcome.action.operation
        if isinstance(operation, SetTrackDucking):  # ADR-074: the read-only control must be known as well
            snapshot.require_known_tracks((operation.target_track_id,), "proposed action target")
            snapshot.require_known_tracks((operation.control_track_id,), "proposed ducking control")
        else:
            snapshot.require_known_tracks((operation.track_id,), "proposed action target")
