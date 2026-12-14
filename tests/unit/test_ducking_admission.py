"""Ducking admission, capabilities, objective refusal and loss-free state derivation (D1 step 2; ADR-074, Proposed).

Covers: the Action union accepts ``SetTrackDucking``; ``admit_action`` admits exactly the permitted target/control pair
within inclusive depth bounds on an offline state; only target protection blocks (owner decision 2026-12-13: a
protected control is only read); the objective route and native DAW admission refuse ducking; the capability view
offers ducking only with renderer support; offline preflight refuses ducking without a rendering rule and, until
step 3 implements rendering, refuses every ducking operation or retained ducking state; candidate derivation and the
reference check keep, set or clear exactly the target slot and detect any silent loss.
"""

from dataclasses import replace

import pytest
from test_execution_preflight import _request
from test_processing_state import _derive, _render_step, _state
from test_run_recording_contracts import CAPABILITIES

from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.admission.admission import admit_action
from autonomous_mixing.core.admission.capabilities import build_action_capability_view
from autonomous_mixing.core.admission.preflight import preflight_execution
from autonomous_mixing.core.loop.references import _validate_candidate_gain_change
from autonomous_mixing.core.records.admission import (
    ActionAdmissionRequest,
    AdmissionRejectionCode,
    AdmittedAction,
    PreflightCode,
    PreflightRejected,
    RejectedAction,
)
from autonomous_mixing.core.records.ducking import (
    AvailableTrackDucking,
    DuckingDepthBounds,
    DuckingDetector,
    DuckingProfile,
    DuckingSetting,
    ProjectDuckingState,
    SetTrackDucking,
    TrackDuckingPermission,
    TrackDuckingState,
)
from autonomous_mixing.core.records.identifiers import TrackId
from autonomous_mixing.core.records.mix import DuckingRule

T1, T2, T3 = TrackId("t1"), TrackId("t2"), TrackId("t3")
PROFILE = DuckingProfile(
    "ducking-profile@1", DuckingDetector.TRAILING_RMS_GATE_ONE_POLE_V1, 120.0, 1.0, 0.025, 0.005, 0.1, -34.3
)
BOUNDS = DuckingDepthBounds(0.0, 6.0)
RULE = DuckingRule.CONTROL_GATE_BELL_MIX_AFTER_EQ_BEFORE_GAIN


def ducking(state, *slots):
    return replace(
        state,
        ducking=ProjectDuckingState(
            state.project_id, state.revision, tuple(TrackDuckingState(t, DuckingSetting(c, d)) for t, c, d in slots)
        ),
    )


def request(depth=3.0, target=T2, control=T1, permission=(T2, T1)):
    r = _request()
    old = r.decision.outcome.action
    action = replace(old, operation=SetTrackDucking(target, control, depth))
    return replace(
        r,
        decision=replace(r.decision, outcome=replace(r.decision.outcome, action=action)),
        policy=replace(r.policy, ducking_permissions=(TrackDuckingPermission(*permission, PROFILE, BOUNDS),)),
        processing_spec=replace(r.processing_spec, ducking_rule=RULE),
    )


def admit(r, situation=None):
    return admit_action(ActionAdmissionRequest(situation or r.decision_request, r.decision, r.policy))


def protect(r, *tracks):
    return replace(
        r.decision_request, context=replace(r.decision_request.context, protected_track_ids=frozenset(tracks))
    )


# --- records of step 2 ------------------------------------------------------------------------------------------------


def test_action_accepts_ducking_and_round_trips():
    action = request().decision.outcome.action
    assert isinstance(action.operation, SetTrackDucking)
    assert decode(loads(dumps(encode(action)))) == action


def test_policy_holds_at_most_one_ducking_permission_per_target():
    r = request()
    twice = (TrackDuckingPermission(T2, T1, PROFILE, BOUNDS), TrackDuckingPermission(T2, T3, PROFILE, BOUNDS))
    with pytest.raises(ValueError):
        replace(r.policy, ducking_permissions=twice)
    with pytest.raises(ValueError):
        replace(r.policy, ducking_permissions=(TrackDuckingPermission(T2, T1, PROFILE, BOUNDS), "x"))


