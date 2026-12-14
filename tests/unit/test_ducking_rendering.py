"""Offline ducking rendering (D1 step 3; ADR-074, Proposed): plan record, preflight, processor, one-pair rule.

Render order in the target: fixed input -> static bell (if any) -> ducking -> absolute gain. The control signal is
always the control track's fixed input baseline, verified like every other input; the profile comes only from the
policy permission. D1 allows one ducking pair per state (owner decision 2026-12-13). Synthetic numbers only.
"""

from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf
from test_ducking_admission import BOUNDS, PROFILE, RULE, T1, T2, T3, admit, ducking, request
from test_execution_preflight import _request
from test_gain_mix_processor import _build

from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.rendering.dsp import apply_absolute_gain, apply_bell_eq
from autonomous_mixing.adapters.rendering.ducking import duck_band
from autonomous_mixing.core.admission.preflight import preflight_execution
from autonomous_mixing.core.records.admission import (
    AdmissionRejectionCode,
    MetadataReady,
    PreflightCode,
    PreflightRejected,
    RejectedAction,
)
from autonomous_mixing.core.records.coordinator_progress import PreparedCorrection
from autonomous_mixing.core.records.ducking import DuckingSetting, TrackDuckingPermission
from autonomous_mixing.core.records.equalization import BellEqSetting
from autonomous_mixing.core.records.identifiers import AttemptId, DecisionCallId
from autonomous_mixing.core.records.mix import EqRule
from autonomous_mixing.core.records.rendering import RenderDucking

LOW_PROFILE = replace(PROFILE, threshold_dbfs=-60.0)  # the gate opens on the tiny synthetic control


def fixed_input(state, track):
    return next(g.input_artifact for g in state.processing.track_gains if g.track_id == track)


# --- plan record ------------------------------------------------------------------------------------------------------


def test_render_ducking_exposes_its_setting_and_round_trips():
    r = _request()
    control = fixed_input(r.decision_request.state, T1)
    item = RenderDucking(PROFILE, control, 3.0)
    assert item.setting == DuckingSetting(T1, 3.0)
    assert decode(loads(dumps(encode(item)))) == item


@pytest.mark.parametrize("depth", [0.0, -1.0, float("nan")])
def test_render_ducking_is_a_positive_cut(depth):
    control = fixed_input(_request().decision_request.state, T1)
    with pytest.raises(ValueError):
        RenderDucking(PROFILE, control, depth)


def ready_plan(r):
    result = preflight_execution(r)
    assert isinstance(result, MetadataReady), result
    return result.plan


def test_plan_refuses_self_control_wrong_geometry_and_missing_rule():
    r = request()
    plan = ready_plan(r)
    target_fixed = plan.fixed_target_input
    with pytest.raises(ValueError):
        replace(plan, target_ducking=replace(plan.target_ducking, control_input=target_fixed))
    with pytest.raises(ValueError):
        replace(
            plan,
            target_ducking=replace(
                plan.target_ducking, control_input=replace(plan.target_ducking.control_input, frame_count=7)
            ),
        )
    with pytest.raises(ValueError):
        replace(plan, processing_spec=replace(plan.processing_spec, ducking_rule=None))


# --- preflight --------------------------------------------------------------------------------------------------------


def test_preflight_binds_profile_depth_and_the_controls_fixed_input():
    r = request(4.5)
    plan = ready_plan(r)
    state = r.decision_request.state
    assert plan.target_ducking == RenderDucking(PROFILE, fixed_input(state, T1), 4.5)
    assert plan.target_track_id == T2
    assert plan.requested_gain_db == next(g.gain_db for g in state.processing.track_gains if g.track_id == T2)
    assert decode(loads(dumps(encode(plan)))) == plan


def test_a_cleared_slot_renders_without_ducking():
    r = request(0.0)
    r = replace(r, decision_request=replace(r.decision_request, state=ducking(r.decision_request.state, (T2, T1, 3.0))))
    assert ready_plan(r).target_ducking is None


def with_retained(r, depth=3.0):
    return replace(
        r,
        decision_request=replace(r.decision_request, state=ducking(r.decision_request.state, (T2, T1, depth))),
        policy=replace(r.policy, ducking_permissions=(TrackDuckingPermission(T2, T1, PROFILE, BOUNDS),)),
        processing_spec=replace(r.processing_spec, ducking_rule=RULE),
    )


def test_a_gain_action_keeps_the_targets_retained_ducking():
    plan = ready_plan(with_retained(_request(), 2.5))
    assert plan.target_ducking == RenderDucking(PROFILE, plan.target_ducking.control_input, 2.5)
    assert plan.target_ducking.control_input.source_track_ids == (T1,)


