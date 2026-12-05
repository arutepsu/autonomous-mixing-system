"""Verification criteria and result records (named validation records until step M5)."""

from dataclasses import dataclass
from enum import Enum

from autonomous_mixing.core.records.identifiers import (
    ConditionId,
    CriteriaId,
    ObservationId,
    VerificationResultId,
    VersionRef,
)
from autonomous_mixing.core.records.invariants import require_instance, require_text, require_tuple_of
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar


@dataclass(frozen=True)
class MetricSelector:
    """Exact metric version and analysis scope; no implicit unit conversion or compatibility inference."""

    metric: VersionRef
    scope: AnalysisScope

    def __post_init__(self) -> None:
        require_instance(self.metric, VersionRef, "MetricSelector.metric")
        require_instance(self.scope, AnalysisScope, "MetricSelector.scope")


class ComparisonOperator(Enum):
    LT = "lt"
    LE = "le"
    GT = "gt"
    GE = "ge"


class ImprovementDirection(Enum):
    LOWER = "lower"
    HIGHER = "higher"


class BaselineReference(Enum):
    ATTEMPT = "attempt"
    INITIAL = "initial"


def _require_condition_fields(condition_id: ConditionId, selector: MetricSelector, owner: str) -> None:
    require_instance(condition_id, ConditionId, f"{owner}.condition_id")
    require_instance(selector, MetricSelector, f"{owner}.selector")


@dataclass(frozen=True)
class TargetCondition:
    condition_id: ConditionId
    selector: MetricSelector
    operator: ComparisonOperator
    threshold: MeasuredScalar

    def __post_init__(self) -> None:
        _require_condition_fields(self.condition_id, self.selector, "TargetCondition")
        require_instance(self.operator, ComparisonOperator, "TargetCondition.operator")
        require_instance(self.threshold, MeasuredScalar, "TargetCondition.threshold")


@dataclass(frozen=True)
class ImprovementCondition:
    """Minimum absolute change, in the metric's stated unit, relative to the pre-attempt state (not a percentage)."""

    condition_id: ConditionId
    selector: MetricSelector
    direction: ImprovementDirection
    minimum_delta: MeasuredScalar

    def __post_init__(self) -> None:
        _require_condition_fields(self.condition_id, self.selector, "ImprovementCondition")
        require_instance(self.direction, ImprovementDirection, "ImprovementCondition.direction")
        require_instance(self.minimum_delta, MeasuredScalar, "ImprovementCondition.minimum_delta")
        if self.minimum_delta.value <= 0:
            raise ValueError("ImprovementCondition.minimum_delta must be strictly positive")


@dataclass(frozen=True)
class AbsoluteGuard:
    condition_id: ConditionId
    selector: MetricSelector
    operator: ComparisonOperator
    threshold: MeasuredScalar

    def __post_init__(self) -> None:
        _require_condition_fields(self.condition_id, self.selector, "AbsoluteGuard")
        require_instance(self.operator, ComparisonOperator, "AbsoluteGuard.operator")
        require_instance(self.threshold, MeasuredScalar, "AbsoluteGuard.threshold")


@dataclass(frozen=True)
class DeltaGuard:
    """Bounds the magnitude of change from the named baseline."""

    condition_id: ConditionId
    selector: MetricSelector
    baseline: BaselineReference
    maximum_absolute_delta: MeasuredScalar

    def __post_init__(self) -> None:
        _require_condition_fields(self.condition_id, self.selector, "DeltaGuard")
        require_instance(self.baseline, BaselineReference, "DeltaGuard.baseline")
        require_instance(self.maximum_absolute_delta, MeasuredScalar, "DeltaGuard.maximum_absolute_delta")
        if self.maximum_absolute_delta.value < 0:
            raise ValueError("DeltaGuard.maximum_absolute_delta must be non-negative")


@dataclass(frozen=True)
class AcceptanceCriteria:
    """A versioned criteria definition. Guards may be empty here; configuration may require them later."""

    criteria_id: CriteriaId
    version: str
    targets: tuple[TargetCondition, ...]
    improvements: tuple[ImprovementCondition, ...]
    guards: tuple[AbsoluteGuard | DeltaGuard, ...]

    def __post_init__(self) -> None:
        require_instance(self.criteria_id, CriteriaId, "AcceptanceCriteria.criteria_id")
        require_text(self.version, "AcceptanceCriteria.version")
        require_tuple_of(self.targets, TargetCondition, "AcceptanceCriteria.targets", nonempty=True, distinct=False)
        require_tuple_of(
            self.improvements, ImprovementCondition, "AcceptanceCriteria.improvements", nonempty=True, distinct=False
        )
        if not isinstance(self.guards, tuple):
            raise ValueError(f"AcceptanceCriteria.guards must be a tuple, got {type(self.guards).__name__}")
        for guard in self.guards:
            require_instance(guard, (AbsoluteGuard, DeltaGuard), "AcceptanceCriteria.guards element")
        seen: set[ConditionId] = set()
        for condition in (*self.targets, *self.improvements, *self.guards):
            if condition.condition_id in seen:
                raise ValueError(f"duplicate condition ID in criteria: {condition.condition_id}")
            seen.add(condition.condition_id)


