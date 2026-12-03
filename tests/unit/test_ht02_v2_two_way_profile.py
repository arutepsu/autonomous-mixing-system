"""W2: the HT02 v002 two-way calibrated profile and conversion (plan 2026-12-02-ht02-wide-range-calibration-and-case-
sessions; calibration ht02v2cal20261203a, owner-approved range [0.58, 0.995]).

Record, change rule, bounds, protocol, device, controller and journal, through the real runtime protocol, exchange,
journal and controller to device script v2 on a fake host. Simulated evidence only; nothing here touches MIDI or a live
FL Studio session. Pins marked "captured before W2" were computed from the committed code at 0ec7697.
"""

import hashlib
import json
import math
from dataclasses import asdict, replace
from itertools import count

import pytest
from fl_device_support import FakeHost, h_db, load_device
from fl_recovery_support import CONTROLLER, grant
from test_daw_cli import write_config

from autonomous_mixing.adapters.fl_studio import profile as profiles
from autonomous_mixing.adapters.fl_studio import protocol as p
from autonomous_mixing.adapters.fl_studio import serialization
from autonomous_mixing.adapters.fl_studio.controller import FlStudioParameterController
from autonomous_mixing.adapters.fl_studio.journal import JournalError, SqliteCommandJournal
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode
from autonomous_mixing.core.admission.daw import daw_gain_bounds, gate_daw_apply, gate_daw_restore
from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.admission import AdmittedAction, TrackGainPermission
from autonomous_mixing.core.records.daw import DawTrackState
from autonomous_mixing.core.records.daw_binding import DawFaderReading, DawTrackBinding
from autonomous_mixing.core.records.daw_control import (
    DawApplyPermitted,
    DawApplyRejected,
    DawGateCode,
    DawInspection,
    DawInspectRequest,
    DawNoWrite,
    DawRange,
    DawTwoWayControlProfile,
    DawWriteConfirmed,
    DawWriteUncertain,
)
from autonomous_mixing.core.records.daw_recovery import (
    DawRecoveryAuthorization,
    DawRestoreConfirmed,
    DawRestorePermitted,
)
from autonomous_mixing.core.records.identifiers import ActionId, ExecutionId, ProjectId, Revision, TrackId, VersionRef
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.drivers.daw_runtime import load_config

TITLE = "HT02 Live Calibration v002"
V1_TITLE = "HT02 Live Calibration v001"
NAME = "ht02-live-calibration-v002"
BUILD = "Producer Edition v26.1.7 [build 5654]"
REFERENCE = VersionRef("fl-control-profile", "1")
LOW, HIGH = 0.58, 0.995
START = 0.6958750002086163  # the v2 calibration start (normalized); the fake host reads h_db of it
C = 2.0  # application gain equivalent to the start in these bindings


def v2_profile(reference=REFERENCE):
    return profiles.ht02_v2_calibrated_profile(reference=reference)


def start_reading(v=START):
    return DawFaderReading(v, h_db(v))


def binding(v=START, title=TITLE, index=5):
    return DawTrackBinding(VersionRef("binding", "1"), ProjectId("p1"), TrackId("t1"), title, index, "Bass", C,
                           start_reading(v))  # fmt: skip


def state(v=START, **kwargs):
    b = binding(v, **kwargs)
    return DawTrackState(b, Revision("r1"), C, b.baseline_fader)


def gate(v, value, command_id="ht02v2_apply_001", profile=None):
    """The gate for an absolute application gain ``value`` from a start ``v`` (current gain C)."""
    profile = profile or v2_profile()
    s = state(v, title=profile.project_title, index=profile.insert_index)
    inspection = DawInspection(DawInspectRequest(s.binding, profile), profile.build, profile.project_title,
                               profile.insert_index, "Bass", s.confirmed_fader)  # fmt: skip
    admitted = AdmittedAction(
        Action(ActionId("a1"), s.binding.project_id, s.revision, SetTrackGain(s.binding.track_id, value)),
        VersionRef("policy", "1"),
    )
    return gate_daw_apply(admitted, state=s, inspection=inspection, profile=profile, execution_id=ExecutionId("e1"),
                          command_id=command_id, blocked_conversions=frozenset(), unresolved_command_id=None)  # fmt: skip