def test_a_gain_action_on_the_control_track_renders_no_ducking():
    r = with_retained(_request())
    old = r.decision.outcome.action
    action = replace(old, operation=replace(old.operation, track_id=T1))
    r = replace(
        r,
        decision=replace(r.decision, outcome=replace(r.decision.outcome, action=action)),
        policy=replace(r.policy, gain_permissions=(*r.policy.gain_permissions, replace(r.policy.gain_permissions[0], track_id=T1))),
        candidate=replace(r.candidate, target_artifact_id=replace(r.candidate.target_artifact_id, value="c3-t1")),
    )  # fmt: skip
    plan = ready_plan(r)  # the Bass keeps its rendered ducking; the Kick itself is never ducked
    assert plan.target_track_id == T1 and plan.target_ducking is None


def test_an_eq_action_keeps_the_ducking_after_the_bell():
    from test_eq_execution import BOUNDS as EQ_BOUNDS
    from test_eq_execution import RULE as EQ_RULE

    from autonomous_mixing.core.records.equalization import SetTrackBellEq, TrackEqPermission

    r = with_retained(_request())
    old = r.decision.outcome.action
    action = replace(old, operation=SetTrackBellEq(T2, 1000.0, 3.0, 1.0))
    r = replace(
        r,
        decision=replace(r.decision, outcome=replace(r.decision.outcome, action=action)),
        policy=replace(r.policy, eq_permissions=(TrackEqPermission(T2, EQ_BOUNDS),)),
        processing_spec=replace(r.processing_spec, eq_rule=EQ_RULE),
    )
    plan = ready_plan(r)
    assert plan.target_eq == BellEqSetting(1000.0, 3.0, 1.0)
    assert plan.target_ducking.setting == DuckingSetting(T1, 3.0)


@pytest.mark.parametrize(
    "change",
    [
        lambda r: replace(r, policy=replace(r.policy, ducking_permissions=())),
        lambda r: replace(r, processing_spec=replace(r.processing_spec, ducking_rule=None)),
    ],
)
def test_retained_ducking_without_permission_or_rule_is_refused(change):
    result = preflight_execution(change(with_retained(_request())))
    assert isinstance(result, PreflightRejected) and result.code is PreflightCode.UNSUPPORTED_DUCKING_STATE


def test_retained_ducking_with_a_different_permitted_control_is_refused():
    r = with_retained(_request())
    r = replace(r, policy=replace(r.policy, ducking_permissions=(TrackDuckingPermission(T2, T3, PROFILE, BOUNDS),)))
    result = preflight_execution(r)
    assert isinstance(result, PreflightRejected) and result.code is PreflightCode.UNSUPPORTED_DUCKING_STATE


def test_a_control_without_gain_state_is_refused():
    r = request(control=T3, permission=(T2, T3))
    state = r.decision_request.state
    gains = tuple(g for g in state.processing.track_gains if g.track_id != T3)
    state = replace(state, processing=replace(state.processing, track_gains=gains))
    result = preflight_execution(replace(r, decision_request=replace(r.decision_request, state=state)))
    assert isinstance(result, PreflightRejected) and result.code is PreflightCode.MISSING_GAIN_STATE


# --- one pair per state -----------------------------------------------------------------------------------------------


def test_policy_grants_at_most_one_ducking_pair():
    r = request()
    with pytest.raises(ValueError):
        replace(
            r.policy,
            ducking_permissions=(
                TrackDuckingPermission(T2, T1, PROFILE, BOUNDS),
                TrackDuckingPermission(T1, T2, PROFILE, BOUNDS),
            ),
        )


def test_admission_refuses_a_second_pair_while_another_slot_exists():
    r = request()
    state = ducking(r.decision_request.state, (T1, T2, 2.0))
    result = admit(r, replace(r.decision_request, state=state))
    assert isinstance(result, RejectedAction) and result.code is AdmissionRejectionCode.UNSUPPORTED_OPERATION


# --- prepared correction ----------------------------------------------------------------------------------------------


def prepared(r, plan):
    return PreparedCorrection(DecisionCallId("call-1"), r.decision_request.state, r.decision, AttemptId("a1"), plan)


def test_prepared_correction_accepts_the_matching_ducking_plan_and_refuses_others():
    r = request(4.0)
    plan = ready_plan(r)
    assert prepared(r, plan).plan is plan
    with pytest.raises(ValueError):
        prepared(r, replace(plan, target_ducking=replace(plan.target_ducking, depth_db=2.0)))
    with pytest.raises(ValueError):
        prepared(r, replace(plan, target_ducking=None))


