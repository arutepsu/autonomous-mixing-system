"""Read-only linear RMS calculation reports, not actions, measured checks or acceptance results (C1)."""

from dataclasses import dataclass
from enum import Enum

from autonomous_mixing.core.records.identifiers import ConditionId, ObservationId, ProjectId, Revision, VersionRef
from autonomous_mixing.core.records.invariants import (
    require_finite,
    require_finite_result,
    require_instance,
    require_text,
    require_tuple_of,
)
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar
from autonomous_mixing.core.records.verification import ComparisonOperator

OBJECTIVE_GAIN_ALGORITHM = VersionRef("objective.linear_rms_gain", "1")


class ObjectiveGainStatus(Enum):
    COMPUTED = "computed"
    TARGET_MET = "target_met"
    UNAVAILABLE = "unavailable"
    UNSUPPORTED = "unsupported"


class ObjectiveGainReason(Enum):
    OBJECTIVE_COUNT = "objective_count"
    UNSUPPORTED_NATIVE = "unsupported_native"
    UNSUPPORTED_EQ = "unsupported_eq"
    UNSUPPORTED_PROCESSING = "unsupported_processing"
    UNSUPPORTED_OBJECTIVE = "unsupported_objective"
    UNSUPPORTED_SOURCE = "unsupported_source"
    UNSUPPORTED_WINDOW = "unsupported_window"
    UNASSESSED = "unassessed"
    MEASUREMENT_MISSING = "measurement_missing"
    MEASUREMENT_AMBIGUOUS = "measurement_ambiguous"
    SETTINGS_MISMATCH = "settings_mismatch"
    INVALID_SOURCE = "invalid_source"
    SUBJECT_MISMATCH = "subject_mismatch"
    SOURCE_METADATA_MISMATCH = "source_metadata_mismatch"
    RESULT_UNAVAILABLE = "result_unavailable"
    UNIT_MISMATCH = "unit_mismatch"
    CURRENT_GAIN_MISSING = "current_gain_missing"
    GAIN_CONTROL_MISSING = "gain_control_missing"
    UNREPRESENTABLE = "unrepresentable"
    OUTSIDE_BOUNDS = "outside_bounds"
    ABSOLUTE_GUARD_CONFLICT = "absolute_guard_conflict"
    CENTRAL_BOUNDARY_MISS = "central_boundary_miss"


class ProjectedConditionStatus(Enum):
    SATISFIED = "satisfied_predicted"
    VIOLATED = "violated_predicted"
    NOT_PROJECTED = "not_projected"


def _algorithm(value):
    require_instance(value, VersionRef, "calculation algorithm")
    if value != OBJECTIVE_GAIN_ALGORITHM:
        raise ValueError("unsupported objective calculation algorithm")


def _optional_number(value, name):
    if value is not None:
        require_finite(value, name)


@dataclass(frozen=True)
class ObjectiveGainInputs:
    project_id: ProjectId
    revision: Revision
    objective_id: ConditionId
    metric: VersionRef
    scope: AnalysisScope
    evidence_ids: tuple[ObservationId, ...]
    current_gain_db: float
    current_rms_dbfs: float
    target_rms_dbfs: float
    operator: ComparisonOperator
    target_met: bool
    minimum_gain_db: float | None
    maximum_gain_db: float | None

    def __post_init__(self):
        for value, cls, name in (
            (self.project_id, ProjectId, "project"),
            (self.revision, Revision, "revision"),
            (self.objective_id, ConditionId, "objective"),
            (self.metric, VersionRef, "metric"),
            (self.scope, AnalysisScope, "scope"),
            (self.operator, ComparisonOperator, "operator"),
        ):
            require_instance(value, cls, name)
        if (
            self.metric != VersionRef("audio.sample_rms_dbfs", "1")
            or len(self.scope.track_ids) != 1
            or self.scope.frequency_range is not None
        ):
            raise ValueError("calculation inputs need one full-band RMS subject")
        if self.operator not in (ComparisonOperator.LE, ComparisonOperator.GE):
            raise ValueError("calculation inputs need an inclusive target")
        require_tuple_of(self.evidence_ids, ObservationId, "calculation evidence", nonempty=True, distinct=True)
        for name in ("current_gain_db", "current_rms_dbfs", "target_rms_dbfs"):
            require_finite(getattr(self, name), name)
        met = (
            self.current_rms_dbfs <= self.target_rms_dbfs
            if self.operator is ComparisonOperator.LE
            else self.current_rms_dbfs >= self.target_rms_dbfs
        )
        if type(self.target_met) is not bool or self.target_met != met:
            raise ValueError("target_met contradicts the supplied RMS comparison")
        for name in ("minimum_gain_db", "maximum_gain_db"):
            _optional_number(getattr(self, name), name)
        if (self.minimum_gain_db is None) != (self.maximum_gain_db is None):
            raise ValueError("both available bounds or neither are required")
        if self.minimum_gain_db is not None and self.minimum_gain_db > self.maximum_gain_db:
            raise ValueError("calculation gain bounds are reversed")


