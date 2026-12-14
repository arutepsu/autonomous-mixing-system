"""Explicit gain-action admission (ADR-018)."""

from autonomous_mixing.core.ports.decision import validate_gated_decision_response
from autonomous_mixing.core.records.admission import (
    ActionAdmissionPolicy,
    ActionAdmissionRequest,
    AdmissionRejectionCode,
    AdmissionResult,
    AdmittedAction,
    RejectedAction,
    TrackGainPermission,
)
from autonomous_mixing.core.records.decision import ACTION_PROPOSALS, DecisionResponse
from autonomous_mixing.core.records.ducking import SetTrackDucking
from autonomous_mixing.core.records.equalization import SetTrackBellEq
from autonomous_mixing.core.records.identifiers import TrackId
from autonomous_mixing.core.records.invariants import require_instance


def _gain_permission_for(policy: ActionAdmissionPolicy, track_id: TrackId) -> TrackGainPermission | None:
    for permission in policy.gain_permissions:
        if permission.track_id == track_id:
            return permission
    return None


def admit_action(request: ActionAdmissionRequest) -> AdmissionResult:
    """Admit or reject a decision's proposed action. Checks run in a fixed order; the first failure wins.

    1. decision references and controller (via ``validate_gated_decision_response``: admission runs after the
    mandatory gate, which assessed any objective approval), 2. policy project,
    3. a proposal outcome (diagnosis- or objective-driven), 4. producer protection, 5. an explicit gain permission, 6. inclusive bounds.
    """
    require_instance(request, ActionAdmissionRequest, "request")
    decision, decision_request, policy = request.decision, request.decision_request, request.policy

    def reject(code: AdmissionRejectionCode, explanation: str) -> RejectedAction:
        return RejectedAction(decision.decision_id, code, explanation)

    try:
        validate_gated_decision_response(decision_request, DecisionResponse(decision))
    except ValueError as error:  # expected reference failures only; other exceptions propagate
        return reject(AdmissionRejectionCode.INVALID_REFERENCES, f"decision references are invalid: {error}")

    snapshot_project = decision_request.state.snapshot.project_id
    if policy.project_id != snapshot_project:
        return reject(
            AdmissionRejectionCode.POLICY_PROJECT_MISMATCH,
            f"policy {policy.reference.name}@{policy.reference.version} is for project {policy.project_id}, "
            f"not {snapshot_project}",
        )

    if not isinstance(decision.outcome, ACTION_PROPOSALS):
        return reject(AdmissionRejectionCode.NOT_AN_ACTION, "the decision does not propose an action")
    action = decision.outcome.action
    operation = action.operation

    if isinstance(operation, SetTrackDucking):
        return _admit_ducking(request, operation, reject)

    target = operation.track_id
    if target in decision_request.context.protected_track_ids:
        return reject(AdmissionRejectionCode.PROTECTED_TRACK, f"track {target} is protected by the producer context")

    if isinstance(operation, SetTrackBellEq):
        if decision_request.state.daw is not None:
            return reject(AdmissionRejectionCode.UNSUPPORTED_OPERATION, "native DAW EQ is not supported")
        permission = next((p for p in policy.eq_permissions if p.track_id == target), None)
        if permission is None:
            return reject(AdmissionRejectionCode.NO_EQ_PERMISSION, f"policy grants no EQ permission for track {target}")
        if not permission.bounds.contains(operation):
            return reject(AdmissionRejectionCode.OUT_OF_BOUNDS, "bell parameters lie outside the permitted ranges")
        return AdmittedAction(action, policy.reference)

    permission = _gain_permission_for(policy, target)
    if permission is None:
        return reject(AdmissionRejectionCode.NO_GAIN_PERMISSION, f"policy grants no gain permission for track {target}")

    if not permission.minimum_db <= operation.value_db <= permission.maximum_db:
        return reject(
            AdmissionRejectionCode.OUT_OF_BOUNDS,
            f"requested gain {operation.value_db} dB for track {target} is outside the permitted range "
            f"[{permission.minimum_db}, {permission.maximum_db}] dB",
        )

    return AdmittedAction(action, policy.reference)


def _admit_ducking(request: ActionAdmissionRequest, operation: SetTrackDucking, reject) -> AdmissionResult:
    """ADR-074: only target protection blocks (a protected control is only read; owner decision 2026-12-13); offline
    states only; exactly the permitted target/control pair; inclusive depth bounds. Zero depth (clear) is admitted
    like any in-bounds value; whether it changes anything is decided by the loop, not here."""
    state, policy = request.decision_request.state, request.policy
    target = operation.target_track_id
    if target in request.decision_request.context.protected_track_ids:
        return reject(AdmissionRejectionCode.PROTECTED_TRACK, f"track {target} is protected by the producer context")
    if state.daw is not None:
        return reject(AdmissionRejectionCode.UNSUPPORTED_OPERATION, "native DAW ducking is not supported")
    if state.ducking is not None and state.ducking.target_track_ids - {target}:
        # D1: one ducking pair per state (owner decision 2026-12-13)
        return reject(AdmissionRejectionCode.UNSUPPORTED_OPERATION, "D1 allows one ducking pair per state")
    permission = next((p for p in policy.ducking_permissions if p.target_track_id == target), None)
    if permission is None or permission.control_track_id != operation.control_track_id:
        return reject(
            AdmissionRejectionCode.NO_DUCKING_PERMISSION,
            f"policy grants no ducking of track {target} by track {operation.control_track_id}",
        )
    if not permission.bounds.contains(operation):
        return reject(
            AdmissionRejectionCode.OUT_OF_BOUNDS,
            f"requested ducking depth {operation.depth_db} dB is outside the permitted range "
            f"[{permission.bounds.minimum_db}, {permission.bounds.maximum_db}] dB",
        )
    return AdmittedAction(request.decision.outcome.action, policy.reference)