def bounds(v=START, low=-10.0, high=10.0, profile=None):
    profile = profile or v2_profile()
    return daw_gain_bounds(profile=profile, state=state(v, title=profile.project_title, index=profile.insert_index),
                           permission=TrackGainPermission(TrackId("t1"), low, high))  # fmt: skip


def code(result):
    assert isinstance(result, DawApplyRejected), result
    return result.code


def sha(text):
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()


# --- 1. record and profile selection --------------------------------------------------------------------------------


def test_four_named_profiles_with_the_existing_three_unchanged_and_first():
    assert profiles.PROFILE_NAMES == (
        "bass-bridge-test-v1", "ht01-live-calibration-v001", "ht02-live-calibration-v001", NAME)  # fmt: skip
    assert profiles.supported_profile(NAME, reference=REFERENCE) == v2_profile()
    assert profiles.supported_profile("ht02-live-calibration-v001", reference=REFERENCE) == (
        profiles.ht02_calibrated_profile(reference=REFERENCE))  # fmt: skip
    for name in ("ht02-live-calibration-v2", "HT02-live-calibration-v002", "ht02-live-calibration-v003"):
        with pytest.raises(ValueError):
            profiles.supported_profile(name, reference=REFERENCE)


def test_v2_profile_declares_exactly_the_approved_two_way_scope():
    profile = v2_profile()
    assert type(profile) is DawTwoWayControlProfile
    assert (profile.build.product_version, profile.build.scripting_api) == (BUILD, 45)
    assert (profile.project_title, profile.insert_index, profile.insert_name) == (TITLE, 5, "Bass")
    assert profile.conversion == VersionRef("fl-mixer-h125-ht02", "v2")
    assert profile.normalized_range == DawRange(LOW, HIGH)
    assert profile.fader_db_range == DawRange(h_db(LOW), h_db(HIGH))
    assert (round(h_db(LOW), 6), round(h_db(HIGH), 6)) == (-6.579032, 5.452969)
    assert (profile.minimum_cut_db, profile.maximum_cut_db) == (0.1, 3.0)
    assert (profile.minimum_boost_db, profile.maximum_boost_db) == (0.1, 3.0)
    assert (profile.start_normalized_tolerance, profile.start_db_tolerance, profile.success_db_tolerance,
            profile.readback_normalized_tolerance) == (0.001, 0.05, 0.05, 0.001)  # fmt: skip
    assert profiles.is_supported_profile(profile)


def test_v2_limits_and_tolerances_equal_the_v1_profile_apart_from_scope():
    v1 = profiles.ht02_calibrated_profile(reference=REFERENCE)
    differing = {k for k in asdict(v1) if asdict(v1)[k] != asdict(v2_profile())[k]}
    assert differing == {"project_title", "conversion", "normalized_range", "fader_db_range"}


@pytest.mark.parametrize("field,value", [("normalized_range", DawRange(0.56, 1.0)), ("normalized_range", DawRange(0.80, 0.995)),
                                         ("maximum_boost_db", 3.5), ("minimum_cut_db", 0.05),
                                         ("conversion", VersionRef("fl-mixer-h125-ht02", "v1")),
                                         ("project_title", V1_TITLE)])  # fmt: skip
def test_an_altered_v2_profile_is_not_supported(field, value):
    assert not profiles.is_supported_profile(replace(v2_profile(), **{field: value}))


def test_the_two_ht02_profiles_never_share_a_scope():
    v1 = profiles.ht02_calibrated_profile(reference=REFERENCE)
    assert v1 != v2_profile()
    assert not profiles.same_calibrated_scope(v1, v2_profile()) and not profiles.same_calibrated_scope(v2_profile(), v1)
    assert profiles.same_calibrated_scope(v2_profile(), v2_profile(VersionRef("other-label", "9")))


# Captured before W2 from the committed code (0ec7697): the HT02 v1 profile's stored forms stay identical.
PINNED_V1_PROFILE_FORMS = ("2229d913305f64ea3d31414e61c7e8449df144749b94bcc86a78e6d6ffecf2dd",
                           "895f512f2dee7c2dff57bdc4080dcdc092468dc219698c6b7bcf7e7dab6d730e")  # fmt: skip


def test_the_v1_profile_encodings_are_unchanged():
    v1 = profiles.ht02_calibrated_profile(reference=REFERENCE)
    codec_text, journal_text = dumps(encode(v1)), serialization._dumps(serialization._plain(asdict(v1)))
    assert (sha(codec_text), sha(journal_text)) == PINNED_V1_PROFILE_FORMS


