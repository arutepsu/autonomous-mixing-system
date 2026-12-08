"""Frozen EQ interface context derived from an existing stored RunRequest; no new stored flag.

The declared EQ processing rule selects this study interface, independently of action availability. Thus a matched
gain-only arm can use the same packet/prompt family while exposing an empty EQ action list. Permissions and renderer
capabilities still decide which actions exist. No reference data, filesystem access or transport belongs here.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.admission import ActionAdmissionPolicy
from autonomous_mixing.core.records.capabilities import RendererCapabilities
from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.masking_measurement import P1_PARTIAL_METRICS
from autonomous_mixing.core.records.mix import ProcessingSpec
from autonomous_mixing.core.records.verification import ExploratoryFeedbackCriteria


@dataclass(frozen=True)
class EqInterfaceContext:
    policy: ActionAdmissionPolicy
    renderer: RendererCapabilities
    criteria: ExploratoryFeedbackCriteria
    processing: ProcessingSpec

    def __post_init__(self):
        require_instance(self.policy, ActionAdmissionPolicy, "EQ policy")
        require_instance(self.renderer, RendererCapabilities, "EQ renderer")
        require_instance(self.criteria, ExploratoryFeedbackCriteria, "EQ feedback criteria")
        require_instance(self.processing, ProcessingSpec, "EQ processing specification")
        if self.processing.eq_rule is None:
            raise ValueError("EQ interface requires a stored EQ processing rule")

    def validate(self, situation, coverage=None):
        if situation.state.daw is not None:
            raise ValueError("native DAW EQ interface is not supported")
        if situation.criteria != self.criteria or situation.state.project_id != self.policy.project_id:
            raise ValueError("EQ interface criteria or project differ from the frozen request")
        caps = situation.capabilities
        if (caps.policy_reference, caps.renderer_reference) != (self.policy.reference, self.renderer.reference):
            raise ValueError("EQ interface capability references differ from the frozen request")
        if coverage is not None and coverage.partial_report is not None:
            raise ValueError("EQ interface cannot combine with partial completion reporting in this increment")


def eq_interface_of(request: RunRequest) -> EqInterfaceContext | None:
    """Recover the interface choice only from stored request records, before constructing collaborators."""
    require_instance(request, RunRequest, "run request")
    if request.processing_spec.eq_rule is None:
        if request.initial_state.equalization is not None or (
            request.renderer_capabilities.bell_eq is not None and request.policy.eq_permissions
        ):
            raise ValueError("EQ interface requires a stored EQ processing rule")
        return None
    if request.daw_session is not None:
        raise ValueError("native DAW EQ interface is not supported")
    partial = {metric for metric, _ in P1_PARTIAL_METRICS}
    if any(d.selector.metric in partial for d in request.analysis_definitions):
        raise ValueError("EQ interface cannot combine with partial completion reporting in this increment")
    return EqInterfaceContext(
        request.policy, request.renderer_capabilities, request.configuration.criteria, request.processing_spec
    )
