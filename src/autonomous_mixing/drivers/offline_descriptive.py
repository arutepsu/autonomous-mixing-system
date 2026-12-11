"""Shared descriptive-only diagnosis for the owned offline runtimes (extracted unchanged from E2f's offline owner).

It reports every problem family as unavailable with no method and no candidates. It is not a detector, not an
all-clear and not configurable; the coordinator's descriptive-binding check refuses anything else.
"""

from autonomous_mixing.core.ports.coordinator_runtime import validate_diagnosis_response
from autonomous_mixing.core.records.diagnosis import (
    DiagnosisCoverage,
    DiagnosisCoverageStatus,
    DiagnosisReport,
    ProblemFamily,
)
from autonomous_mixing.core.records.identifiers import DiagnosisCoverageId
from autonomous_mixing.core.records.results import Success


class DescriptiveDiagnosis:
    """Explicit absence of configured methods, not a detector or an all-clear."""

    def __init__(self, identities):
        self.identities = identities

    def diagnose(self, request):
        report = DiagnosisReport(
            request.state.project_id,
            request.state.revision,
            tuple(
                DiagnosisCoverage(
                    DiagnosisCoverageId(self.identities.next_token()),
                    family,
                    request.scope,
                    DiagnosisCoverageStatus.UNAVAILABLE,
                    None,
                    "No fault-diagnosis method is configured in this descriptive offline run. Measurements may inform exploration; this is not an all-clear.",
                )
                for family in ProblemFamily
            ),
            (),
        )
        validate_diagnosis_response(request, report)
        return Success(report)
