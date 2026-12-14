"""Bell-EQ records, planned trailing fields and their codec allowlist entries (bounded-EQ plan E2b; ADR-061).

Record semantics only: one absolute bell slot per track (a state can hold at most one setting per track); a stored
setting has nonzero gain (zero-gain clearing belongs to later action handling); EQ state matches the snapshot's
project, revision and tracks and needs a gain state for each EQ track; DAW-controlled states carry no EQ; bounds are
configuration with no minimum step. No admission, rendering, packet, analyzer or runtime behaviour is tested here.

The additional byte pins were captured with the unmodified source at 79799dd before any record was edited.
"""

import hashlib
import math
from dataclasses import replace

import pytest
from decision_support import capabilities
from test_coordinator_runtime_contracts import PLAN
from test_daw_coordinator import DAW_STATE
from test_run_recording_contracts import CAPABILITIES, POLICY, PROCESSING, STATE, T1, T2

from autonomous_mixing.adapters.journal import record_codec
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.records.actions import Action
from autonomous_mixing.core.records.equalization import (
    AvailableTrackEq,
    BellEqBounds,
    BellEqSetting,
    ProjectEqState,
    SetTrackBellEq,
    TrackEqPermission,
    TrackEqState,
)
from autonomous_mixing.core.records.identifiers import ActionId, ProjectId, Revision, TrackId
from autonomous_mixing.core.records.mix import EqRule
from autonomous_mixing.core.records.project import ProjectState

# --- additional pre-edit legacy pins (captured at 79799dd) ------------------------------------------------------

ADDITIONAL_PINS = {
    "RENDER_PLAN": ("44890e2aea1d96c68b862e1f09921c184024c08d6d752513e35c05f4474fcf04", PLAN),
    "CAPABILITY_VIEW": ("29c8ae68dee7b1d000895c6abe18c01d986511755ca023ee3ae57756eb128633", capabilities()),
    "DAW_STATE": ("69915e372360a869d52ba378b0d37aa396bd1589d9e40e0c3419398b71155786", DAW_STATE),
}


@pytest.mark.parametrize("name", sorted(ADDITIONAL_PINS))
def test_additional_legacy_records_encode_byte_for_byte_unchanged(name):
    digest, record = ADDITIONAL_PINS[name]
    text = dumps(encode(record))
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == digest
    assert decode(loads(text)) == record


# --- EQ records -------------------------------------------------------------------------------------------------

SETTING = BellEqSetting(1000.0, -3.0, 2.0)
BOUNDS = BellEqBounds(40.0, 12_000.0, -6.0, 6.0, 0.5, 6.0)


def test_bell_setting_requires_nonzero_finite_gain_and_positive_frequency_and_q():
    assert BellEqSetting(40.0, 6.0, 0.5) == BellEqSetting(40.0, 6.0, 0.5)
    for gain in (0.0, -0.0, 0):
        with pytest.raises(ValueError, match="nonzero"):
            BellEqSetting(1000.0, gain, 1.0)
    for args in ((0.0, 3.0, 1.0), (-1.0, 3.0, 1.0), (1000.0, 3.0, 0.0), (1000.0, 3.0, -1.0),
                 (math.nan, 3.0, 1.0), (1000.0, math.inf, 1.0), (1000.0, 3.0, math.inf), (True, 3.0, 1.0)):  # fmt: skip
        with pytest.raises(ValueError):
            BellEqSetting(*args)


def test_bell_setting_has_no_upper_bound_or_step_of_its_own():
    # Nyquist and envelope checks belong to admission/preflight; values are kept exactly as supplied.
    setting = BellEqSetting(123_456.789, 0.0123, 99.5)
    assert (setting.centre_frequency_hz, setting.gain_db, setting.q) == (123_456.789, 0.0123, 99.5)


def test_bell_operation_allows_zero_gain_for_later_clearing():
    assert SetTrackBellEq(T1, 1000.0, 0.0, 1.0).gain_db == 0.0
    assert SetTrackBellEq(T1, 1000.0, -0.0, 1.0).gain_db == 0.0
    for args in ((T1, 0.0, 3.0, 1.0), (T1, 1000.0, 3.0, 0.0), (T1, 1000.0, math.nan, 1.0), ("t1", 1000.0, 3.0, 1.0)):
        with pytest.raises(ValueError):
            SetTrackBellEq(*args)