def test_v2_profile_round_trips_through_the_codec_and_the_journal_loader():
    profile = v2_profile()
    stored = encode(profile)
    assert stored["$t"] == "daw_control.DawTwoWayControlProfile"
    assert decode(json.loads(dumps(stored))) == profile
    loaded = serialization.load_profile(serialization._plain(asdict(profile)))
    assert loaded == profile and type(loaded) is DawTwoWayControlProfile


# --- 2. change rule and gate ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("change", [-3.0, -1.0, -0.1, 0.1, 1.0, 3.0])
def test_cuts_and_boosts_from_the_bass_down_start_are_permitted(change):
    result = gate(START, C + change)
    assert isinstance(result, DawApplyPermitted), result
    assert (result.request.requested_change_db > 0) == (change > 0)


def test_the_current_gain_is_no_write():
    assert isinstance(gate(START, C), DawNoWrite)


@pytest.mark.parametrize("change", [0.05, -0.05, 0.09, -0.09, 1e-9, -1e-9])
def test_changes_below_the_minimum_are_refused_before_dispatch(change):
    assert code(gate(START, C + change)) is DawGateCode.CHANGE_BELOW_MINIMUM


def test_magnitude_and_range_limits():
    assert code(gate(START, C - 3.1)) is DawGateCode.CUT_OUT_OF_BOUNDS
    assert code(gate(START, C + 3.1)) is DawGateCode.BOOST_OUT_OF_BOUNDS
    assert code(gate(0.60, C - 1.0)) is DawGateCode.TARGET_OUT_OF_RANGE  # below 0.58
    assert code(gate(0.99, C + 1.0)) is DawGateCode.TARGET_OUT_OF_RANGE  # above 0.995


@pytest.mark.parametrize("start", [math.nextafter(LOW, 0.0), math.nextafter(HIGH, 1.0), 0.56, 1.0])
def test_starts_outside_the_exact_range_are_refused(start):
    assert code(gate(start, C - 0.5 if start > 0.9 else C + 0.5)) is DawGateCode.START_OUT_OF_RANGE


def test_the_range_endpoints_are_valid_starts_in_the_inward_direction_only():
    assert isinstance(gate(LOW, C + 0.5), DawApplyPermitted)
    assert code(gate(LOW, C - 0.5)) is DawGateCode.TARGET_OUT_OF_RANGE
    assert isinstance(gate(HIGH, C - 0.5), DawApplyPermitted)
    assert code(gate(HIGH, C + 0.5)) is DawGateCode.TARGET_OUT_OF_RANGE


def test_the_v1_profile_keeps_its_range_for_the_same_fader():
    """The v1 declaration still refuses the Bass-down start; only the v002 scope admits it."""
    v1 = profiles.ht02_calibrated_profile(reference=REFERENCE)
    assert code(gate(START, C + 0.5, profile=v1)) is DawGateCode.START_OUT_OF_RANGE


# --- 3. advertised bounds -------------------------------------------------------------------------------------------


def test_bounds_from_the_start_span_full_cut_and_boost_magnitudes():
    result = bounds()
    assert result.minimum_db == pytest.approx(C - 3.0, abs=1e-12)
    assert result.maximum_db == pytest.approx(C + 3.0, abs=1e-12)
    assert isinstance(gate(START, result.minimum_db), DawApplyPermitted)
    assert isinstance(gate(START, result.maximum_db), DawApplyPermitted)
    assert code(gate(START, result.minimum_db - 1e-9)) is DawGateCode.CUT_OUT_OF_BOUNDS
    assert code(gate(START, result.maximum_db + 1e-9)) is DawGateCode.BOOST_OUT_OF_BOUNDS
    assert code(gate(START, C + 0.05)) is DawGateCode.CHANGE_BELOW_MINIMUM  # the disclosed gap inside the hull


@pytest.mark.parametrize("v,expected", [(LOW, "boost"), (HIGH, "cut")])
def test_one_window_at_each_range_end(v, expected):
    result = bounds(v)
    assert (result.minimum_db > C) if expected == "boost" else (result.maximum_db < C)
    assert isinstance(gate(v, result.minimum_db), DawApplyPermitted)
    assert isinstance(gate(v, result.maximum_db), DawApplyPermitted)


