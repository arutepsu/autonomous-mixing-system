"""Immutable internal progress and explicit correction phases for the serial coordinator.

These values describe observed logical facts, not durable storage or physical restoration. Runtime
collaborators and the exception-reporting observer remain function parameters, never record fields.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.acceptance import AcceptanceCommitted, AcceptedReference
from autonomous_mixing.core.records.actions import Action, ExecutionReceipt, SetTrackGain
from autonomous_mixing.core.records.admission import StemBinding
from autonomous_mixing.core.records.budgets import BudgetUsage
from autonomous_mixing.core.records.coordinator_runtime import ClockReading, RunRequest
from autonomous_mixing.core.records.daw_correction import DawCorrectionPlan
from autonomous_mixing.core.records.decision import ACTION_PROPOSALS, Decision
from autonomous_mixing.core.records.diagnosis import DiagnosisReport
from autonomous_mixing.core.records.ducking import SetTrackDucking
from autonomous_mixing.core.records.equalization import SetTrackBellEq
from autonomous_mixing.core.records.feedback import DecisionFeedback
from autonomous_mixing.core.records.identifiers import ArtifactId, AttemptId, DecisionCallId, ExecutionId, Revision
from autonomous_mixing.core.records.integrity import ArtifactRootBinding
from autonomous_mixing.core.records.invariants import require_finite, require_instance, require_text, require_tuple_of
from autonomous_mixing.core.records.objectives import ApprovedObjective
from autonomous_mixing.core.records.project import ProjectState
from autonomous_mixing.core.records.rendering import RenderPlan
from autonomous_mixing.core.records.run_trace import RunTraceEvent
from autonomous_mixing.core.records.termination import TerminationReason
from autonomous_mixing.core.records.verification import VerificationResult
from autonomous_mixing.core.records.verification_assessment import VerificationAssessment
from autonomous_mixing.core.records.verification_evidence import StateEvidence

Stop = tuple[TerminationReason, str]

# The terminal reason an unexpected exception must keep while an external effect or acceptance authority is
# unresolved. ``None`` means nothing is pending (an unexpected error is then a runtime contract failure).
_PENDING_EFFECT_REASONS = frozenset({
    TerminationReason.DAW_COMMAND_UNRESOLVED,
    TerminationReason.DAW_CONVERSION_BLOCKED,
    TerminationReason.REQUIRED_RECOVERY_NOT_PERFORMED,
    TerminationReason.ACCEPTANCE_COMMIT_UNCERTAIN,  # set before offline or DAW acceptance dispatch
    TerminationReason.RESTORATION_UNCERTAIN,  # Increment 4 (ADR-038): restored, rollback not yet established
})  # fmt: skip


@dataclass(frozen=True)
class RuntimeProgress:
    request: RunRequest
    initial: AcceptedReference
    first: ClockReading
    last: ClockReading
    usage: BudgetUsage
    known: tuple[RunTraceEvent, ...]
    unacknowledged: tuple[RunTraceEvent, ...]
    commits: tuple[AcceptanceCommitted, ...]
    recording_ok: bool
    accepted: AcceptedReference
    authority_known: bool
    verified: AcceptedReference | None
    restored_last: bool
    tokens: frozenset[str]
    history: tuple[DecisionFeedback, ...]
    stems: tuple[StemBinding, ...]
    mix_id: ArtifactId
    roots: tuple[ArtifactRootBinding, ...]
    observations: tuple[StateEvidence, ...]
    diagnosed: tuple[Revision, DiagnosisReport] | None
    pending_effect: TerminationReason | None = None  # phase-aware exception reason; default preserves callers
    # Increment 3 (C2): controller time before the current clock segment, and that segment's first reading. A
    # resumed run starts a new segment, so the operator pause is never charged. Offline runs keep one segment.
    elapsed_before: float = 0.0
    segment_start: ClockReading | None = None
    # ADR-046: the run's producer-approved objectives (recorded once at the start; a continuation reloads them)
    objectives: tuple[ApprovedObjective, ...] = ()

    def __post_init__(self) -> None:
        for name, cls in (
            ("request", RunRequest),
            ("initial", AcceptedReference),
            ("first", ClockReading),
            ("last", ClockReading),
            ("usage", BudgetUsage),
            ("accepted", AcceptedReference),
            ("mix_id", ArtifactId),
        ):
            require_instance(getattr(self, name), cls, f"RuntimeProgress.{name}")
        for name, cls in (
            ("known", RunTraceEvent),
            ("unacknowledged", RunTraceEvent),
            ("commits", AcceptanceCommitted),
            ("history", DecisionFeedback),
            ("stems", StemBinding),
            ("roots", ArtifactRootBinding),
            ("observations", StateEvidence),
            ("objectives", ApprovedObjective),
        ):
            require_tuple_of(getattr(self, name), cls, f"RuntimeProgress.{name}", nonempty=False, distinct=False)
        for name in ("recording_ok", "authority_known", "restored_last"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"RuntimeProgress.{name} must be a bool")
        if self.verified is not None:
            require_instance(self.verified, AcceptedReference, "RuntimeProgress.verified")
        if not isinstance(self.tokens, frozenset):
            raise ValueError("RuntimeProgress.tokens must be a frozenset")
        for token in self.tokens:
            require_text(token, "RuntimeProgress.tokens element")
        if self.diagnosed is not None:
            if not isinstance(self.diagnosed, tuple) or len(self.diagnosed) != 2:
                raise ValueError("RuntimeProgress.diagnosed must be a revision/report pair")
            require_instance(self.diagnosed[0], Revision, "RuntimeProgress.diagnosed revision")
            require_instance(self.diagnosed[1], DiagnosisReport, "RuntimeProgress.diagnosed report")
        if require_finite(self.elapsed_before, "RuntimeProgress.elapsed_before") < 0:
            raise ValueError("RuntimeProgress.elapsed_before must be non-negative")
        if self.segment_start is not None:
            require_instance(self.segment_start, ClockReading, "RuntimeProgress.segment_start")
        if self.pending_effect is not None and self.pending_effect not in _PENDING_EFFECT_REASONS:
            raise ValueError("RuntimeProgress.pending_effect must name an unresolved effect or acceptance authority")


@dataclass(frozen=True)
class PreparedCorrection:
    call_id: DecisionCallId
    before: ProjectState
    decision: Decision
    attempt_id: AttemptId
    plan: RenderPlan | DawCorrectionPlan  # ADR-035: the offline render or the DAW correction

    def __post_init__(self) -> None:
        for name, cls in (
            ("call_id", DecisionCallId),
            ("before", ProjectState),
            ("decision", Decision),
            ("attempt_id", AttemptId),
            ("plan", (RenderPlan, DawCorrectionPlan)),
        ):
            require_instance(getattr(self, name), cls, f"PreparedCorrection.{name}")
        if not isinstance(self.decision.outcome, ACTION_PROPOSALS):
            raise ValueError("PreparedCorrection requires a proposed action")
        if (self.before.project_id, self.before.revision) != (self.plan.project_id, self.plan.before_revision):
            raise ValueError("PreparedCorrection before state differs from its plan")
        if (self.action.project_id, self.action.expected_revision) != (self.before.project_id, self.before.revision):
            raise ValueError("PreparedCorrection action differs from its before state")
        operation = self.action.operation
        if isinstance(operation, SetTrackGain):
            target_eq = (
                next((t.setting for t in self.before.equalization.tracks if t.track_id == operation.track_id), None)
                if self.before.equalization
                else None
            )
            expected_gain = operation.value_db
        elif isinstance(operation, SetTrackBellEq):
            if isinstance(self.plan, DawCorrectionPlan):
                raise ValueError("native DAW EQ is not supported")
            target_eq = operation.setting
            gain = next((g for g in self.before.processing.track_gains if g.track_id == operation.track_id), None)
            if gain is None:
                raise ValueError("EQ requires an explicit gain state")
            expected_gain = gain.gain_db
        elif isinstance(operation, SetTrackDucking):  # ADR-074: offline only; gain and EQ of the target unchanged
            if isinstance(self.plan, DawCorrectionPlan):
                raise ValueError("native DAW ducking is not supported")
            target_eq = (
                next(
                    (t.setting for t in self.before.equalization.tracks if t.track_id == operation.target_track_id),
                    None,
                )
                if self.before.equalization
                else None
            )
            gain = next(
                (g for g in self.before.processing.track_gains if g.track_id == operation.target_track_id), None
            )
            if gain is None:
                raise ValueError("ducking requires an explicit gain state")
            expected_gain = gain.gain_db
        else:
            raise ValueError(f"PreparedCorrection does not support {type(operation).__name__}")
        target = operation.target_track_id if isinstance(operation, SetTrackDucking) else operation.track_id
        if (target, expected_gain) != (self.plan.target_track_id, self.plan.requested_gain_db):
            raise ValueError("PreparedCorrection action differs from its render operation")
        if isinstance(self.plan, RenderPlan) and self.plan.target_eq != target_eq:
            raise ValueError("PreparedCorrection plan does not preserve the full target EQ chain")
        if isinstance(self.plan, RenderPlan):  # ADR-074: the requested or retained ducking slot of the target
            expected_ducking = (
                operation.setting
                if isinstance(operation, SetTrackDucking)
                else next((t.setting for t in self.before.ducking.tracks if t.target_track_id == target), None)
                if self.before.ducking
                else None
            )
            planned = None if self.plan.target_ducking is None else self.plan.target_ducking.setting
            if planned != expected_ducking:
                raise ValueError("PreparedCorrection plan does not preserve the target's ducking")
        if isinstance(self.plan, DawCorrectionPlan):
            self.plan.validate_against(self.before)

    @property
    def action(self) -> Action:
        return self.decision.outcome.action

    @property
    def execution_id(self) -> ExecutionId:
        return self.plan.execution_id

    @property
    def candidate_revision(self) -> Revision:
        if isinstance(self.plan, DawCorrectionPlan):
            return self.plan.candidate_revision
        return self.plan.candidate.revision


@dataclass(frozen=True)
class AssessedCorrection(PreparedCorrection):
    receipt: ExecutionReceipt
    candidate_state: ProjectState
    assessment: VerificationAssessment
    verification: VerificationResult

    def __post_init__(self) -> None:
        super().__post_init__()
        for name, cls in (
            ("receipt", ExecutionReceipt),
            ("candidate_state", ProjectState),
            ("assessment", VerificationAssessment),
            ("verification", VerificationResult),
        ):
            require_instance(getattr(self, name), cls, f"AssessedCorrection.{name}")
        if self.assessment.before is None or self.assessment.initial is None:
            raise ValueError("AssessedCorrection requires before and initial evidence")
        if self.assessment.assessed.state != self.candidate_state or self.assessment.before.state != self.before:
            raise ValueError("AssessedCorrection assessment differs from its candidate or before state")
        if (
            self.receipt.execution_id,
            self.receipt.action_id,
            self.receipt.project_id,
            self.receipt.before_revision,
            self.receipt.candidate_revision,
        ) != (
            self.execution_id,
            self.action.action_id,
            self.before.project_id,
            self.before.revision,
            self.candidate_revision,
        ):
            raise ValueError("AssessedCorrection receipt differs from its prepared correction")

    @property
    def bundles(self) -> tuple[StateEvidence, ...]:
        return (self.assessment.assessed, self.assessment.before, self.assessment.initial)