@dataclass(frozen=True)
class ExploratoryCriteria(AcceptanceCriteria):
    """Guard-only criteria: this type declares a run whose trials are verified technically, not musically (ADR-052).

    The fields are those of ``AcceptanceCriteria``; targets and improvements are explicitly empty and at least one
    technical guard is required. Passing guards permit technical retention of a candidate and say nothing about the mix.
    """

    def __post_init__(self) -> None:
        require_instance(self.criteria_id, CriteriaId, "ExploratoryCriteria.criteria_id")
        require_text(self.version, "ExploratoryCriteria.version")
        for name in ("targets", "improvements"):
            if getattr(self, name) != ():
                raise ValueError(f"ExploratoryCriteria.{name} must be empty: exploratory criteria are guard-only")
        require_tuple_of(self.guards, object, "ExploratoryCriteria.guards", nonempty=True, distinct=False)
        for guard in self.guards:
            require_instance(guard, (AbsoluteGuard, DeltaGuard), "ExploratoryCriteria.guards element")
        ids = [guard.condition_id for guard in self.guards]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate condition ID in exploratory criteria")


@dataclass(frozen=True)
class ExploratoryFeedbackCriteria(ExploratoryCriteria):
    """Explicit opt-in to technically retained feedback rounds, bounded by the existing run budgets.

    No fields are added to existing criteria. The distinct stored tag preserves the mode across restart;
    technical retention never establishes musical improvement or a reference-level target.
    """


class AssessmentMode(Enum):
    INITIAL = "initial"
    ATTEMPT = "attempt"


class CheckStatus(Enum):
    PASS = "pass"
    FAIL = "fail"
    UNAVAILABLE = "unavailable"
    NOT_APPLICABLE = "not_applicable"  # intentionally outside the assessment mode, not missing evidence


class Verdict(Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"


class TargetStatus(Enum):
    SATISFIED = "satisfied"
    UNMET = "unmet"
    UNKNOWN = "unknown"
    NOT_CONFIGURED = "not_configured"  # ADR-052: exploratory criteria have no target, neither satisfied nor unmet


@dataclass(frozen=True)
class CheckResult:
    condition_id: ConditionId
    status: CheckStatus
    explanation: str
    evidence_ids: tuple[ObservationId, ...]

    def __post_init__(self) -> None:
        require_instance(self.condition_id, ConditionId, "CheckResult.condition_id")
        require_instance(self.status, CheckStatus, "CheckResult.status")
        require_text(self.explanation, "CheckResult.explanation")
        require_tuple_of(self.evidence_ids, ObservationId, "CheckResult.evidence_ids", nonempty=False, distinct=True)
        if self.status in (CheckStatus.PASS, CheckStatus.FAIL) and not self.evidence_ids:
            raise ValueError(f"CheckResult {self.condition_id} with status {self.status.name} requires evidence")


@dataclass(frozen=True)
class VerificationResult:
    """A recorded validation outcome. The verdict is supplied, not computed here.

    Construction rejects only combinations that are contradictory without the criteria. Whether
    a FAIL check is consistent with ACCEPTED depends on its category (target, improvement or
    guard) and is checked by ``validate_verification_references``.
    """

    validation_result_id: VerificationResultId
    criteria_id: CriteriaId
    criteria_version: str
    mode: AssessmentMode
    checks: tuple[CheckResult, ...]
    verdict: Verdict
    target_status: TargetStatus

    def __post_init__(self) -> None:
        require_instance(self.validation_result_id, VerificationResultId, "VerificationResult.validation_result_id")
        require_instance(self.criteria_id, CriteriaId, "VerificationResult.criteria_id")
        require_text(self.criteria_version, "VerificationResult.criteria_version")
        require_instance(self.mode, AssessmentMode, "VerificationResult.mode")
        require_tuple_of(self.checks, CheckResult, "VerificationResult.checks", nonempty=True, distinct=False)
        ids = [check.condition_id for check in self.checks]
        if len(set(ids)) != len(ids):
            raise ValueError("VerificationResult.checks must have unique condition IDs")
        require_instance(self.verdict, Verdict, "VerificationResult.verdict")
        require_instance(self.target_status, TargetStatus, "VerificationResult.target_status")

        if self.verdict is Verdict.ACCEPTED:
            statuses = {check.status for check in self.checks}
            if self.target_status is TargetStatus.UNKNOWN:
                raise ValueError("ACCEPTED result cannot have UNKNOWN target status")
            if CheckStatus.UNAVAILABLE in statuses:
                raise ValueError("ACCEPTED result cannot contain UNAVAILABLE checks")
            if self.mode is AssessmentMode.INITIAL:
                if self.target_status not in (TargetStatus.SATISFIED, TargetStatus.NOT_CONFIGURED):
                    raise ValueError("ACCEPTED INITIAL assessment requires SATISFIED target status")
                # Every INITIAL check is a passing target/absolute guard or NOT_APPLICABLE, whatever its category.
                if CheckStatus.FAIL in statuses:
                    raise ValueError("ACCEPTED INITIAL assessment cannot contain FAIL checks")