def test_prepared_correction_refuses_a_gain_plan_that_drops_retained_ducking():
    r = with_retained(_request())
    plan = ready_plan(r)
    prepared(r, plan)
    with pytest.raises(ValueError):
        prepared(r, replace(plan, target_ducking=None))


# --- processor --------------------------------------------------------------------------------------------------------


def _gated_samples():
    """Control loud only in its first half, target a steady tone: the gate depends on which signal controls it."""
    n = 4800
    t = np.arange(n) / 48000
    control = np.zeros((n, 2))
    control[: n // 2] = 0.5
    tone = 0.25 * np.sin(2 * np.pi * 120.0 * t)
    target = np.column_stack([tone, tone])
    return {
        "a-t1": control,
        "a-t2": target,
        "c-t2": np.full((n, 2), 9.0),
        "a-t3": np.full((n, 2), 0.01),
        "c-mix": np.full((n, 2), 7.0),
    }


def _ducked_setup(tmp_path, *, eq=None, depth=5.0):
    s = _build(tmp_path, _gated_samples())
    spec = replace(s.plan.processing_spec, ducking_rule=RULE)
    if eq is not None:
        spec = replace(spec, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN)
    plan = replace(
        s.plan,
        processing_spec=spec,
        target_eq=eq,
        target_ducking=RenderDucking(LOW_PROFILE, s.artifacts["a-t1"], depth),
    )
    return s, plan


def _expected_target(s, plan):
    x = s.samples["a-t2"]
    if plan.target_eq is not None:
        e = plan.target_eq
        x = apply_bell_eq(x, centre_frequency_hz=e.centre_frequency_hz, gain_db=e.gain_db, q=e.q, sample_rate_hz=48000)
    p = plan.target_ducking.profile
    x = duck_band(
        s.samples["a-t1"],
        x,
        sample_rate_hz=48000,
        centre_frequency_hz=p.centre_frequency_hz,
        q=p.q,
        depth_db=plan.target_ducking.depth_db,
        threshold_dbfs=p.threshold_dbfs,
        detector_window_s=p.detector_window_s,
        attack_s=p.attack_s,
        release_s=p.release_s,
    ).output
    return apply_absolute_gain(x, plan.requested_gain_db)


@pytest.mark.parametrize("eq", [None, BellEqSetting(1000.0, 3.0, 1.0)])
def test_processor_renders_bell_then_ducking_then_gain_bit_exactly(tmp_path, eq):
    s, plan = _ducked_setup(tmp_path, eq=eq)
    before = {p: p.read_bytes() for p in s.source.glob("*.wav")}
    result = s.processor().process(plan)
    actual, _ = sf.read(s.directory / "target.wav", dtype="float64", always_2d=True)
    expected = _expected_target(s, plan)
    np.testing.assert_array_equal(actual, expected)
    undocked = apply_absolute_gain(s.samples["a-t2"], plan.requested_gain_db)
    assert not np.array_equal(actual, undocked)  # the ducking actually acted on this signal
    mix, _ = sf.read(s.directory / "mix.wav", dtype="float64", always_2d=True)
    np.testing.assert_array_equal(mix, (s.samples["a-t1"] + expected) + s.samples["a-t3"])
    assert before == {p: p.read_bytes() for p in before}
    target_evidence = result.evidence[0]
    assert target_evidence.processor.name == "autonomous_mixing.gain_eq_ducking_mix_processor"
    assert target_evidence.verified_input_ids == (plan.fixed_target_input.artifact_id, s.artifacts["a-t1"].artifact_id)


def test_processor_refuses_a_control_that_is_not_the_states_fixed_input(tmp_path):
    s, plan = _ducked_setup(tmp_path)
    current_t1 = replace(s.artifacts["a-t1"], revision=replace(s.artifacts["a-t1"].revision, value="r9"))
    with pytest.raises(ValueError, match="fixed input baseline"):
        s.processor().process(replace(plan, target_ducking=replace(plan.target_ducking, control_input=current_t1)))


def test_processor_reports_a_tampered_control_file_as_input_failure(tmp_path):
    s, plan = _ducked_setup(tmp_path)
    path = s.source / s.artifacts["a-t1"].location
    data, _ = sf.read(str(path), dtype="float64", always_2d=True)
    sf.write(str(path), data * 0.5, 48000, format="WAV", subtype="DOUBLE")
    result = s.processor().process(plan)
    assert result.issue.code == "input_verification_failed"