# Captured before W2 from the committed code (0ec7697), HT02 v1 profile with permission [-10, 10].
PINNED_V1_BOUNDS = [
    (0.9074999997392297, (-1.0, 4.41820146149549)),
    (0.97, (-1.0, 2.6870216449936315)),
    (0.80, (2.1, 5.0)),
    (0.995, (-1.0, 1.8999999999999997)),
]


@pytest.mark.parametrize("v,expected", PINNED_V1_BOUNDS)
def test_v1_bounds_are_unchanged(v, expected):
    result = bounds(v, profile=profiles.ht02_calibrated_profile(reference=REFERENCE))
    assert (result.minimum_db, result.maximum_db) == expected


# --- 4. protocol and device -----------------------------------------------------------------------------------------


def db_command(start, change, command_id="ht02v2_apply_001", title=TITLE):
    return p.set_gain_db_command(command_id, title, 5, "Bass", start, h_db(start), change)


def refusal(build):
    with pytest.raises(p.ProtocolError) as caught:
        build()
    return caught.value.code


def test_v2_conversion_is_derived_from_the_v002_title_only():
    assert p.HT02_V2_CONVERSION_ID == "fl-mixer-h125-ht02-v2"
    assert p.HT02_V2_CONVERSION_PLAN == "ht02-mixer-cal-v2" and p.HT02_V2_CONVERSION_RANGE == (LOW, HIGH)
    assert p.HT02_V2_CONVERSION_SCOPE == {"project_title": TITLE, "insert": {"index": 5, "name": "Bass"},
                                          "fl_version": BUILD, "api": 45}  # fmt: skip
    assert p.conversion_for_scope(TITLE, {"index": 5, "name": "Bass"}) == p.HT02_V2_CONVERSION_ID
    assert p.conversion_for_scope(V1_TITLE, {"index": 5, "name": "Bass"}) == p.HT02_CONVERSION_ID
    assert p.conversion_for_scope(TITLE, {"index": 4, "name": "Bass"}) is None
    assert db_command(START, 1.0)["conversion"] == p.HT02_V2_CONVERSION_ID
    assert p.HT02_CONVERSION_RANGE == (0.80, 0.995) and p.conversion_range(p.HT02_V2_CONVERSION_ID) == (LOW, HIGH)


def test_a_conversion_cannot_be_chosen_for_the_other_title():
    for title, conversion in ((TITLE, p.HT02_CONVERSION_ID), (V1_TITLE, p.HT02_V2_CONVERSION_ID)):
        command = db_command(0.9 if title == V1_TITLE else START, -0.5, title=title)
        command["conversion"] = conversion
        assert refusal(lambda c=command: p.validate_command(c)) == "conversion_scope"


# Captured before W2 from the committed code (0ec7697): HT02 v1 boost, cut and restore bytes stay identical.
PINNED_V1_COMMAND_BYTES = [
    "2cf15b4537da36b94060a47d240e0c3a4e3d2491193d9773ad64634117799643",
    "0cbdcb5ce9e01ca8e9947d9ca5bb2dfbd72ac5decc9ae3b4d680ea0492f68723",
    "2a9a7bfaf5414b4d06980b9e0deef1bfc2d1b8103b21c2c3644b8ebd3d35d58d",
]


def test_ht02_v1_command_bytes_are_unchanged():
    s = 0.9074999997392297
    commands = [
        p.set_gain_db_command("ht02_apply_0001", V1_TITLE, 5, "Bass", s, h_db(s), 1.0),
        p.set_gain_db_command("ht02_apply_0002", V1_TITLE, 5, "Bass", s, h_db(s), -1.0),
        p.restore_gain_command("ht02_restore_001", V1_TITLE, 5, "Bass", 0.86, h_db(0.86), s, h_db(s)),
    ]
    assert [sha(p.encode(c)) for c in commands] == PINNED_V1_COMMAND_BYTES


def test_the_v1_wire_still_refuses_the_bass_down_fader():
    assert refusal(lambda: db_command(START, 0.5, title=V1_TITLE)) == "range"


@pytest.mark.parametrize("change,error", [(0.05, "bounds"), (-0.05, "bounds"), (3.1, "bounds"), (-3.1, "bounds"),
                                          (0.0, "bounds")])  # fmt: skip
