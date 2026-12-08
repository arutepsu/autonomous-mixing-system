"""E2c: synthetic offline EQ execution, never musical evaluation or a provider call."""

from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf
from test_execution_preflight import _request
from test_gain_mix_processor import _build, _expected
from test_processing_state import _derive, _render_step, _state
from test_run_recording_contracts import CAPABILITIES

from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.adapters.rendering.dsp import apply_absolute_gain, apply_bell_eq
from autonomous_mixing.core.admission.admission import admit_action
from autonomous_mixing.core.admission.capabilities import build_action_capability_view
from autonomous_mixing.core.admission.preflight import preflight_execution
from autonomous_mixing.core.loop.references import _validate_candidate_gain_change
from autonomous_mixing.core.records.admission import (
    ActionAdmissionRequest,
    AdmittedAction,
    MetadataReady,
    PreflightRejected,
    RejectedAction,
)
from autonomous_mixing.core.records.equalization import (
    AvailableTrackEq,
    BellEqBounds,
    BellEqSetting,
    ProjectEqState,
    SetTrackBellEq,
    TrackEqPermission,
    TrackEqState,
)
from autonomous_mixing.core.records.identifiers import TrackId
from autonomous_mixing.core.records.mix import EqRule

RULE = EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN
BOUNDS = BellEqBounds(40.0, 12000.0, -6.0, 6.0, 0.5, 6.0)
SETTING = BellEqSetting(1000.0, 3.0, 1.0)
OTHER = BellEqSetting(300.0, -2.0, 2.0)


def eq_state(state, *tracks):
    return replace(
        state,
        equalization=ProjectEqState(
            state.project_id, state.revision, tuple(TrackEqState(TrackId(t), s) for t, s in tracks)
        ),
    )


def request(gain=3.0, frequency=1000.0, q=1.0):
    r = _request()
    old = r.decision.outcome.action
    action = replace(old, operation=SetTrackBellEq(old.operation.track_id, frequency, gain, q))
    return replace(
        r,
        decision=replace(r.decision, outcome=replace(r.decision.outcome, action=action)),
        policy=replace(r.policy, eq_permissions=(TrackEqPermission(action.operation.track_id, BOUNDS),)),
        processing_spec=replace(r.processing_spec, eq_rule=RULE),
    )


def test_action_accepts_eq_without_coercing_it_to_gain():
    r = request()
    assert isinstance(r.decision.outcome.action.operation, SetTrackBellEq)
    assert decode(encode(r.decision.outcome.action)) == r.decision.outcome.action


@pytest.mark.parametrize("gain", [-6.0, -0.000001, 0.0, 0.000001, 6.0])
def test_eq_admission_and_preflight_preserve_existing_gain(gain):
    r = request(gain)
    admitted = admit_action(ActionAdmissionRequest(r.decision_request, r.decision, r.policy))
    assert isinstance(admitted, AdmittedAction)
    ready = preflight_execution(r)
    assert isinstance(ready, MetadataReady)
    assert ready.plan.requested_gain_db == -2.0
    assert ready.plan.target_eq == (None if gain == 0 else BellEqSetting(1000.0, gain, 1.0))


@pytest.mark.parametrize(
    "changes",
    [dict(gain=6.0001), dict(gain=-6.0001), dict(frequency=39.0), dict(frequency=12001.0), dict(q=0.49), dict(q=6.01)],
)
def test_eq_permission_bounds_are_enforced(changes):
    r = request(**changes)
    assert isinstance(admit_action(ActionAdmissionRequest(r.decision_request, r.decision, r.policy)), RejectedAction)


def test_missing_eq_permission_and_protected_track_are_refused():
    r = request()
    assert isinstance(
        admit_action(ActionAdmissionRequest(r.decision_request, r.decision, replace(r.policy, eq_permissions=()))),
        RejectedAction,
    )
    situation = replace(
        r.decision_request, context=replace(r.decision_request.context, protected_track_ids=frozenset({TrackId("t2")}))
    )
    assert isinstance(admit_action(ActionAdmissionRequest(situation, r.decision, r.policy)), RejectedAction)


def test_eq_preflight_needs_rule_and_valid_nyquist():
    r = request()
    assert isinstance(
        preflight_execution(replace(r, processing_spec=replace(r.processing_spec, eq_rule=None))), PreflightRejected
    )
    r = request(frequency=24000.0)
    r = replace(
        r,
        policy=replace(
            r.policy, eq_permissions=(TrackEqPermission(TrackId("t2"), replace(BOUNDS, maximum_hz=24000.0)),)
        ),
    )
    assert isinstance(preflight_execution(r), PreflightRejected)