@dataclass(frozen=True)
class ProjectedObjectiveCondition:
    condition_id: ConditionId
    status: ProjectedConditionStatus
    predicted: MeasuredScalar | None
    threshold: MeasuredScalar | None
    reason: str

    def __post_init__(self):
        require_instance(self.condition_id, ConditionId, "projected condition")
        require_instance(self.status, ProjectedConditionStatus, "projection status")
        require_text(self.reason, "projection reason")
        if self.status is ProjectedConditionStatus.NOT_PROJECTED:
            if self.predicted is not None or self.threshold is not None:
                raise ValueError("unprojected conditions carry no predicted scalar or threshold")
        else:
            require_instance(self.predicted, MeasuredScalar, "predicted scalar")
            require_instance(self.threshold, MeasuredScalar, "projected threshold")
            if self.predicted.unit != self.threshold.unit:
                raise ValueError("projected operands have different units")


@dataclass(frozen=True)
class ObjectiveGainProjection:
    algorithm: VersionRef
    status: ObjectiveGainStatus
    reason: ObjectiveGainReason | None
    inputs: ObjectiveGainInputs | None
    candidate_gain_db: float | None
    predicted_rms_dbfs: float | None
    within_gain_bounds: bool | None
    conditions: tuple[ProjectedObjectiveCondition, ...]

    def __post_init__(self):
        _algorithm(self.algorithm)
        require_instance(self.status, ObjectiveGainStatus, "projection result status")
        if self.inputs is not None:
            require_instance(self.inputs, ObjectiveGainInputs, "projection inputs")
        _optional_number(self.candidate_gain_db, "candidate gain")
        _optional_number(self.predicted_rms_dbfs, "predicted RMS")
        require_tuple_of(
            self.conditions, ProjectedObjectiveCondition, "projected conditions", nonempty=False, distinct=False
        )
        ids = [c.condition_id for c in self.conditions]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate projected condition IDs")
        if self.status is ObjectiveGainStatus.COMPUTED:
            if (
                self.reason is not None
                or self.inputs is None
                or self.candidate_gain_db is None
                or self.predicted_rms_dbfs is None
                or type(self.within_gain_bounds) is not bool
                or not self.conditions
            ):
                raise ValueError("computed projection needs inputs, candidate, RMS, bounds and conditions")
            expected = require_finite_result(
                lambda: self.inputs.current_rms_dbfs + (self.candidate_gain_db - self.inputs.current_gain_db),
                "predicted RMS",
            )
            if self.predicted_rms_dbfs != expected:
                raise ValueError("predicted RMS contradicts the supplied gain change")
            bounded = (
                self.inputs.minimum_gain_db is not None
                and self.inputs.minimum_gain_db <= self.candidate_gain_db <= self.inputs.maximum_gain_db
            )
            if self.within_gain_bounds != bounded:
                raise ValueError("bounds flag contradicts the supplied gain bounds")
        elif self.status in (ObjectiveGainStatus.UNAVAILABLE, ObjectiveGainStatus.UNSUPPORTED):
            require_instance(self.reason, ObjectiveGainReason, "projection failure reason")
            if self.predicted_rms_dbfs is not None or self.within_gain_bounds is not None or self.conditions:
                raise ValueError("unavailable projection must not pretend to contain projected checks")
        else:
            raise ValueError("target_met is a calculation status, not a candidate projection")


@dataclass(frozen=True)
class ObjectiveGainCalculation:
    algorithm: VersionRef
    status: ObjectiveGainStatus
    reason: ObjectiveGainReason | None
    inputs: ObjectiveGainInputs | None
    offered_gain_db: float | None
    projection: ObjectiveGainProjection | None

    def __post_init__(self):
        _algorithm(self.algorithm)
        require_instance(self.status, ObjectiveGainStatus, "calculation status")
        if self.inputs is not None:
            require_instance(self.inputs, ObjectiveGainInputs, "calculation inputs")
        _optional_number(self.offered_gain_db, "offered gain")
        if self.projection is not None:
            require_instance(self.projection, ObjectiveGainProjection, "central projection")
            if self.projection.inputs != self.inputs:
                raise ValueError("central projection belongs to different inputs")
        if self.status is ObjectiveGainStatus.COMPUTED:
            if (
                self.reason is not None
                or self.inputs is None
                or self.offered_gain_db is None
                or self.projection is None
                or self.projection.status is not ObjectiveGainStatus.COMPUTED
                or not self.projection.within_gain_bounds
                or self.offered_gain_db != self.projection.candidate_gain_db
                or self.inputs.target_met
            ):
                raise ValueError("computed calculation needs one finite, bounded offered central candidate")
            central = require_finite_result(
                lambda: self.inputs.current_gain_db + (self.inputs.target_rms_dbfs - self.inputs.current_rms_dbfs),
                "central gain",
            )
            if self.offered_gain_db != central:
                raise ValueError("offered gain is not the central linear RMS calculation")
        elif self.status is ObjectiveGainStatus.TARGET_MET:
            if (
                self.reason is not None
                or self.inputs is None
                or not self.inputs.target_met
                or self.offered_gain_db is not None
                or self.projection is not None
            ):
                raise ValueError("met target has inputs but offers no gain or projection")
        else:
            require_instance(self.reason, ObjectiveGainReason, "calculation failure reason")
            if self.offered_gain_db is not None:
                raise ValueError("unavailable or unsupported calculation cannot offer a gain")
            if self.status is ObjectiveGainStatus.UNSUPPORTED and (
                self.inputs is not None or self.projection is not None
            ):
                raise ValueError("unsupported calculation has no supported numeric inputs")