def test_v2_wire_magnitude_limits(change, error):
    assert refusal(lambda: db_command(START, change)) == error


def test_v2_wire_range_is_exact():
    assert refusal(lambda: db_command(math.nextafter(LOW, 0.0), 0.5)) == "range"
    assert refusal(lambda: db_command(math.nextafter(HIGH, 1.0), -0.5)) == "range"
    assert refusal(lambda: db_command(0.60, -1.0)) == "range"  # target below 0.58
    assert refusal(lambda: db_command(0.99, 1.0)) == "range"  # target above 0.995
    assert db_command(LOW, 0.5)["target_normalized"] > LOW and db_command(HIGH, -0.5)["target_normalized"] < HIGH


def test_v2_restore_targets_are_limited_to_the_v2_range():
    command = p.restore_gain_command("ht02v2_rst_0001", TITLE, 5, "Bass", 0.65, h_db(0.65), START, h_db(START))
    assert command["target"]["normalized"] == START
    assert refusal(lambda: p.restore_gain_command("ht02v2_rst_0002", TITLE, 5, "Bass", 0.65, h_db(0.65), 0.56,
                                                  h_db(0.56))) == "range"  # fmt: skip
    assert refusal(lambda: p.restore_gain_command("ht02_rst_00002", V1_TITLE, 5, "Bass", 0.85, h_db(0.85), START,
                                                  h_db(START))) == "range"  # fmt: skip


def v2_host(start=START, **kwargs):
    host = FakeHost(title=TITLE, names=("Kick", "Snare", "Hat", "Pad", "Bass"), **kwargs)
    host.volumes[5] = start
    return host


def device_answer(host, command, history=None):
    device, device_protocol = load_device("v2")
    return p.decode(device.handle(device_protocol.encode(command), host, {} if history is None else history))


@pytest.mark.parametrize("change", [1.0, -1.0])
def test_device_applies_a_boost_or_cut_and_restores_exactly(change):
    host, history = v2_host(), {}
    applied = device_answer(host, db_command(START, change), history)
    assert applied["status"] == "applied" and len(host.writes) == 1
    assert (applied["observed"]["db_change"] > 0) == (change > 0)
    assert abs(applied["observed"]["db_change"] - change) <= 0.05
    command = p.restore_gain_command("ht02v2_rst_0001", TITLE, 5, "Bass", host.volumes[5], h_db(host.volumes[5]),
                                     START, h_db(START))  # fmt: skip
    assert device_answer(host, command, history)["status"] == "applied"
    assert host.volumes[5] == START


@pytest.mark.parametrize("kwargs,error", [({"build": "Producer Edition v26.1.8 [build 5700]"}, "uncalibrated_build"),
                                         ({"api": 44}, "calibration_api")])  # fmt: skip
def test_device_refuses_v2_writes_on_another_build_or_api(kwargs, error):
    host = v2_host(**kwargs)
    answer = device_answer(host, db_command(START, 1.0))
    assert (answer["status"], answer["error"]) == ("precondition_failed", error) and host.writes == []


def test_device_refuses_a_v2_command_on_the_v001_project():
    host = FakeHost(title=V1_TITLE, names=("Kick", "Snare", "Hat", "Pad", "Bass"))
    host.volumes[5] = START
    answer = device_answer(host, db_command(START, 1.0))
    assert answer["status"] == "identity_mismatch" and host.writes == []


def gate_from(db, change, command_id="ht02v2_apply_001"):
    """The gate from a start whose fader reads exactly ``db`` dB, so the resolved change is exactly ``change``."""
    profile = v2_profile()
    reading = DawFaderReading(p.h_inverse(db), db)
    b = DawTrackBinding(VersionRef("binding", "1"), ProjectId("p1"), TrackId("t1"), TITLE, 5, "Bass", C, reading)
    s = DawTrackState(b, Revision("r1"), C, reading)
    inspection = DawInspection(DawInspectRequest(b, profile), profile.build, TITLE, 5, "Bass", reading)
    admitted = AdmittedAction(
        Action(ActionId("a1"), b.project_id, s.revision, SetTrackGain(b.track_id, C + change)),
        VersionRef("policy", "1"),
    )
    return gate_daw_apply(admitted, state=s, inspection=inspection, profile=profile, execution_id=ExecutionId("e1"),
                          command_id=command_id, blocked_conversions=frozenset(), unresolved_command_id=None)  # fmt: skip


