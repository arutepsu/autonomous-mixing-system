"""Producer-approved measured objectives and the recorded evidence that one is unmet (ADR-046, Proposed).

An approved objective lets a decision maker propose an objective-driven engineering action without a diagnosed
problem. It is never a diagnosis candidate, a masking claim or evidence of perceptual improvement: it names one
pre-declared target condition, exactly as configured, on exactly one track, and the direction the producer approved.
``declared_by`` (identity and time) is a recorded declaration, not authenticated proof of who approved or when.

The direction is a limited assumption used only to refuse proposals that point the wrong way: lowering a track's gain
lowers that track's measured level under simple linear multiplication of the analysed signal, which a DAW export
with processing or automation need not follow. Fresh exports and verification decide the actual result.
"""

from dataclasses import dataclass
from enum import Enum

from autonomous_mixing.core.records.context import AssertionSource
from autonomous_mixing.core.records.identifiers import ConditionId, RunId, TrackId, VersionRef
from autonomous_mixing.core.records.invariants import require_instance, require_text, require_tuple_of
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar
from autonomous_mixing.core.records.project import ProjectSnapshot
from autonomous_mixing.core.records.verification import (
    AcceptanceCriteria,
    CheckResult,
    ComparisonOperator,
    TargetCondition,
    VerificationResult,
)
from autonomous_mixing.core.records.verification_assessment import VerificationAssessment


class ObjectiveDirection(Enum):
    LOWER = "lower"
    HIGHER = "higher"


_DIRECTION = {
    ComparisonOperator.LE: ObjectiveDirection.LOWER,
    ComparisonOperator.LT: ObjectiveDirection.LOWER,
    ComparisonOperator.GE: ObjectiveDirection.HIGHER,
    ComparisonOperator.GT: ObjectiveDirection.HIGHER,
}


@dataclass(frozen=True)
class ApprovedObjective:
    """One producer-approved target condition, bound to its exact configured values and one track."""

    condition_id: ConditionId
    track_id: TrackId
    direction: ObjectiveDirection
    metric: VersionRef
    scope: AnalysisScope
    operator: ComparisonOperator
    threshold: MeasuredScalar
    statement: str
    declared_by: AssertionSource

    def __post_init__(self) -> None:
        require_instance(self.condition_id, ConditionId, "ApprovedObjective.condition_id")
        require_instance(self.track_id, TrackId, "ApprovedObjective.track_id")
        require_instance(self.direction, ObjectiveDirection, "ApprovedObjective.direction")
        require_instance(self.metric, VersionRef, "ApprovedObjective.metric")
        require_instance(self.scope, AnalysisScope, "ApprovedObjective.scope")
        require_instance(self.operator, ComparisonOperator, "ApprovedObjective.operator")
        require_instance(self.threshold, MeasuredScalar, "ApprovedObjective.threshold")
        require_text(self.statement, "ApprovedObjective.statement")
        require_instance(self.declared_by, AssertionSource, "ApprovedObjective.declared_by")
        if len(self.scope.track_ids) != 1:
            raise ValueError("ApprovedObjective.scope must name exactly one track")
        if self.scope.track_ids != (self.track_id,):
            raise ValueError(f"ApprovedObjective.scope names another track than {self.track_id}")
        if _DIRECTION.get(self.operator) is not self.direction:
            raise ValueError(
                f"ApprovedObjective.direction {self.direction.value} contradicts the operator {self.operator.value}"
            )

    def approves(self, target: TargetCondition) -> bool:
        """True if ``target`` is exactly the condition this approval names, value for value."""
        return (
            target.condition_id == self.condition_id
            and target.selector.metric == self.metric
            and target.selector.scope == self.scope
            and target.operator is self.operator
            and target.threshold == self.threshold
        )


def validate_objective_approvals(
    approvals: tuple[ApprovedObjective, ...], criteria: AcceptanceCriteria, snapshot: ProjectSnapshot
) -> None:
    """Every approval names a distinct target of ``criteria`` exactly and a track of ``snapshot``."""
    require_tuple_of(approvals, ApprovedObjective, "objective approvals", nonempty=False, distinct=False)
    require_instance(criteria, AcceptanceCriteria, "criteria")
    require_instance(snapshot, ProjectSnapshot, "snapshot")
    seen: set[ConditionId] = set()
    targets = {t.condition_id: t for t in criteria.targets}
    for approval in approvals:
        if approval.condition_id in seen:
            raise ValueError(f"duplicate objective approval for {approval.condition_id}")
        seen.add(approval.condition_id)
        target = targets.get(approval.condition_id)
        if target is None or not approval.approves(target):
            raise ValueError(
                f"objective approval {approval.condition_id} does not equal a target condition of criteria "
                f"{criteria.criteria_id}@{criteria.version} exactly"
            )
        snapshot.require_known_tracks((approval.track_id,), "objective approval track")


@dataclass(frozen=True)
class ObjectiveEvidence:
    """One approval and the recorded assessment of the current state with its own result, or neither (unassessed).

    The loop supplies only a pair whose result it reproduced from the assessment. Binding the assessment to the
    decision's exact state, criteria and observations is the gate's check, not this record's.
    """

    approval: ApprovedObjective
    assessment: VerificationAssessment | None
    result: VerificationResult | None

    def __post_init__(self) -> None:
        require_instance(self.approval, ApprovedObjective, "ObjectiveEvidence.approval")
        if (self.assessment is None) != (self.result is None):
            raise ValueError("ObjectiveEvidence needs both an assessment and its result, or neither")
        if self.assessment is None:
            return
        require_instance(self.assessment, VerificationAssessment, "ObjectiveEvidence.assessment")
        require_instance(self.result, VerificationResult, "ObjectiveEvidence.result")
        if self.result.validation_result_id != self.assessment.result_id:
            raise ValueError("ObjectiveEvidence.result is not the result of its assessment")
        criteria = self.assessment.criteria
        if (self.result.criteria_id, self.result.criteria_version) != (criteria.criteria_id, criteria.version):
            raise ValueError("ObjectiveEvidence.result names other criteria than its assessment")
        if self.result.mode is not self.assessment.mode:
            raise ValueError("ObjectiveEvidence.result has another mode than its assessment")
        if not any(c.condition_id == self.approval.condition_id for c in self.result.checks):
            raise ValueError("ObjectiveEvidence.result has no check of the approved objective")

    @property
    def check(self) -> CheckResult | None:
        if self.result is None:
            return None
        return next(c for c in self.result.checks if c.condition_id == self.approval.condition_id)


class ObjectiveEvidenceContradiction(ValueError):
    """Recorded objective evidence contradicts itself: an integrity failure, not missing evidence."""


@dataclass(frozen=True)
class ObjectiveApprovalSet:
    """The run's approvals, recorded once at its start so a continuation or restart reloads exactly these."""

    run_id: RunId
    approvals: tuple[ApprovedObjective, ...]

    def __post_init__(self) -> None:
        require_instance(self.run_id, RunId, "ObjectiveApprovalSet.run_id")
        require_tuple_of(self.approvals, ApprovedObjective, "ObjectiveApprovalSet.approvals", nonempty=True,
                         distinct=True)  # fmt: skip
