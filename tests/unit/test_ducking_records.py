"""Kick-controlled ducking records, trailing fields and codec allowlist entries (D1 step 1; ADR-074, Proposed).

Record semantics only: one ducking slot per target track, a distinct control track, non-negative depth with zero
meaning "off" (never stored), a run-bound profile, inclusive depth bounds, and two trailing optional fields that keep
every existing record byte-identical. Admission, rendering, packets, analysis and runtime are later steps; in step 1 the
Action union refused the new operation; step 2 accepts it (see test_ducking_admission.py).

The legacy byte pins below were captured with the unmodified source (HEAD 67526e8 plus the uncommitted working tree
recorded in evaluation/final-rms-source-snapshot-v001) before any record was edited.
"""

import hashlib
import math
from dataclasses import replace

import pytest
from test_coordinator_runtime_contracts import PLAN
from test_daw_coordinator import DAW_STATE
from test_run_recording_contracts import CAPABILITIES, POLICY, PROCESSING, STATE, T1, T2

from autonomous_mixing.adapters.journal import record_codec
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.records.actions import Action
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
from autonomous_mixing.core.records.equalization import BellEqSetting, ProjectEqState, TrackEqState
from autonomous_mixing.core.records.identifiers import ActionId, ProjectId, Revision, TrackId
from autonomous_mixing.core.records.mix import DuckingRule, EqRule

# --- pre-edit legacy pins ---------------------------------------------------------------------------------------------

_EQ_STATE = replace(
    STATE,
    equalization=ProjectEqState(
        STATE.project_id, STATE.revision, (TrackEqState(T1, BellEqSetting(1000.0, -3.0, 2.0)),)
    ),
)
_EQ_PROCESSING = replace(PROCESSING, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN)
LEGACY_PINS = {
    "STATE": ("215e0837b7a9c1a72876b6c0130c08890e7e22c9190f0bf4dc9d299b19435a98", STATE),
    "PROCESSING": ("88e46c9c8b3945625c18286781857a54aab3394b417ba513e7757cf3f07a6bd5", PROCESSING),
    "POLICY": ("1d421546713e88d95a9cf7c619e38c23562ddfaac2c8a8f804d7ceb6b4ee8642", POLICY),
    "CAPABILITIES": ("52f007747f5766b658ae5bd2f584f9da07c74ac8fa64bb7057366c53e536204a", CAPABILITIES),
    "PLAN": ("44890e2aea1d96c68b862e1f09921c184024c08d6d752513e35c05f4474fcf04", PLAN),
    "DAW_STATE": ("69915e372360a869d52ba378b0d37aa396bd1589d9e40e0c3419398b71155786", DAW_STATE),
    "EQ_STATE": ("79b5df6243314bf226a00cdad402b0c59e7e9aff26ebb3097de02116d13d9579", _EQ_STATE),
    "EQ_PROCESSING": ("c3d2f671dabb084595bd6d1909784fd2d84f4a0a344626f2d8c869a2767af525", _EQ_PROCESSING),
}


@pytest.mark.parametrize("name", sorted(LEGACY_PINS))
def test_legacy_records_encode_byte_for_byte_unchanged(name):
    digest, record = LEGACY_PINS[name]
    text = dumps(encode(record))
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == digest
    assert decode(loads(text)) == record


# --- profile ----------------------------------------------------------------------------------------------------------

PROFILE = DuckingProfile(
    "ducking-profile@1", DuckingDetector.TRAILING_RMS_GATE_ONE_POLE_V1, 120.0, 1.0, 0.025, 0.005, 0.1, -34.3
)


def test_detector_identity_names_the_d0_contract():
    assert DuckingDetector.TRAILING_RMS_GATE_ONE_POLE_V1.value == "trailing-rms-gate-one-pole@1"