# --- admission --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("depth", [0.0, 0.000001, 3.0, 6.0])
def test_permitted_pair_within_inclusive_bounds_is_admitted(depth):
    assert isinstance(admit(request(depth)), AdmittedAction)


@pytest.mark.parametrize(
    ("r", "code"),
    [
        (lambda: request(6.000001), AdmissionRejectionCode.OUT_OF_BOUNDS),
        (lambda: request(control=T3), AdmissionRejectionCode.NO_DUCKING_PERMISSION),
        (lambda: request(target=T1, control=T2), AdmissionRejectionCode.NO_DUCKING_PERMISSION),
        (lambda: replace(request(), policy=replace(request().policy, ducking_permissions=())),
         AdmissionRejectionCode.NO_DUCKING_PERMISSION),
    ],
)  # fmt: skip
def test_wrong_pair_missing_permission_or_out_of_bounds_is_rejected(r, code):
    result = admit(r())
    assert isinstance(result, RejectedAction) and result.code is code


def test_only_target_protection_blocks_a_protected_control_is_only_read():
    r = request()
    blocked = admit(r, protect(r, T2))
    assert isinstance(blocked, RejectedAction) and blocked.code is AdmissionRejectionCode.PROTECTED_TRACK
    assert isinstance(admit(r, protect(r, T1)), AdmittedAction)


def test_control_must_be_a_known_track():
    r = request(control=TrackId("unknown"), permission=(T2, TrackId("unknown")))
    result = admit(r)
    assert isinstance(result, RejectedAction) and result.code is AdmissionRejectionCode.INVALID_REFERENCES


def test_gain_and_eq_permissions_do_not_grant_ducking():
    r = request()
    assert r.policy.gain_permissions  # the fixture grants gain on the target
    result = admit(replace(r, policy=replace(r.policy, ducking_permissions=())))
    assert result.code is AdmissionRejectionCode.NO_DUCKING_PERMISSION


# --- capability view --------------------------------------------------------------------------------------------------


def view(r, renderer, situation=None):
    s = situation or r.decision_request
    return build_action_capability_view(
        state=s.state, scope=s.scope, context=s.context, policy=r.policy, renderer=renderer
    )


def test_capabilities_offer_ducking_only_with_renderer_support_and_exact_intersection():
    r = request()
    assert view(r, CAPABILITIES).ducking_actions == ()
    supported = replace(CAPABILITIES, ducking=DuckingDepthBounds(1.0, 12.0))
    assert view(r, supported).ducking_actions == (AvailableTrackDucking(T2, T1, PROFILE, DuckingDepthBounds(1.0, 6.0)),)
    disjoint = replace(CAPABILITIES, ducking=DuckingDepthBounds(7.0, 12.0))
    assert view(r, disjoint).ducking_actions == ()


def test_capabilities_omit_a_protected_target_but_not_a_protected_control():
    r = request()
    supported = replace(CAPABILITIES, ducking=BOUNDS)
    assert view(r, supported, protect(r, T2)).ducking_actions == ()
    assert len(view(r, supported, protect(r, T1)).ducking_actions) == 1


def test_capability_view_round_trips_and_refuses_targets_outside_scope():
    r = request()
    v = view(r, replace(CAPABILITIES, ducking=BOUNDS))
    assert decode(loads(dumps(encode(v)))) == v
    with pytest.raises(ValueError):
        replace(v, ducking_actions=(AvailableTrackDucking(TrackId("outside"), T1, PROFILE, BOUNDS),))
    with pytest.raises(ValueError):
        replace(v, ducking_actions=v.ducking_actions * 2)


def test_permission_tracks_must_be_known_to_the_snapshot():
    r = request(permission=(TrackId("unknown"), T1))
    with pytest.raises(ValueError):
        view(r, replace(CAPABILITIES, ducking=BOUNDS))


# --- preflight --------------------------------------------------------------------------------------------------------