def test_gain_preflight_keeps_eq_and_requires_renderable_other_slots():
    r = _request()
    state = eq_state(r.decision_request.state, ("t2", SETTING), ("t1", OTHER))
    r = replace(
        r,
        decision_request=replace(r.decision_request, state=state),
        processing_spec=replace(r.processing_spec, eq_rule=RULE),
    )
    ready = preflight_execution(r)
    assert isinstance(ready, MetadataReady) and ready.plan.target_eq == SETTING
    assert isinstance(
        preflight_execution(replace(r, processing_spec=replace(r.processing_spec, eq_rule=None))), PreflightRejected
    )


def test_eq_capabilities_are_exact_intersections_and_respect_protection():
    r = request()
    renderer = replace(CAPABILITIES, bell_eq=replace(BOUNDS, minimum_hz=100.0, maximum_q=3.0))
    view = build_action_capability_view(
        state=r.decision_request.state,
        scope=r.decision_request.scope,
        context=r.decision_request.context,
        policy=r.policy,
        renderer=renderer,
    )
    assert view.eq_actions == (AvailableTrackEq(TrackId("t2"), replace(BOUNDS, minimum_hz=100.0, maximum_q=3.0)),)
    no_overlap = replace(renderer, bell_eq=replace(BOUNDS, minimum_hz=13000.0, maximum_hz=16000.0))
    assert not build_action_capability_view(
        state=r.decision_request.state,
        scope=r.decision_request.scope,
        context=r.decision_request.context,
        policy=r.policy,
        renderer=no_overlap,
    ).eq_actions


@pytest.mark.parametrize("gain", [-3.0, 0.0, 4.0])
def test_eq_render_matches_single_kernel_then_gain_without_changing_sources(tmp_path, gain):
    s = _build(tmp_path)
    before = {p: p.read_bytes() for p in s.source.glob("*.wav")}
    plan = replace(
        s.plan,
        target_eq=None if gain == 0 else BellEqSetting(1000.0, gain, 1.0),
        processing_spec=replace(s.plan.processing_spec, eq_rule=RULE),
    )
    result = s.processor().process(plan)
    actual, _ = sf.read(s.directory / "target.wav", dtype="float64", always_2d=True)
    expected = apply_absolute_gain(
        apply_bell_eq(s.samples["a-t2"], centre_frequency_hz=1000.0, gain_db=gain, q=1.0, sample_rate_hz=48000),
        plan.requested_gain_db,
    )
    np.testing.assert_array_equal(actual, expected)
    mix, _ = sf.read(s.directory / "mix.wav", dtype="float64", always_2d=True)
    np.testing.assert_array_equal(mix, (s.samples["a-t1"] + expected) + s.samples["a-t3"])
    assert before == {p: p.read_bytes() for p in before}
    if gain:
        assert result.evidence[0].processor.name == "autonomous_mixing.gain_eq_mix_processor"
    else:
        np.testing.assert_array_equal(actual, _expected(s)[0])


@pytest.mark.parametrize("gain", [0.0, -4.0, 2.0])
def test_eq_derivation_replaces_or_clears_slot_preserving_gains_and_other_eq(gain):
    before = eq_state(_state(), ("t1", OTHER), ("t2", SETTING))
    receipt, old = _render_step(before, -1.0, 2)
    action = replace(old, operation=SetTrackBellEq(TrackId("t2"), 500.0, gain, 2.0))
    candidate = _derive(before, receipt, action)
    assert candidate.processing.track_gains == before.processing.track_gains
    expected = {"t1": OTHER}
    if gain:
        expected["t2"] = BellEqSetting(500.0, gain, 2.0)
    assert {str(t.track_id): t.setting for t in candidate.equalization.tracks} == expected
    assert candidate.equalization.revision == candidate.revision
    _validate_candidate_gain_change(before, candidate, action)
    forged = eq_state(candidate, ("t1", SETTING))
    with pytest.raises(ValueError):
        _validate_candidate_gain_change(before, forged, action)


def test_gain_derivation_preserves_complete_eq_and_reference_check_refuses_loss():
    before = eq_state(_state(), ("t1", OTHER), ("t2", SETTING))
    receipt, action = _render_step(before, -4.0, 2)
    candidate = _derive(before, receipt, action)
    assert candidate.equalization.tracks == before.equalization.tracks
    _validate_candidate_gain_change(before, candidate, action)
    with pytest.raises(ValueError):
        _validate_candidate_gain_change(before, replace(candidate, equalization=None), action)