# (start dB, change): from -3 dB every limit fits the calibrated range (-6 dB and 0 dB lie inside it)
BOUNDARY_CASES = [(-3.0, 0.1), (-3.0, -0.1), (-3.0, 3.0), (-3.0, -3.0)]


@pytest.mark.parametrize("start_db,change", BOUNDARY_CASES)
def test_boundary_changes_pass_gate_wire_and_device(start_db, change):
    permitted = gate_from(start_db, change)
    assert isinstance(permitted, DawApplyPermitted), permitted
    requested = permitted.request.requested_change_db
    assert abs(requested - change) < 1e-12
    command = profiles.make_apply_command(permitted.request)
    assert command["conversion"] == p.HT02_V2_CONVERSION_ID and LOW <= command["target_normalized"] <= HIGH
    host = v2_host(p.h_inverse(start_db))
    answer = device_answer(host, command)
    assert answer["status"] == "applied" and len(host.writes) == 1
    assert abs(answer["observed"]["db_change"] - change) <= 0.05


@pytest.mark.parametrize("start_db,change,expected", [
    (-3.0, 0.1 - 1e-9, DawGateCode.CHANGE_BELOW_MINIMUM), (-3.0, -0.1 + 1e-9, DawGateCode.CHANGE_BELOW_MINIMUM),
    (-3.0, 3.0 + 1e-9, DawGateCode.BOOST_OUT_OF_BOUNDS), (-3.0, -3.0 - 1e-9, DawGateCode.CUT_OUT_OF_BOUNDS),
])  # fmt: skip
def test_just_outside_the_boundaries_is_refused_before_the_wire(start_db, change, expected):
    assert code(gate_from(start_db, change)) is expected


@pytest.mark.parametrize("end", ["maximum", "minimum"])
def test_advertised_endpoints_pass_gate_wire_and_device(end):
    advertised = bounds()
    permitted = gate(START, advertised.maximum_db if end == "maximum" else advertised.minimum_db)
    assert isinstance(permitted, DawApplyPermitted), permitted
    command = profiles.make_apply_command(permitted.request)
    assert device_answer(v2_host(), command)["status"] == "applied"


# --- 5. controller and journal end to end -----------------------------------------------------------------------------


class DeviceTransport:
    def __init__(self, world):
        self.world, self.reply = world, None

    def send(self, raw):
        world = self.world
        message = p.decode(raw)
        world.sent.append(message)
        answer = world.device.handle(world.device_protocol.encode(message), world.host, world.history)
        self.reply = None if world.lose_next_reply else answer
        world.lose_next_reply = False

    def receive(self, remaining):
        if self.reply is None:
            self.world.now += remaining
            return None
        reply, self.reply = self.reply, None
        self.world.now += 0.001
        return reply

    def close(self):
        pass


class World:
    def __init__(self, journal, start=START):
        self.journal, self.host = journal, v2_host(start)
        self.device, self.device_protocol = load_device("v2")
        self.history, self.sent, self.now, self.lose_next_reply = {}, [], 0.0, False
        ids = count(1)
        self.controller = FlStudioParameterController(
            profile=v2_profile(), journal=journal, transport_factory=lambda: DeviceTransport(self),
            timeout_s=1.0, clock=lambda: self.now, next_inspect_id=lambda: f"inspect_{next(ids):08d}",
        )  # fmt: skip

    def apply(self, change, command_id="ht02v2_apply_001"):
        result = gate(self.host.volumes[5], C + change, command_id)
        assert isinstance(result, DawApplyPermitted), result
        self.request = result.request
        return self.controller.apply(result.request)

    def restore(self, root="ht02v2_apply_001", recovery_id="ht02v2_rst_0001"):
        target = self.controller.restore_target(root)
        assert isinstance(target, Success), target
        authorization = DawRecoveryAuthorization("recovery_auth_0001", ExecutionId("e1"), CONTROLLER, target.value,
                                                 grant())  # fmt: skip
        request = self.request
        inspected = self.controller.inspect(DawInspectRequest(request.resolution.state.binding, request.profile))
        assert isinstance(inspected, Success), inspected
        permitted = gate_daw_restore(authorization, binding=inspected.value.request.binding, inspection=inspected.value,
                                     profile=request.profile, recovery_command_id=recovery_id,
                                     control_state=self.controller.control_state().value)  # fmt: skip
        assert isinstance(permitted, DawRestorePermitted), permitted
        return self.controller.restore(permitted.request)