def test_eq_bounds_are_configurable_ranges_without_step():
    assert BellEqBounds(100.0, 100.0, 0.0, 0.0, 1.0, 1.0)  # equal endpoints permit one exact setting
    assert BellEqBounds(20.0, 20_000.0, -24.0, 24.0, 0.1, 20.0)
    for args in (
        (200.0, 100.0, -6.0, 6.0, 0.5, 6.0),
        (40.0, 12_000.0, 6.0, -6.0, 0.5, 6.0),
        (40.0, 12_000.0, -6.0, 6.0, 6.0, 0.5),
        (0.0, 12_000.0, -6.0, 6.0, 0.5, 6.0),
        (40.0, 12_000.0, -6.0, 6.0, 0.0, 6.0),
        (40.0, math.inf, -6.0, 6.0, 0.5, 6.0),
    ):
        with pytest.raises(ValueError):
            BellEqBounds(*args)


def test_permission_and_available_eq_are_typed():
    assert TrackEqPermission(T1, BOUNDS).bounds == BOUNDS
    assert AvailableTrackEq(T1, BOUNDS).track_id == T1
    with pytest.raises(ValueError):
        TrackEqPermission("t1", BOUNDS)
    with pytest.raises(ValueError):
        AvailableTrackEq(T1, (40.0, 12_000.0))


def _eq_state(*tracks, project=None, revision=None) -> ProjectEqState:
    return ProjectEqState(project or STATE.project_id, revision or STATE.revision,
                          tuple(TrackEqState(t, SETTING) for t in tracks))  # fmt: skip


def test_project_eq_state_holds_one_slot_per_track_and_is_nonempty():
    assert len(_eq_state(T1, T2).tracks) == 2
    with pytest.raises(ValueError, match="one"):
        _eq_state(T1, T1)  # stacking a second slot on a track is not representable
    with pytest.raises(ValueError):
        _eq_state()  # no EQ is represented by ProjectState.equalization = None, never an empty state


# --- ProjectState with EQ -----------------------------------------------------------------------------------------


def test_offline_state_carries_eq_matching_project_revision_tracks_and_gain_state():
    state = replace(STATE, equalization=_eq_state(T1))
    assert state.equalization.tracks[0].setting == SETTING
    assert ProjectState(STATE.snapshot, STATE.processing, STATE.audio) == STATE  # legacy constructor unchanged
    assert STATE.equalization is None


@pytest.mark.parametrize(
    "eq",
    [
        lambda: _eq_state(T1, project=ProjectId("other")),
        lambda: _eq_state(T1, revision=Revision("r9")),
        lambda: _eq_state(TrackId("unknown")),
    ],
)
def test_eq_state_must_match_snapshot(eq):
    with pytest.raises(ValueError):
        replace(STATE, equalization=eq())


def test_eq_track_requires_an_explicit_gain_state():
    gain_only_t2 = replace(
        STATE.processing, track_gains=tuple(g for g in STATE.processing.track_gains if g.track_id == T2)
    )
    state = replace(STATE, processing=gain_only_t2)
    with pytest.raises(ValueError, match="gain state"):
        replace(state, equalization=_eq_state(T1))


def test_native_daw_states_cannot_carry_eq():
    with pytest.raises(ValueError, match="DAW"):
        replace(DAW_STATE, equalization=_eq_state(T1))


def test_equalization_field_type_is_checked():
    with pytest.raises(ValueError):
        replace(STATE, equalization=(TrackEqState(T1, SETTING),))


# --- trailing fields of existing records -------------------------------------------------------------------------


def test_policy_eq_permissions_are_unique_per_track():
    assert replace(POLICY, eq_permissions=(TrackEqPermission(T1, BOUNDS),)).eq_permissions[0].track_id == T1
    with pytest.raises(ValueError):
        replace(POLICY, eq_permissions=(TrackEqPermission(T1, BOUNDS), TrackEqPermission(T1, BOUNDS)))
    with pytest.raises(ValueError):
        replace(POLICY, eq_permissions=(BOUNDS,))


def test_renderer_eq_support_is_optional_bounds():
    assert replace(CAPABILITIES, bell_eq=BOUNDS).bell_eq == BOUNDS
    with pytest.raises(ValueError):
        replace(CAPABILITIES, bell_eq=(40.0, 12_000.0))


def test_capability_view_eq_actions_are_unique_and_within_scope():
    view = capabilities()
    track = view.scope.track_ids[0]
    assert replace(view, eq_actions=(AvailableTrackEq(track, BOUNDS),)).eq_actions[0].track_id == track
    with pytest.raises(ValueError):
        replace(view, eq_actions=(AvailableTrackEq(track, BOUNDS), AvailableTrackEq(track, BOUNDS)))
    with pytest.raises(ValueError, match="scope"):
        replace(view, eq_actions=(AvailableTrackEq(TrackId("outside"), BOUNDS),))


