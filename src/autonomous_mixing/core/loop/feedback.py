"""Feedback responsibilities of the controlled serial coordinator: compact DecisionFeedback entries and the
historical observation copies they cite, each keeping the state revision it was recorded for.
"""

from collections.abc import Callable
from dataclasses import replace
from types import EllipsisType

from autonomous_mixing.core.loop.runtime import record
from autonomous_mixing.core.ports.coordinator_runtime import IdentitySource
from autonomous_mixing.core.ports.run_journal import RunJournal
from autonomous_mixing.core.records.actions import Action, ExecutionStatus, RollbackStatus
from autonomous_mixing.core.records.coordinator_progress import PreparedCorrection, RuntimeProgress, Stop
from autonomous_mixing.core.records.decision import DecisionResponse
from autonomous_mixing.core.records.feedback import (
    ActionFeedback,
    ActionFeedbackDisposition,
    DecisionFeedback,
    FeedbackOutcome,
    FeedbackStage,
    ObservationFeedback,
)
from autonomous_mixing.core.records.identifiers import AttemptId, DecisionCallId, DecisionId, Revision
from autonomous_mixing.core.records.project import ProjectState
from autonomous_mixing.core.records.run_trace import DispatchIntent, OperationKind, OperationObserved
from autonomous_mixing.core.records.verification import VerificationResult
from autonomous_mixing.core.records.verification_evidence import StateEvidence


def add_feedback(
    progress: RuntimeProgress,
    call_id: DecisionCallId,
    before: ProjectState,
    outcome: FeedbackOutcome,
    *,
    decision_id: DecisionId | None = None,
    candidate: Revision | None = None,
    selected: Revision | None | EllipsisType = ...,
    identities: IdentitySource,
    journal: RunJournal,
    on_progress: Callable[[RuntimeProgress], None],
) -> tuple[RuntimeProgress, Stop | None]:
    selected_revision = before.revision if selected is ... else selected
    # Match the durable call boundary, not just DecisionId: legacy scripted DAW continuations may reuse IDs.
    intents = {
        e.event_id
        for e in progress.known
        if isinstance(e.payload, DispatchIntent)
        and e.payload.operation is OperationKind.DECIDE
        and e.payload.request.usage.decision_calls == len(progress.history) + 1
    }
    assessments = [
        e.payload.outcome.assessment
        for e in progress.known
        if isinstance(e.payload, OperationObserved)
        and e.payload.intent_id in intents
        and isinstance(e.payload.outcome, DecisionResponse)
        and e.payload.outcome.decision.decision_id == decision_id
    ]
    if len(assessments) > 1:
        raise ValueError("duplicate recorded decision response for feedback")
    entry = DecisionFeedback(
        call_id,
        len(progress.history) + 1,
        progress.request.run_id,
        progress.request.initial_state.project_id,
        before.revision,
        candidate,
        selected_revision,
        decision_id,
        progress.usage,
        outcome,
        assessment=assessments[0] if assessments else None,
    )
    progress = replace(progress, history=progress.history + (entry,))
    on_progress(progress)
    progress, recording_stop = record(progress, entry, identities=identities, journal=journal, on_progress=on_progress)
    return (progress, recording_stop)


def copied(
    verification: VerificationResult | None, bundles: tuple[StateEvidence, ...]
) -> tuple[ObservationFeedback, ...]:
    if verification is None:
        return ()
    by_id = {}
    for bundle in bundles:
        for observation in bundle.observations:
            by_id.setdefault(observation.observation_id, (bundle.state.revision, observation))
    cited = dict.fromkeys((e for check in verification.checks for e in check.evidence_ids))
    return tuple((ObservationFeedback(*by_id[e]) for e in cited))


def _rejection(
    action: Action,
    attempt_id: AttemptId | None,
    stage: FeedbackStage,
    code: str,
    explanation: str,
    *,
    not_executed: bool = False,
) -> ActionFeedback:
    # A no-op charges no attempt. If evidence/admission still refuses it, preserve that refusal
    # as a non-executed outcome rather than inventing an AttemptId or violating the feedback record.
    disposition = (
        ActionFeedbackDisposition.NOT_EXECUTED
        if not_executed or attempt_id is None
        else ActionFeedbackDisposition.REJECTED
    )
    return ActionFeedback(action, attempt_id, None, disposition, stage, None, None, None, code, explanation, ())


def _effect_feedback(
    ctx: PreparedCorrection,
    status: ExecutionStatus,
    rollback: RollbackStatus | None,
    *,
    stage: FeedbackStage,
    verification: VerificationResult | None,
    observations,
    reason: Stop,
) -> ActionFeedback:
    """Feedback for a dispatched effect that was not accepted, given the recovery outcome."""
    action, attempt, execution = (ctx.action, ctx.attempt_id, ctx.execution_id)
    code, explanation = (reason[0].value, reason[1])
    keep = verification if status is ExecutionStatus.CANDIDATE_READY else None
    copies = observations if keep is not None else ()
    if rollback is RollbackStatus.VERIFIED and status is ExecutionStatus.CANDIDATE_READY:
        return ActionFeedback(
            action,
            attempt,
            execution,
            ActionFeedbackDisposition.ROLLED_BACK,
            FeedbackStage.RECOVERY,
            status,
            keep,
            RollbackStatus.VERIFIED,
            code,
            explanation,
            copies,
        )
    if rollback is RollbackStatus.VERIFIED and status in (ExecutionStatus.NOT_STARTED, ExecutionStatus.FAILED):
        failed_stage = stage if stage in (FeedbackStage.PREPARATION, FeedbackStage.RENDER) else FeedbackStage.RENDER
        return ActionFeedback(
            action,
            attempt,
            execution,
            ActionFeedbackDisposition.FAILED,
            failed_stage,
            status,
            None,
            None,
            code,
            explanation,
            (),
        )
    rollback_status = rollback if rollback in (RollbackStatus.FAILED, RollbackStatus.UNCERTAIN) else None
    if rollback is RollbackStatus.VERIFIED:
        rollback_status = RollbackStatus.VERIFIED
    elif rollback_status is None and status is not ExecutionStatus.UNCERTAIN:
        rollback_status = RollbackStatus.UNCERTAIN
    return ActionFeedback(
        action,
        attempt,
        execution,
        ActionFeedbackDisposition.UNRESOLVED,
        FeedbackStage.RECOVERY,
        status,
        keep,
        rollback_status,
        code,
        explanation,
        copies,
    )