@pytest.mark.parametrize(
    "change",
    [
        dict(profile_id=""),
        dict(detector="trailing-rms-gate-one-pole@1"),
        dict(centre_frequency_hz=0.0),
        dict(centre_frequency_hz=math.inf),
        dict(q=-1.0),
        dict(detector_window_s=0.0),
        dict(attack_s=-0.001),
        dict(release_s=math.nan),
        dict(threshold_dbfs=math.inf),
        dict(threshold_dbfs=True),
    ],
)
def test_profile_refuses_invalid_values(change):
    with pytest.raises(ValueError):
        replace(PROFILE, **change)


def test_profile_allows_instant_times_and_any_finite_threshold():
    assert replace(PROFILE, attack_s=0.0, release_s=0.0, threshold_dbfs=3.0).attack_s == 0.0


# --- operation, setting, state ----------------------------------------------------------------------------------------


def test_operation_normalizes_zero_depth_to_no_setting():
    assert SetTrackDucking(T2, T1, 0.0).setting is None
    assert SetTrackDucking(T2, T1, -0.0).setting is None
    assert SetTrackDucking(T2, T1, 4.5).setting == DuckingSetting(T1, 4.5)


@pytest.mark.parametrize(
    "args",
    [(T1, T1, 3.0), (T2, T1, -1.0), (T2, T1, math.inf), (T2, T1, True), ("t2", T1, 3.0), (T2, "t1", 3.0)],
)
def test_operation_refuses_self_routing_negative_or_invalid_depth(args):
    with pytest.raises(ValueError):
        SetTrackDucking(*args)


@pytest.mark.parametrize("depth", [0.0, -0.0, -2.0, math.nan])
def test_stored_setting_is_a_positive_cut(depth):
    with pytest.raises(ValueError):
        DuckingSetting(T1, depth)


def test_track_state_refuses_self_routing():
    with pytest.raises(ValueError):
        TrackDuckingState(T1, DuckingSetting(T1, 3.0))


def ducking_state(*tracks, revision=None):
    return ProjectDuckingState(STATE.project_id, revision or STATE.revision, tracks)


def test_project_state_holds_one_slot_per_target_and_exposes_all_tracks():
    state = ducking_state(TrackDuckingState(T2, DuckingSetting(T1, 3.0)))
    assert state.target_track_ids == frozenset({T2})
    assert state.track_ids == frozenset({T1, T2})
    with pytest.raises(ValueError):
        ducking_state()
    with pytest.raises(ValueError):
        ducking_state(TrackDuckingState(T2, DuckingSetting(T1, 3.0)), TrackDuckingState(T2, DuckingSetting(T1, 2.0)))


# --- bounds and permissions -------------------------------------------------------------------------------------------


def test_depth_bounds_are_inclusive_and_non_negative():
    bounds = DuckingDepthBounds(0.0, 6.0)
    assert bounds.contains(SetTrackDucking(T2, T1, 0.0)) and bounds.contains(SetTrackDucking(T2, T1, 6.0))
    assert not bounds.contains(SetTrackDucking(T2, T1, 6.000001))
    for low, high in ((-1.0, 6.0), (3.0, 2.0), (0.0, math.inf)):
        with pytest.raises(ValueError):
            DuckingDepthBounds(low, high)


def test_permission_and_availability_bind_a_distinct_pair_and_the_profile():
    permission = TrackDuckingPermission(T2, T1, PROFILE, DuckingDepthBounds(0.0, 6.0))
    assert permission.profile is PROFILE
    with pytest.raises(ValueError):
        TrackDuckingPermission(T1, T1, PROFILE, DuckingDepthBounds(0.0, 6.0))
    with pytest.raises(ValueError):
        AvailableTrackDucking(T2, T2, PROFILE, DuckingDepthBounds(0.0, 6.0))
    assert AvailableTrackDucking(T2, T1, PROFILE, DuckingDepthBounds(0.0, 6.0)).control_track_id == T1


# --- trailing fields on ProjectState and ProcessingSpec ------------------------------------------------------------


def test_project_state_carries_ducking_and_round_trips():
    state = replace(STATE, ducking=ducking_state(TrackDuckingState(T2, DuckingSetting(T1, 3.0))))
    assert decode(loads(dumps(encode(state)))) == state
    assert '"ducking"' in dumps(encode(state)) and '"ducking"' not in dumps(encode(STATE))