def test_preflight_refuses_a_ducking_operation_without_rule():
    # Step 2 also refused it with the rule, until rendering existed; step 3 renders it (test_ducking_rendering.py).
    r = request()
    no_rule = preflight_execution(replace(r, processing_spec=replace(r.processing_spec, ducking_rule=None)))
    assert isinstance(no_rule, PreflightRejected) and no_rule.code is PreflightCode.UNSUPPORTED_DUCKING_STATE


def test_preflight_refuses_a_gain_action_on_a_state_that_retains_ducking():
    r = _request()
    state = ducking(r.decision_request.state, (T2, T1, 3.0))
    retained = replace(r, decision_request=replace(r.decision_request, state=state))
    result = preflight_execution(retained)
    assert isinstance(result, PreflightRejected) and result.code is PreflightCode.UNSUPPORTED_DUCKING_STATE


# --- derivation and reference check -----------------------------------------------------------------------------------


@pytest.mark.parametrize("depth", [0.0, 2.0, 5.0])
def test_ducking_derivation_sets_or_clears_only_the_target_slot(depth):
    before = ducking(_state(), (T2, T1, 3.0))
    receipt, old = _render_step(before, -1.0, 2)
    action = replace(old, operation=SetTrackDucking(T2, T1, depth))
    candidate = _derive(before, receipt, action)
    assert candidate.processing.track_gains == before.processing.track_gains
    if depth:
        assert candidate.ducking.tracks == (TrackDuckingState(T2, DuckingSetting(T1, depth)),)
        assert candidate.ducking.revision == candidate.revision
    else:
        assert candidate.ducking is None
    _validate_candidate_gain_change(before, candidate, action)
    with pytest.raises(ValueError):
        _validate_candidate_gain_change(before, ducking(candidate, (T2, T1, 4.5)), action)


def test_ducking_derivation_adds_a_slot_to_a_state_without_ducking():
    before = _state()
    receipt, old = _render_step(before, -1.0, 2)
    candidate = _derive(before, receipt, replace(old, operation=SetTrackDucking(T2, T1, 4.0)))
    assert candidate.ducking.tracks == (TrackDuckingState(T2, DuckingSetting(T1, 4.0)),)


def test_gain_derivation_keeps_ducking_and_reference_check_detects_its_loss():
    before = ducking(_state(), (T2, T1, 3.0))
    receipt, action = _render_step(before, -4.0, 2)
    candidate = _derive(before, receipt, action)
    assert candidate.ducking.tracks == before.ducking.tracks
    assert candidate.ducking.revision == candidate.revision
    _validate_candidate_gain_change(before, candidate, action)
    with pytest.raises(ValueError):
        _validate_candidate_gain_change(before, replace(candidate, ducking=None), action)


# --- objective route --------------------------------------------------------------------------------------------------


def test_objective_gain_direction_is_not_reused_for_ducking():
    from test_objective_proposals import evidence_for, objective_decision, objective_situation

    from autonomous_mixing.core.admission.decision_gate import assess_decision
    from autonomous_mixing.core.records.decision_gate import ObjectiveGateCode, ObjectiveNotEstablished

    s = objective_situation()
    response = objective_decision(s)
    d = response.decision
    target = d.outcome.action.operation.track_id
    control = next(t.track_id for t in s.state.snapshot.tracks if t.track_id != target)
    action = replace(d.outcome.action, operation=SetTrackDucking(target, control, 3.0))
    response = replace(response, decision=replace(d, outcome=replace(d.outcome, action=action)))
    result = assess_decision(s, response, (evidence_for(s),))
    assert isinstance(result, ObjectiveNotEstablished)
    assert result.code is ObjectiveGateCode.UNSUPPORTED_OPERATION


def test_native_daw_admission_refuses_ducking():
    from test_daw_coordinator import DAW_STATE

    r = request()
    state = replace(r.decision_request.state, daw=replace(DAW_STATE.daw, revision=r.decision_request.state.revision))
    result = admit(r, replace(r.decision_request, state=state))
    assert isinstance(result, RejectedAction) and result.code is AdmissionRejectionCode.UNSUPPORTED_OPERATION
