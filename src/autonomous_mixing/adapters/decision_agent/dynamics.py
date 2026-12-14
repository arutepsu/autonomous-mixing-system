"""Provider-facing interface identity for one run-bound ducking pair."""

from dataclasses import dataclass

from autonomous_mixing.core.records.admission import ActionAdmissionPolicy
from autonomous_mixing.core.records.capabilities import RendererCapabilities
from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.ducking import AvailableTrackDucking, DuckingDepthBounds
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.mix import DuckingRule
from autonomous_mixing.core.records.verification import ExploratoryFeedbackCriteria, ProblemFeedbackCriteria

DYNAMICS_PACKET = VersionRef("autonomous_mixing.decision_packet", "12")
DYNAMICS_PROMPT = VersionRef("autonomous_mixing.claude_dynamics_prompt", "2")
DYNAMICS_RESPONSE = VersionRef("autonomous_mixing.decision_dynamics_response", "1")


@dataclass(frozen=True)
class DynamicsInterface:
    policy: ActionAdmissionPolicy
    renderer: RendererCapabilities
    criteria: ExploratoryFeedbackCriteria
    rule: DuckingRule

    def __post_init__(self):
        if (
            len(self.policy.ducking_permissions) != 1
            or self.policy.gain_permissions
            or self.policy.eq_permissions
            or self.renderer.gain_bounds is not None
            or self.renderer.bell_eq is not None
            or self.renderer.ducking is None
            or not isinstance(self.criteria, (ExploratoryFeedbackCriteria, ProblemFeedbackCriteria))
            or self.rule is not DuckingRule.CONTROL_GATE_BELL_MIX_AFTER_EQ_BEFORE_GAIN
        ):
            raise ValueError("the dynamics interface requires one offline ducking pair and no gain or EQ controls")

    def validate_state(self, state):
        """Retained slots must use the same single pair as the frozen run permission."""
        if state.ducking is not None:
            (pair,) = self.policy.ducking_permissions
            tracks = state.ducking.tracks
            if len(tracks) != 1 or (tracks[0].target_track_id, tracks[0].setting.control_track_id) != (
                pair.target_track_id,
                pair.control_track_id,
            ):
                raise ValueError("retained dynamics state differs from the frozen single pair")

    def validate(self, situation):
        self.validate_state(situation.state)
        if situation.state.daw is not None or situation.criteria != self.criteria or situation.diagnosis.candidates:
            raise ValueError("dynamics requires an offline descriptive feedback situation")
        caps = situation.capabilities
        if (
            situation.state.project_id != self.policy.project_id
            or (caps.policy_reference, caps.renderer_reference) != (self.policy.reference, self.renderer.reference)
            or caps.gain_actions
            or caps.eq_actions
        ):
            raise ValueError("dynamics capability references differ from the frozen request")
        (pair,) = self.policy.ducking_permissions
        renderer = self.renderer.ducking
        low = max(pair.bounds.minimum_db, renderer.minimum_db)
        high = min(pair.bounds.maximum_db, renderer.maximum_db)
        allowed = (
            low <= high
            and pair.target_track_id not in situation.context.protected_track_ids
            and pair.target_track_id in situation.scope.track_ids
        )
        expected = (
            (
                AvailableTrackDucking(
                    pair.target_track_id, pair.control_track_id, pair.profile, DuckingDepthBounds(low, high)
                ),
            )
            if allowed
            else ()
        )
        if caps.ducking_actions != expected:
            raise ValueError("dynamics capabilities differ from the frozen pair, profile or bounds")


def dynamics_interface_of(request: RunRequest) -> DynamicsInterface | None:
    if request.processing_spec.ducking_rule is None:
        if request.policy.ducking_permissions or request.renderer_capabilities.ducking or request.initial_state.ducking:
            raise ValueError("ducking state and permissions require an explicit processing rule")
        return None
    if request.daw_session is not None or request.initial_state.daw is not None:
        raise ValueError("D1 dynamics interface requires an offline ducking-only configuration")
    if request.processing_spec.eq_rule is not None:
        return None  # The explicitly declared mixed interface is recovered by eq_interface_of.
    if isinstance(request.configuration.criteria, ProblemFeedbackCriteria):
        raise ValueError("problem verification uses the explicit EQ/mixed interface, not historical dynamics-only")
    context = DynamicsInterface(
        request.policy,
        request.renderer_capabilities,
        request.configuration.criteria,
        request.processing_spec.ducking_rule,
    )
    context.validate_state(request.initial_state)
    return context