def test_processing_spec_eq_rule_and_render_plan_target_eq_are_typed():
    assert replace(PROCESSING, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN).eq_rule is not None
    assert replace(PLAN, target_eq=SETTING).target_eq == SETTING
    with pytest.raises(ValueError):
        replace(PROCESSING, eq_rule="rbj")
    with pytest.raises(ValueError):
        replace(PLAN, target_eq=SetTrackBellEq(T1, 1000.0, 0.0, 1.0))


def test_action_operation_supports_eq_with_e2c_explicit_dispatch():
    action = Action(ActionId("a-eq"), STATE.project_id, STATE.revision, SetTrackBellEq(T1, 1000.0, -3.0, 2.0))
    assert decode(encode(action)) == action


# --- codec allowlist entries ---------------------------------------------------------------------------------------

ENTRIES = {
    ("project.ProjectState", "equalization"): (STATE, replace(STATE, equalization=_eq_state(T1)), 5),
    ("admission.ActionAdmissionPolicy", "eq_permissions"): (
        POLICY,
        replace(POLICY, eq_permissions=(TrackEqPermission(T1, BOUNDS),)),
        [5],
    ),
    ("capabilities.RendererCapabilities", "bell_eq"): (CAPABILITIES, replace(CAPABILITIES, bell_eq=BOUNDS), "x"),
    ("capabilities.ActionCapabilityView", "eq_actions"): (
        capabilities(),
        replace(capabilities(), eq_actions=(AvailableTrackEq(capabilities().scope.track_ids[0], BOUNDS),)),
        [1],
    ),
    ("mix.ProcessingSpec", "eq_rule"): (
        PROCESSING,
        replace(PROCESSING, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN),
        {"$e": "mix.EqRule", "v": "no_such_rule"},
    ),
    ("rendering.RenderPlan", "target_eq"): (PLAN, replace(PLAN, target_eq=SETTING), 3.0),
}


def test_production_allowlist_is_exactly_the_planned_eq_fields():
    # D1 step 1 (ADR-074) adds two ducking entries; the complete set is pinned in test_ducking_records.py.
    eq_fields = {"equalization", "eq_permissions", "bell_eq", "eq_actions", "eq_rule", "target_eq"}
    assert {e for e in record_codec.OMITTABLE_DEFAULT_FIELDS if e[1] in eq_fields} == frozenset(ENTRIES)


@pytest.mark.parametrize("entry", sorted(ENTRIES))
def test_default_is_omitted_and_old_form_decodes(entry):
    _tag, name = entry
    legacy, _modern, _bad = ENTRIES[entry]
    encoded = encode(legacy)
    assert name not in encoded["f"]
    assert decode(loads(dumps(encoded))) == legacy


@pytest.mark.parametrize("entry", sorted(ENTRIES))
def test_non_default_value_is_encoded_and_round_trips(entry):
    _tag, name = entry
    _legacy, modern, _bad = ENTRIES[entry]
    text = dumps(encode(modern))
    assert name in loads(text)["f"]
    back = decode(loads(text))
    assert back == modern and getattr(back, name) == getattr(modern, name)
    assert dumps(encode(back)) == text


@pytest.mark.parametrize("entry", sorted(ENTRIES))
def test_malformed_or_explicit_default_field_is_refused(entry):
    _tag, name = entry
    legacy, modern, bad = ENTRIES[entry]
    malformed = encode(modern)
    malformed["f"][name] = bad
    with pytest.raises(ValueError):
        decode(malformed)
    explicit = encode(legacy)
    explicit["f"][name] = None if getattr(legacy, name) is None else []
    with pytest.raises(ValueError, match="non-canonical"):
        decode(explicit)


@pytest.mark.parametrize("entry", sorted(ENTRIES))
def test_other_fields_of_the_same_record_keep_the_exact_rule(entry):
    legacy = ENTRIES[entry][0]
    stored = encode(legacy)
    first = next(n for n in stored["f"] if n != entry[1])
    del stored["f"][first]
    with pytest.raises(ValueError, match="stored fields"):
        decode(stored)
    stored = encode(legacy)
    stored["f"]["unknown_field"] = 1
    with pytest.raises(ValueError, match="stored fields"):
        decode(stored)