@pytest.fixture
def journal(tmp_path):
    instance = SqliteCommandJournal(tmp_path / "ht02-v2-journal.db", session_key="ht02-case-session-test")
    yield instance
    instance.close()


@pytest.mark.parametrize("change", [3.0, -3.0, 0.1, -0.1])
def test_confirmed_boost_or_cut_is_restored_exactly(journal, change):
    world = World(journal)
    applied = world.apply(change)
    assert isinstance(applied, DawWriteConfirmed) and applied.before == start_reading()
    assert (applied.achieved_change_db > 0) == (change > 0)
    assert world.sent[-1]["conversion"] == p.HT02_V2_CONVERSION_ID
    restored = world.restore()
    assert isinstance(restored, DawRestoreConfirmed) and restored.after == applied.before
    assert world.host.volumes[5] == START


def test_journal_reopen_replays_without_writing_again(journal, tmp_path):
    world = World(journal)
    assert isinstance(world.apply(-1.0), DawWriteConfirmed)
    journal.close()
    reopened = SqliteCommandJournal(tmp_path / "ht02-v2-journal.db", session_key="ht02-case-session-test")
    try:
        stored = reopened.recorded_profiles()
        assert stored == (v2_profile(),) and type(stored[0]) is DawTwoWayControlProfile
        restarted = World(reopened)
        again = restarted.controller.apply(world.request)
        assert isinstance(again, DawWriteConfirmed) and again.replayed and restarted.host.writes == []
    finally:
        reopened.close()


def test_lost_reply_is_uncertain_and_blocks_further_writes(journal):
    world = World(journal)
    world.lose_next_reply = True
    assert isinstance(world.apply(1.0), DawWriteUncertain)
    blocked = world.controller.apply(gate(world.host.volumes[5], C - 0.5, "ht02v2_apply_002").request)
    assert not isinstance(blocked, DawWriteConfirmed)
    assert len([m for m in world.sent if m["type"] == "set_gain_db"]) == 1


@pytest.mark.parametrize("other", ["ht02_v1", "ht01"])
def test_a_v2_journal_refuses_another_profile(journal, other):
    world = World(journal)
    assert isinstance(world.apply(1.0), DawWriteConfirmed)
    profile = (profiles.ht02_calibrated_profile if other == "ht02_v1" else profiles.ht01_calibrated_profile)(
        reference=REFERENCE)  # fmt: skip
    with pytest.raises(JournalError):
        FlStudioParameterController(profile=profile, journal=journal, transport_factory=lambda: pytest.fail("MIDI"),
                                    timeout_s=1.0, clock=lambda: 0.0, next_inspect_id=lambda: "inspect_00000001")  # fmt: skip


def test_a_v1_journal_refuses_the_v2_profile(tmp_path):
    v1_journal = SqliteCommandJournal(tmp_path / "ht02-v1.db", session_key="ht02-live-session-001")
    try:
        from test_ht02_two_way_profile import World as V1World

        assert isinstance(V1World(v1_journal).apply(1.0), DawWriteConfirmed)
        with pytest.raises(JournalError):
            FlStudioParameterController(profile=v2_profile(), journal=v1_journal,
                                        transport_factory=lambda: pytest.fail("MIDI"), timeout_s=1.0,
                                        clock=lambda: 0.0, next_inspect_id=lambda: "inspect_00000001")  # fmt: skip
    finally:
        v1_journal.close()


# --- 6. runtime selection -------------------------------------------------------------------------------------------


def test_tool_schema_2_selects_the_v2_profile_explicitly(tmp_path):
    config = load_config(write_config(tmp_path, schema=2, daw_profile=NAME))
    assert config.daw_profile == NAME
    assert config.daw_control_profile() == v2_profile(config.profile_reference)


def test_schema_1_and_other_selections_are_unchanged(tmp_path):
    one = load_config(write_config(tmp_path, schema=1))
    assert one.daw_profile == "bass-bridge-test-v1"
    two = load_config(write_config(tmp_path, schema=2, daw_profile="ht02-live-calibration-v001"))
    assert two.daw_control_profile() == profiles.ht02_calibrated_profile(reference=two.profile_reference)
