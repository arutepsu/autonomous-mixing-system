"""Controller-owned interpretations, never shared musical truth or calibrated fault labels."""

from dataclasses import dataclass
from enum import Enum

from autonomous_mixing.core.records.diagnosis import ProblemFamily
from autonomous_mixing.core.records.identifiers import ContextId, ObservationId, ProjectId, Revision
from autonomous_mixing.core.records.invariants import require_instance, require_text, require_tuple_of
from autonomous_mixing.core.records.observation import AnalysisScope


class AssessmentStatus(Enum):
    HYPOTHESIS = "controller_hypothesis"
    INSUFFICIENT = "insufficient_evidence"
    NO_HYPOTHESIS = "no_supported_hypothesis"
    NOT_ASSESSED = "not_assessed"


class ActionBasis(Enum):
    EXPLORATORY = "exploratory"
    HYPOTHESIS = "addresses_controller_hypotheses"
    NONE = "no_action"


@dataclass(frozen=True)
class ControllerAssessment:
    assessment_id: str
    family: ProblemFamily
    scope: AnalysisScope
    status: AssessmentStatus
    evidence_ids: tuple[ObservationId, ...]
    context_fact_ids: tuple[str, ...]
    interpretation: str
    uncertainty: str

    def __post_init__(self):
        for value in (self.assessment_id, self.interpretation, self.uncertainty):
            require_text(value, "assessment text")
        require_instance(self.family, ProblemFamily, "assessment family")
        require_instance(self.scope, AnalysisScope, "assessment scope")
        require_instance(self.status, AssessmentStatus, "assessment status")
        require_tuple_of(self.evidence_ids, ObservationId, "assessment evidence", nonempty=False, distinct=True)
        require_tuple_of(self.context_fact_ids, str, "assessment context", nonempty=False, distinct=True)
        if self.status is AssessmentStatus.HYPOTHESIS and not self.evidence_ids:
            raise ValueError("a controller hypothesis must cite signal observations")


@dataclass(frozen=True)
class ControllerAssessmentSet:
    project_id: ProjectId
    revision: Revision
    context_id: ContextId
    context_version: str
    entries: tuple[ControllerAssessment, ...]
    action_basis: ActionBasis
    addressed_assessment_ids: tuple[str, ...]
    explanation: str

    def __post_init__(self):
        for value, kind in (
            (self.project_id, ProjectId),
            (self.revision, Revision),
            (self.context_id, ContextId),
            (self.action_basis, ActionBasis),
        ):
            require_instance(value, kind, "assessment binding")
        require_text(self.context_version, "assessment context version")
        require_text(self.explanation, "assessment collection explanation")
        require_tuple_of(self.entries, ControllerAssessment, "controller assessments", nonempty=False, distinct=True)
        require_tuple_of(self.addressed_assessment_ids, str, "addressed assessments", nonempty=False, distinct=True)
        by_id = {a.assessment_id: a for a in self.entries}
        if len(by_id) != len(self.entries) or not set(self.addressed_assessment_ids) <= by_id.keys():
            raise ValueError("duplicate or unknown controller assessment reference")
        if self.action_basis is ActionBasis.HYPOTHESIS:
            if not self.addressed_assessment_ids or any(
                by_id[i].status is not AssessmentStatus.HYPOTHESIS for i in self.addressed_assessment_ids
            ):
                raise ValueError("diagnosed-action claims need explicit controller-hypothesis references")
        elif self.addressed_assessment_ids:
            raise ValueError("exploration/no-action must not claim diagnosed correction")
