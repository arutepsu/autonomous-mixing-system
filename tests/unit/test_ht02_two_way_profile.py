"""HT02 two-way calibrated profile (S2, ADR-055): record, change rule, bounds, protocol, device, controller, journal.

Bytes go through the real runtime protocol, exchange, journal and controller to device script v2 on a fake host.
Simulated evidence only; nothing here touches MIDI or a live FL Studio session.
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
    DawControlProfile,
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

TITLE = "HT02 Live Calibration v001"
BUILD = "Producer Edition v26.1.7 [build 5654]"
REFERENCE = VersionRef("fl-control-profile", "1")
LOW, HIGH = 0.80, 0.995
START = 0.9074999997392297  # the S0 / calibration start (normalized); the fake host reads h_db of it
C = 2.0  # application gain equivalent to the start in these bindings


def ht02_profile(reference=REFERENCE):
    return profiles.ht02_calibrated_profile(reference=reference)


def start_reading(v=START):
    return DawFaderReading(v, h_db(v))


def binding(v=START, title=TITLE, index=5):
    return DawTrackBinding(VersionRef("binding", "1"), ProjectId("p1"), TrackId("t1"), title, index, "Bass", C,
                           start_reading(v))  # fmt: skip


def state(v=START, **kwargs):
    b = binding(v, **kwargs)
    return DawTrackState(b, Revision("r1"), C, b.baseline_fader)


def gate(v, value, command_id="ht02_apply_0001", profile=None):
    """The gate for an absolute application gain ``value`` from a start ``v`` (current gain C)."""
    profile = profile or ht02_profile()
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
    profile = profile or ht02_profile()
    return daw_gain_bounds(profile=profile, state=state(v, title=profile.project_title, index=profile.insert_index),
                           permission=TrackGainPermission(TrackId("t1"), low, high))  # fmt: skip


def code(result):
    assert isinstance(result, DawApplyRejected), result
    return result.code


def sha(text):
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()


# --- 1. record and profile selection --------------------------------------------------------------------------------


def test_the_three_earlier_profiles_keep_their_names_and_order():
    # Revised by ADR-056 (W2, 2026-12-03): a fourth, HT02 v002 profile follows them (test_ht02_v2_two_way_profile.py).
    assert profiles.PROFILE_NAMES[:3] == (
        "bass-bridge-test-v1", "ht01-live-calibration-v001", "ht02-live-calibration-v001")  # fmt: skip
    assert profiles.supported_profile("ht02-live-calibration-v001", reference=REFERENCE) == ht02_profile()


def test_ht02_profile_declares_exactly_the_calibrated_two_way_scope():
    profile = ht02_profile()
    assert type(profile) is DawTwoWayControlProfile and isinstance(profile, DawControlProfile)
    assert (profile.build.product_version, profile.build.scripting_api) == (BUILD, 45)
    assert (profile.project_title, profile.insert_index, profile.insert_name) == (TITLE, 5, "Bass")
    assert profile.conversion == VersionRef("fl-mixer-h125-ht02", "v1")
    assert profile.normalized_range == DawRange(LOW, HIGH)
    assert profile.fader_db_range == DawRange(h_db(LOW), h_db(HIGH))
    assert (profile.minimum_cut_db, profile.maximum_cut_db) == (0.1, 3.0)
    assert (profile.minimum_boost_db, profile.maximum_boost_db) == (0.1, 3.0)
    assert (profile.start_normalized_tolerance, profile.start_db_tolerance, profile.success_db_tolerance,
            profile.readback_normalized_tolerance) == (0.001, 0.05, 0.05, 0.001)  # fmt: skip
    assert profiles.is_supported_profile(profile)


@pytest.mark.parametrize("field,value", [("minimum_boost_db", 0.0), ("minimum_boost_db", -0.1), ("maximum_boost_db", 0.05),
                                         ("maximum_boost_db", math.inf), ("minimum_boost_db", math.nan),
                                         ("minimum_boost_db", True), ("maximum_boost_db", "3")])  # fmt: skip
def test_two_way_limits_are_validated(field, value):
    with pytest.raises(ValueError):
        replace(ht02_profile(), **{field: value})


@pytest.mark.parametrize("field,value", [("normalized_range", DawRange(0.78, 1.0)), ("maximum_boost_db", 3.5),
                                         ("minimum_boost_db", 0.05), ("conversion", VersionRef("fl-mixer-h125-ht01", "v1"))])  # fmt: skip
def test_an_altered_ht02_profile_is_not_supported(field, value):
    assert not profiles.is_supported_profile(replace(ht02_profile(), **{field: value}))


def test_two_way_and_cut_only_profiles_never_share_a_scope():
    ht01 = profiles.ht01_calibrated_profile(reference=REFERENCE)
    ht02 = ht02_profile()
    assert not profiles.same_calibrated_scope(ht01, ht02) and not profiles.same_calibrated_scope(ht02, ht01)
    assert profiles.same_calibrated_scope(ht02, ht02_profile(VersionRef("other-label", "9")))
    cut_only_twin = DawControlProfile(**{k: v for k, v in asdict(ht02).items() if "boost" not in k} | {
        "reference": ht02.reference, "build": ht02.build, "conversion": ht02.conversion,
        "normalized_range": ht02.normalized_range, "fader_db_range": ht02.fader_db_range})  # fmt: skip
    assert cut_only_twin != ht02 and not profiles.same_calibrated_scope(cut_only_twin, ht02)
    assert not profiles.is_supported_profile(cut_only_twin)


# Captured before S2 from the committed code (c5dafb4): the stored forms of the cut-only profiles stay identical.
PINNED_PROFILE_FORMS = {
    "bass-bridge-test-v1": ("4cec816354ea8e61cf6e81418c0f3c30689be84cbf45b1fa03588fb37cb826f3",
                            "fe75ae2f363c750a6d64b196cebaaadff9ea50e0651b2675ab4e9739b52969a4"),
    "ht01-live-calibration-v001": ("142a28f5484368f51049c26518c10be0e2d7ef06d297c66dd5a06532740ed5a3",
                                   "0b88db9616adb85a6b337ebbba352b633dbeb587f7284e6ca687cee8a43906c2"),
}  # fmt: skip


@pytest.mark.parametrize("name", sorted(PINNED_PROFILE_FORMS))
def test_cut_only_profile_encodings_are_unchanged(name):
    profile = profiles.supported_profile(name, reference=REFERENCE)
    codec_text, journal_text = dumps(encode(profile)), serialization._dumps(serialization._plain(asdict(profile)))
    assert (sha(codec_text), sha(journal_text)) == PINNED_PROFILE_FORMS[name]
    assert decode(json.loads(codec_text)) == profile and type(decode(json.loads(codec_text))) is DawControlProfile
    assert type(serialization.load_profile(json.loads(journal_text))) is DawControlProfile


def test_two_way_profile_round_trips_under_its_own_tag():
    profile = ht02_profile()
    stored = encode(profile)
    assert stored["$t"] == "daw_control.DawTwoWayControlProfile"
    assert decode(json.loads(dumps(stored))) == profile
    plain = serialization._plain(asdict(profile))
    assert serialization.load_profile(plain) == profile


@pytest.mark.parametrize("change", ["drop_boost", "extra_key", "only_one_boost"])
def test_journal_profile_loader_dispatches_only_by_exact_key_set(change):
    plain = serialization._plain(asdict(ht02_profile()))
    if change == "drop_boost":  # a cut-only shape loads as the cut-only record, never as a two-way default
        del plain["minimum_boost_db"], plain["maximum_boost_db"]
        assert type(serialization.load_profile(plain)) is DawControlProfile
        return
    if change == "extra_key":
        plain["something_else"] = 1
    if change == "only_one_boost":
        del plain["maximum_boost_db"]
    with pytest.raises(ValueError):
        serialization.load_profile(plain)


# --- 2. change rule and gate ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("change", [-3.0, -1.0, -0.5, 0.5, 1.0, 2.0, 2.4])
def test_cuts_and_boosts_within_limits_are_permitted(change):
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
    assert code(gate(0.82, C + 3.1)) is DawGateCode.BOOST_OUT_OF_BOUNDS
    assert code(gate(START, C + 2.5)) is DawGateCode.TARGET_OUT_OF_RANGE  # above 0.995 from this start
    assert code(gate(0.82, C - 1.0)) is DawGateCode.TARGET_OUT_OF_RANGE  # below 0.80


@pytest.mark.parametrize("start", [math.nextafter(LOW, 0.0), math.nextafter(HIGH, 1.0), 0.78, 1.0])
def test_starts_outside_the_exact_range_are_refused(start):
    assert code(gate(start, C - 0.5 if start > 0.9 else C + 0.5)) is DawGateCode.START_OUT_OF_RANGE


def test_cut_only_profiles_keep_their_outcomes():
    ht01 = profiles.ht01_calibrated_profile(reference=REFERENCE)
    assert code(gate(0.88, C + 0.5, profile=ht01)) is DawGateCode.GAIN_INCREASE_UNSUPPORTED
    assert code(gate(0.88, C - 0.05, profile=ht01)) is DawGateCode.CUT_OUT_OF_BOUNDS
    assert isinstance(gate(0.88, C, profile=ht01), DawNoWrite)


# --- 3. advertised bounds from the confirmed state --------------------------------------------------------------------


def test_bounds_from_the_start_span_both_windows_and_values_beyond_them_are_refused():
    """An endpoint that the gate permits is not moved, so only moved endpoints are float-tight (existing contract)."""
    result = bounds()
    assert result.minimum_db == pytest.approx(C - 3.0, abs=1e-12)
    assert result.maximum_db == pytest.approx(C + (h_db(HIGH) - h_db(START)), abs=1e-12)
    assert round(result.maximum_db - C, 3) == 2.418
    assert isinstance(gate(START, result.minimum_db), DawApplyPermitted)
    assert isinstance(gate(START, result.maximum_db), DawApplyPermitted)
    assert code(gate(START, result.minimum_db - 1e-9)) is DawGateCode.CUT_OUT_OF_BOUNDS
    assert code(gate(START, result.maximum_db + 1e-9)) is DawGateCode.TARGET_OUT_OF_RANGE


def test_the_advertised_hull_contains_the_refused_gap_and_the_current_gain():
    result = bounds()
    assert result.minimum_db < C - 0.1 < C < C + 0.1 < result.maximum_db
    assert code(gate(START, C + 0.05)) is DawGateCode.CHANGE_BELOW_MINIMUM


@pytest.mark.parametrize(
    "v,low,high,expected",
    [
        (START, -10.0, C, "cut"),  # permission covers only cuts
        (START, C, 10.0, "boost"),  # only boosts
        (HIGH, -10.0, 10.0, "cut"),  # at the ceiling no boost fits
        (LOW, -10.0, 10.0, "boost"),  # at the floor no cut fits
        (START, C - 0.05, C + 0.05, None),  # only the gap is permitted
    ],
)
def test_one_window_or_none(v, low, high, expected):
    result = bounds(v, low, high)
    if expected is None:
        assert result is None
        return
    assert (result.maximum_db < C) if expected == "cut" else (result.minimum_db > C)
    assert isinstance(gate(v, result.minimum_db), DawApplyPermitted)
    assert isinstance(gate(v, result.maximum_db), DawApplyPermitted)


def test_the_boost_window_is_limited_by_the_ceiling_not_the_magnitude():
    result = bounds(0.97)  # +3.0 dB would exceed 0.995
    assert result.maximum_db - C < 3.0
    assert result.maximum_db == pytest.approx(C + h_db(HIGH) - h_db(0.97), abs=1e-12)


# Captured before S2 from the committed code (c5dafb4).
PINNED_CUT_ONLY_BOUNDS = [
    ("ht01-live-calibration-v001", 0.88, (-10.0, 10.0), (-0.840552484418145, 1.9)),
    ("ht01-live-calibration-v001", 0.92, (-0.5, -0.5), (-0.5, -0.5)),
    ("ht01-live-calibration-v001", 0.78, (-10.0, 10.0), None),
    ("bass-bridge-test-v1", 0.76, (-10.0, 10.0), (-1.0, 1.9)),
    ("bass-bridge-test-v1", 0.86, (1.0, 1.95), (1.0, 1.9)),
]


@pytest.mark.parametrize("name,v,permission,expected", PINNED_CUT_ONLY_BOUNDS)
def test_cut_only_bounds_are_unchanged(name, v, permission, expected):
    profile = profiles.supported_profile(name, reference=REFERENCE)
    result = bounds(v, *permission, profile=profile)
    assert (None if result is None else (result.minimum_db, result.maximum_db)) == expected


# --- 4. protocol and device -----------------------------------------------------------------------------------------


def db_command(start, change, command_id="ht02_apply_0001", title=TITLE, index=5, name="Bass"):
    return p.set_gain_db_command(command_id, title, index, name, start, h_db(start), change)


def refusal(build):
    with pytest.raises(p.ProtocolError) as caught:
        build()
    return caught.value.code


def test_ht02_conversion_is_separate_and_existing_ones_are_unchanged():
    assert p.HT02_CONVERSION_ID == "fl-mixer-h125-ht02-v1"
    assert p.HT02_CONVERSION_RANGE == (LOW, HIGH) and p.HT02_CONVERSION_PLAN == p.HT02_PLAN_ID
    assert p.HT02_CONVERSION_SCOPE == {"project_title": TITLE, "insert": {"index": 5, "name": "Bass"},
                                       "fl_version": BUILD, "api": 45}  # fmt: skip
    assert (p.CONVERSION_RANGE, p.HT01_CONVERSION_RANGE, p.DB_CUT_RANGE) == ((0.62, 0.86), (0.78, 0.92), (-3.0, -0.1))
    assert p.conversion_for_scope(TITLE, {"index": 5, "name": "Bass"}) == p.HT02_CONVERSION_ID
    assert db_command(START, 1.0)["conversion"] == p.HT02_CONVERSION_ID


# Captured before S2 from the committed code (c5dafb4): existing command bytes stay identical.
PINNED_COMMAND_BYTES = [
    "12b5edd7b5be9f9bd3d2f6a5f09abb1bda845d56b8e8643f0db3c17c1276cb15",
    "be33b42cb04c4ecad5fc4b2b4b86bf32b206824945319182e60cc85f79c967c1",
    "905a392f4bacb6d54b724ff5af27b1eb55718dcf070f8f745d6dd1f0590b9dd4",
]


def test_existing_command_bytes_are_unchanged():
    commands = [
        p.set_gain_db_command("ht01_apply_0001", "HT01 Live Calibration v001", 5, "Bass", 0.88, h_db(0.88), -1.0),
        p.set_gain_db_command("existing_apply_01", "Thesis Bass Bridge Test", 2, "Bass", 0.76, h_db(0.76), -1.0),
        p.restore_gain_command(
            "ht01_restore_001", "HT01 Live Calibration v001", 5, "Bass", 0.86, h_db(0.86), 0.88, h_db(0.88)
        ),  # fmt: skip
    ]
    assert [sha(p.encode(c)) for c in commands] == PINNED_COMMAND_BYTES


def test_existing_conversions_stay_cut_only_on_the_wire():
    assert refusal(lambda: p.set_gain_db_command("ht01_apply_0001", "HT01 Live Calibration v001", 5, "Bass", 0.86,
                                                 h_db(0.86), 0.5)) == "bounds"  # fmt: skip
    assert refusal(lambda: p.set_gain_db_command("existing_apply_01", "Thesis Bass Bridge Test", 2, "Bass", 0.76,
                                                 h_db(0.76), 0.5)) == "bounds"  # fmt: skip


@pytest.mark.parametrize("change,error", [(0.05, "bounds"), (-0.05, "bounds"), (3.1, "bounds"), (-3.1, "bounds"),
                                          (2.5, "range"), (0.0, "bounds")])  # fmt: skip
def test_ht02_wire_limits(change, error):
    assert refusal(lambda: db_command(START, change)) == error


def test_ht02_wire_start_must_lie_in_the_exact_range():
    assert refusal(lambda: db_command(math.nextafter(HIGH, 1.0), -0.5)) == "range"
    assert refusal(lambda: db_command(0.79, 0.5)) == "range"


def ht02_host(start=START, **kwargs):
    host = FakeHost(title=TITLE, names=("Kick", "Snare", "Hat", "Pad", "Bass"), **kwargs)
    host.volumes[5] = start
    return host


def device_answer(host, command, history=None):
    device, device_protocol = load_device("v2")
    return p.decode(device.handle(device_protocol.encode(command), host, {} if history is None else history))


@pytest.mark.parametrize("change", [1.0, -1.0])
def test_device_applies_a_boost_or_cut_and_restores_exactly(change):
    host, history = ht02_host(), {}
    applied = device_answer(host, db_command(START, change), history)
    assert applied["status"] == "applied" and len(host.writes) == 1
    assert (applied["observed"]["db_change"] > 0) == (change > 0)
    assert abs(applied["observed"]["db_change"] - change) <= 0.05
    command = p.restore_gain_command("ht02_restore_001", TITLE, 5, "Bass", host.volumes[5], h_db(host.volumes[5]),
                                     START, h_db(START))  # fmt: skip
    assert device_answer(host, command, history)["status"] == "applied"
    assert host.volumes[5] == START


@pytest.mark.parametrize("kwargs,error", [({"build": "Producer Edition v26.1.8 [build 5700]"}, "uncalibrated_build"),
                                         ({"api": 44}, "calibration_api")])  # fmt: skip
def test_device_refuses_ht02_writes_on_another_build_or_api(kwargs, error):
    host = ht02_host(**kwargs)
    answer = device_answer(host, db_command(START, 1.0))
    assert (answer["status"], answer["error"]) == ("precondition_failed", error) and host.writes == []


@pytest.mark.parametrize("end", ["maximum", "minimum"])
def test_advertised_endpoints_pass_gate_wire_and_device(end):
    """The largest advertised boost and cut from the start, through the gate, the wire builder and the device."""
    advertised = bounds()
    value = advertised.maximum_db if end == "maximum" else advertised.minimum_db
    permitted = gate(START, value)
    assert isinstance(permitted, DawApplyPermitted), permitted
    command = profiles.make_apply_command(permitted.request)
    assert LOW <= command["target_normalized"] <= HIGH
    host = ht02_host()
    assert device_answer(host, command)["status"] == "applied"


def gate_from(db, change, command_id="ht02_apply_0001"):
    """The gate from a start whose fader reads exactly ``db`` dB (normalized ``h_inverse(db)``), for ``change`` dB.

    Starts with exact dB values make the resolved change exactly the boundary value (review fix 2026-12-02).
    """
    profile = ht02_profile()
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


# (start dB, change): each start is chosen so that the change fits the calibrated range [0.80, 0.995]
BOUNDARY_CASES = [(2.0, 0.1), (2.0, -0.1), (2.0, 3.0), (4.0, -3.0)]


@pytest.mark.parametrize("start_db,change", BOUNDARY_CASES)
def test_boundary_changes_pass_gate_wire_and_device(start_db, change):
    """Exactly +/-0.1 dB and +/-3 dB, through the gate, the wire builder and the device handler on a simulated host."""
    permitted = gate_from(start_db, change)
    assert isinstance(permitted, DawApplyPermitted), permitted
    requested = permitted.request.requested_change_db
    assert abs(requested - change) < 1e-12 and 0.1 <= abs(requested) <= 3.0
    command = profiles.make_apply_command(permitted.request)
    assert command["intended_db_change"] == requested and LOW <= command["target_normalized"] <= HIGH
    host = ht02_host(p.h_inverse(start_db))
    answer = device_answer(host, command)
    assert answer["status"] == "applied" and len(host.writes) == 1
    assert abs(answer["observed"]["db_change"] - change) <= 0.05
    assert (answer["observed"]["db_change"] > 0) == (change > 0)


@pytest.mark.parametrize("start_db,change,expected", [
    (2.0, 0.1 - 1e-9, DawGateCode.CHANGE_BELOW_MINIMUM), (2.0, -0.1 + 1e-9, DawGateCode.CHANGE_BELOW_MINIMUM),
    (2.0, 3.0 + 1e-9, DawGateCode.BOOST_OUT_OF_BOUNDS), (4.0, -3.0 - 1e-9, DawGateCode.CUT_OUT_OF_BOUNDS),
])  # fmt: skip
def test_just_outside_the_boundaries_is_refused_before_the_wire(start_db, change, expected):
    assert code(gate_from(start_db, change)) is expected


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
        self.journal, self.host = journal, ht02_host(start)
        self.device, self.device_protocol = load_device("v2")
        self.history, self.sent, self.now, self.lose_next_reply = {}, [], 0.0, False
        ids = count(1)
        self.controller = FlStudioParameterController(
            profile=ht02_profile(), journal=journal, transport_factory=lambda: DeviceTransport(self),
            timeout_s=1.0, clock=lambda: self.now, next_inspect_id=lambda: f"inspect_{next(ids):08d}",
        )  # fmt: skip

    def apply(self, change, command_id="ht02_apply_0001"):
        result = gate(self.host.volumes[5], C + change, command_id)
        assert isinstance(result, DawApplyPermitted), result
        self.request = result.request
        return self.controller.apply(result.request)

    def restore(self, root="ht02_apply_0001", recovery_id="ht02_restore_001"):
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
    instance = SqliteCommandJournal(tmp_path / "ht02-journal.db", session_key="ht02-session-1")
    yield instance
    instance.close()


@pytest.mark.parametrize("change", [1.5, -1.5])
def test_confirmed_boost_or_cut_is_restored_exactly(journal, change):
    world = World(journal)
    applied = world.apply(change)
    assert isinstance(applied, DawWriteConfirmed) and applied.before == start_reading()
    assert (applied.achieved_change_db > 0) == (change > 0)
    assert world.sent[-1]["conversion"] == p.HT02_CONVERSION_ID
    restored = world.restore()
    assert isinstance(restored, DawRestoreConfirmed) and restored.after == applied.before
    assert world.host.volumes[5] == START


def test_journal_reopen_replays_a_boost_without_writing_again(journal, tmp_path):
    """Review fix: the database is closed and reopened, so the two-way profile is decoded from persisted rows."""
    world = World(journal)
    assert isinstance(world.apply(1.0), DawWriteConfirmed)
    journal.close()
    reopened = SqliteCommandJournal(tmp_path / "ht02-journal.db", session_key="ht02-session-1")
    try:
        profiles_on_disk = reopened.recorded_profiles()
        assert profiles_on_disk and all(type(x) is DawTwoWayControlProfile for x in profiles_on_disk)
        assert profiles_on_disk[0] == ht02_profile()
        restarted = World(reopened)
        again = restarted.controller.apply(world.request)
        assert isinstance(again, DawWriteConfirmed) and again.replayed and restarted.host.writes == []
    finally:
        reopened.close()


def test_lost_boost_reply_is_uncertain_and_blocks_further_writes(journal):
    world = World(journal)
    world.lose_next_reply = True
    assert isinstance(world.apply(1.0), DawWriteUncertain)
    blocked = world.controller.apply(gate(world.host.volumes[5], C - 0.5, "ht02_apply_0002").request)
    assert not isinstance(blocked, DawWriteConfirmed)
    assert len([m for m in world.sent if m["type"] == "set_gain_db"]) == 1


def test_ht02_and_ht01_journals_never_mix(journal, tmp_path):
    world = World(journal)
    assert isinstance(world.apply(1.0), DawWriteConfirmed)
    with pytest.raises(JournalError):
        FlStudioParameterController(profile=profiles.ht01_calibrated_profile(reference=REFERENCE), journal=journal,
                                    transport_factory=lambda: pytest.fail("MIDI opened"), timeout_s=1.0,
                                    clock=lambda: 0.0, next_inspect_id=lambda: "inspect_00000001")  # fmt: skip


# --- 6. runtime selection -------------------------------------------------------------------------------------------


def test_tool_schema_2_selects_the_ht02_profile(tmp_path):
    config = load_config(write_config(tmp_path, schema=2, daw_profile="ht02-live-calibration-v001"))
    assert config.daw_profile == "ht02-live-calibration-v001"
    assert config.daw_control_profile() == profiles.ht02_calibrated_profile(reference=config.profile_reference)
