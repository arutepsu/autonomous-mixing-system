"""Frozen EQ interface context derived from an existing stored RunRequest; no new stored flag.

The declared EQ processing rule selects this study interface, independently of action availability. Thus a matched
gain-only arm can use the same packet/prompt family while exposing an empty EQ action list. Permissions and renderer
capabilities still decide which actions exist. No reference data, filesystem access or transport belongs here.
"""

from dataclasses import dataclass, replace

from autonomous_mixing.adapters.decision_agent.dynamics import DynamicsInterface
from autonomous_mixing.core.records.admission import ActionAdmissionPolicy
from autonomous_mixing.core.records.capabilities import RendererCapabilities
from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.masking_measurement import P1_PARTIAL_METRICS
from autonomous_mixing.core.records.mix import ProcessingSpec
from autonomous_mixing.core.records.verification import (
    BoundProblemFeedbackCriteria,
    ExploratoryFeedbackCriteria,
    ProblemFeedbackCriteria,
)

MIXED_PACKET = VersionRef("autonomous_mixing.decision_packet", "13")
MIXED_PROMPT = VersionRef("autonomous_mixing.claude_mixing_prompt", "1")
MIXED_RESPONSE = VersionRef("autonomous_mixing.decision_mixing_response", "1")
CONTEXT_PACKET = VersionRef("autonomous_mixing.decision_packet", "14")
CONTEXT_PROMPT = VersionRef("autonomous_mixing.claude_mixing_prompt", "2")
CONTEXT_RESPONSE = VersionRef("autonomous_mixing.decision_mixing_response", "2")


@dataclass(frozen=True)
class EqInterfaceContext:
    policy: ActionAdmissionPolicy
    renderer: RendererCapabilities
    criteria: ExploratoryFeedbackCriteria | ProblemFeedbackCriteria
    processing: ProcessingSpec

    def __post_init__(self):
        require_instance(self.policy, ActionAdmissionPolicy, "EQ policy")
        require_instance(self.renderer, RendererCapabilities, "EQ renderer")
        require_instance(
            self.criteria,
            (BoundProblemFeedbackCriteria, ExploratoryFeedbackCriteria, ProblemFeedbackCriteria),
            "EQ feedback criteria",
        )
        require_instance(self.processing, ProcessingSpec, "EQ processing specification")
        if isinstance(self.criteria, ProblemFeedbackCriteria) and not isinstance(self, ProblemInterfaceContext):
            raise ValueError("problem criteria require their explicit versioned problem interface")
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


@dataclass(frozen=True)
class MixedInterfaceContext(EqInterfaceContext):
    """Existing gain/EQ interface plus one frozen ducking pair and public producer context."""

    def __post_init__(self):
        super().__post_init__()
        self.ducking_context  # validate the independently scoped ducking declaration

    @property
    def ducking_context(self):
        return DynamicsInterface(
            replace(self.policy, gain_permissions=(), eq_permissions=()),
            replace(self.renderer, gain_bounds=None, bell_eq=None),
            self.criteria,
            self.processing.ducking_rule,
        )

    def validate(self, situation, coverage=None):
        super().validate(situation, coverage)
        # Compose the existing ducking validation on its part of the shared capability view.
        scoped = replace(situation, capabilities=replace(situation.capabilities, gain_actions=(), eq_actions=()))
        self.ducking_context.validate(scoped)


@dataclass(frozen=True)
class ContextualInterfaceContext(MixedInterfaceContext):
    """Typed optional context, controller assessments and truthful fixed-control evidence."""


PROBLEM_PACKET = VersionRef("autonomous_mixing.decision_packet", "16")
PROBLEM_PROMPT = VersionRef("autonomous_mixing.claude_problem_prompt", "2")
PROBLEM_RESPONSE = VersionRef("autonomous_mixing.decision_problem_response", "2")


@dataclass(frozen=True)
class ProblemInterfaceContext(EqInterfaceContext):
    """Existing gain/bell feedback with explicit target verification and optional fixed-control ducking."""

    def __post_init__(self):
        super().__post_init__()
        require_instance(self.criteria, BoundProblemFeedbackCriteria, "target-bound problem verification v2 criteria")
        if self.processing.ducking_rule is not None:
            self.ducking_context

    @property
    def ducking_context(self):
        return DynamicsInterface(
            replace(self.policy, gain_permissions=(), eq_permissions=()),
            replace(self.renderer, gain_bounds=None, bell_eq=None),
            self.criteria,
            self.processing.ducking_rule,
        )

    def validate(self, situation, coverage=None):
        super().validate(situation, coverage)
        if self.processing.ducking_rule is not None:
            self.ducking_context.validate(
                replace(situation, capabilities=replace(situation.capabilities, gain_actions=(), eq_actions=()))
            )
        elif situation.capabilities.ducking_actions or situation.state.ducking is not None:
            raise ValueError("problem ducking needs an explicit processing rule")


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
    if isinstance(request.configuration.criteria, ProblemFeedbackCriteria):
        result = ProblemInterfaceContext(
            request.policy, request.renderer_capabilities, request.configuration.criteria, request.processing_spec
        )
        if request.processing_spec.ducking_rule is not None:
            result.ducking_context.validate_state(request.initial_state)
        return result
    contextual = request.configuration.context.structured is not None or any(
        d.analyzer == VersionRef("autonomous_mixing.file_processing_control_analyzer", "1")
        for d in request.analysis_definitions
    )
    if contextual and request.processing_spec.ducking_rule is None:
        raise ValueError("the new contextual interface currently requires the shared mixed-tool declaration")
    interface = (
        ContextualInterfaceContext
        if contextual
        else MixedInterfaceContext
        if request.processing_spec.ducking_rule is not None
        else EqInterfaceContext
    )
    result = interface(
        request.policy, request.renderer_capabilities, request.configuration.criteria, request.processing_spec
    )
    if isinstance(result, MixedInterfaceContext):
        result.ducking_context.validate_state(request.initial_state)
    return result