@pytest.mark.parametrize(
    "ducking",
    [
        ProjectDuckingState(ProjectId("other"), STATE.revision, (TrackDuckingState(T2, DuckingSetting(T1, 3.0)),)),
        ProjectDuckingState(STATE.project_id, Revision("other"), (TrackDuckingState(T2, DuckingSetting(T1, 3.0)),)),
        ProjectDuckingState(
            STATE.project_id, STATE.revision, (TrackDuckingState(T2, DuckingSetting(TrackId("x"), 3.0)),)
        ),
        "not a state",
    ],
)
def test_project_state_refuses_mismatched_or_unknown_ducking(ducking):
    with pytest.raises(ValueError):
        replace(STATE, ducking=ducking)


def test_daw_controlled_state_carries_no_offline_ducking():
    with pytest.raises(ValueError):
        replace(DAW_STATE, ducking=ProjectDuckingState(
            DAW_STATE.project_id, DAW_STATE.revision, (TrackDuckingState(T2, DuckingSetting(T1, 3.0)),)
        ))  # fmt: skip


def test_processing_spec_declares_the_ducking_rule_and_round_trips():
    spec = replace(PROCESSING, ducking_rule=DuckingRule.CONTROL_GATE_BELL_MIX_AFTER_EQ_BEFORE_GAIN)
    assert decode(loads(dumps(encode(spec)))) == spec
    with pytest.raises(ValueError):
        replace(PROCESSING, ducking_rule="control_gate_bell_mix_after_eq_before_gain")


def test_explicitly_stored_default_is_refused_as_non_canonical():
    text = dumps(encode(STATE))
    tampered = text.replace('"f":{', '"f":{"ducking":null,', 1)
    with pytest.raises(ValueError):
        decode(loads(tampered))


# --- codec allowlist and the step-1 action boundary -----------------------------------------------------------------

DUCKING_ENTRIES = {
    ("project.ProjectState", "ducking"),
    ("mix.ProcessingSpec", "ducking_rule"),
    # D1 step 2
    ("admission.ActionAdmissionPolicy", "ducking_permissions"),
    ("capabilities.RendererCapabilities", "ducking"),
    ("capabilities.ActionCapabilityView", "ducking_actions"),
    # D1 step 3
    ("rendering.RenderPlan", "target_ducking"),
}


def test_allowlist_is_the_eq_entries_plus_exactly_the_ducking_fields():
    from test_equalization_records import ENTRIES

    # 2026-12-14: exactly five optional context/evidence/assessment extensions; no wildcard.
    contextual_entries = {
        ("context.MusicalContext", "structured"),
        ("decision.DecisionResponse", "assessment"),
        ("feedback.DecisionFeedback", "assessment"),
        ("observation.Observation", "processing_control"),
        ("analysis.AnalysisRequest", "processing_controls"),
    }
    assert record_codec.OMITTABLE_DEFAULT_FIELDS == frozenset(ENTRIES) | DUCKING_ENTRIES | contextual_entries


def test_action_accepts_ducking_since_step_2():
    # Step 1 refused it; step 2 added explicit admission, preflight refusal and loss-free derivation first.
    action = Action(ActionId("a1"), STATE.project_id, STATE.revision, SetTrackDucking(T2, T1, 3.0))
    assert decode(loads(dumps(encode(action)))) == action


@pytest.mark.parametrize("kept", [T1, T2])  # without T2 the target lacks a gain state, without T1 the control does
def test_target_and_control_need_an_explicit_gain_state(kept):
    reduced = replace(
        STATE.processing, track_gains=tuple(g for g in STATE.processing.track_gains if g.track_id == kept)
    )
    with pytest.raises(ValueError, match="gain state"):
        replace(
            replace(STATE, processing=reduced), ducking=ducking_state(TrackDuckingState(T2, DuckingSetting(T1, 3.0)))
        )
