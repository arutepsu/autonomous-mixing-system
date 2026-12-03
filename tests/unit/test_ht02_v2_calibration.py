"""W1: the pinned HT02 v2 (wider) calibration plan, its probe path, runner, evaluator and the shared HT02 scope guard.

Fake device and host only, never live evidence. Plan 2026-12-02-ht02-wide-range-calibration-and-case-sessions.
"""

import copy
import hashlib
import json

import pytest
from fl_device_support import FakeHost, h_db, load_device

from autonomous_mixing.adapters.fl_studio import calibration
from autonomous_mixing.adapters.fl_studio import protocol as p
from autonomous_mixing.drivers import ht01_calibration as cli

# Trial002's read-only inspection (live/HT02/exploratory-trial-002/start-inspection-001.json); the owner-renamed v002
# copy must read back exactly this before any calibration write.
START = {"normalized": 0.6958750002086163, "db": -3.035006284713745}
TITLE = "HT02 Live Calibration v002"
PRIMARY = (0.58, 0.60, 0.64, 0.68, 0.695875, 0.72, 0.76, 0.80, 0.84, 0.88, 0.92, 0.96, 0.98, 0.99, 0.995)
STAGING = (0.56, 1.0)
V2_DIGEST = "3e67adb14395dc696f3cce34f76ef75cfbc6e5e26f2470a202a8e715ee014570"  # reconstructed from the specification
V1_DIGEST = "4df14477e9a5dc1f49bae8bd7eeb89d71d6f91076afe2722345965bad59d62a3"  # HT02 v1, committed in c5dafb4
HT01_DIGEST = "c7bcbf4aae3196d6235ffec995c8e0da7481ec9ace9ce8cdc1b31a6838358b39"


def host(**kwargs):
    kwargs.setdefault("curve", lambda v: START["db"] if v == START["normalized"] else h_db(v))
    kwargs.setdefault("title", TITLE)
    h = FakeHost(names=("a", "b", "c", "d", "Bass"), **kwargs)
    h.volumes[5] = START["normalized"]
    return h


def v1_host():
    h = FakeHost(title=p.HT02_TITLE, names=("a", "b", "c", "d", "Bass"),
                 curve=lambda v: p.HT02_START["db"] if v == p.HT02_START["normalized"] else h_db(v))  # fmt: skip
    h.volumes[5] = p.HT02_START["normalized"]
    return h


def answer(device, h, history, cmd):
    return p.decode(device.handle(p.encode(cmd), h, history))


def probe(cid, expected, step):
    return p.scoped_probe_command(p.HT02_V2_PLAN_ID, cid, expected, step)


# --- plan identity -------------------------------------------------------------------------------------------------


def test_v2_plan_is_pinned_from_the_specification_and_binds_the_start():
    assert p.HT02_V2_PLAN_ID == "ht02-mixer-cal-v2"
    assert p.HT02_V2_TITLE == TITLE
    assert p.HT02_V2_START == START
    assert p.HT02_V2_RANGE == (0.58, 0.995) and p.HT02_V2_PRIMARY == PRIMARY and p.HT02_V2_STAGING == STAGING
    assert p.HT02_V2_SEQUENCE == tuple(v for x in PRIMARY for v in (0.56, x, 1.0, x))
    assert len(p.HT02_V2_SEQUENCE) == 60  # plus one exact restoration: 61 writes
    plan = json.loads(p.HT02_V2_PLAN_JSON)
    assert plan == {
        "id": "ht02-mixer-cal-v2",
        "project_title": TITLE,
        "insert": {"index": 5, "name": "Bass"},
        "build": "Producer Edition v26.1.7 [build 5654]",
        "api": 45,
        "start": START,
        "range": [0.58, 0.995],
        "primary": list(PRIMARY),
        "staging": list(STAGING),
        "sequence": [v for x in PRIMARY for v in (0.56, x, 1.0, x)],
        "roles": ["staging", "primary", "staging", "primary"] * 15,
        "hypothesis": "fl-mixer-h125-v1",
        "stored_tolerance": 0.000001,
        "model_tolerance_db": 0.01,
        "repeat_tolerance_db": 0.000001,
        "restore": "exact_initial_both_coordinates",
    }
    assert p.HT02_V2_PLAN_DIGEST == hashlib.sha256(p.HT02_V2_PLAN_JSON.encode("ascii")).hexdigest() == V2_DIGEST


def test_v2_table_entry_selects_its_own_scope():
    plan = p.scoped_plan("ht02-mixer-cal-v2")
    assert plan["digest"] == V2_DIGEST and plan["json"] == p.HT02_V2_PLAN_JSON
    assert (plan["title"], plan["insert"], plan["build"], plan["api"]) == (
        TITLE, {"index": 5, "name": "Bass"}, "Producer Edition v26.1.7 [build 5654]", 45)  # fmt: skip
    assert (plan["start"], plan["range"], plan["sequence"]) == (START, (0.58, 0.995), p.HT02_V2_SEQUENCE)
    assert list(p.SCOPED_PLANS) == ["ht01-mixer-cal-v1", "ht02-mixer-cal-v1", "ht02-mixer-cal-v2"]


def test_existing_plan_identities_are_unchanged():
    assert p.HT01_PLAN_DIGEST == HT01_DIGEST and p.HT02_PLAN_DIGEST == V1_DIGEST
    assert p.SCOPED_PLANS["ht02-mixer-cal-v1"]["title"] == "HT02 Live Calibration v001"
    assert p.SCOPED_PLANS["ht02-mixer-cal-v1"]["start"] == {"normalized": 0.9074999997392297, "db": 3.03476881980896}
    assert p.SCOPED_PLANS["ht02-mixer-cal-v1"]["range"] == (0.80, 0.995)
    assert p.SCOPED_PLANS["ht01-mixer-cal-v1"]["digest"] == HT01_DIGEST


def test_v2_targets_lie_on_the_fader_and_the_curve_endpoints_are_only_a_hypothesis():
    assert all(0.0 < v <= 1.0 for v in p.HT02_V2_SEQUENCE)
    low, high = p.HT02_V2_RANGE
    assert low <= START["normalized"] <= high
    assert set(PRIMARY) >= {low, high} and STAGING[0] < low and STAGING[1] > high
    assert (round(h_db(low), 6), round(h_db(high), 6)) == (-6.579032, 5.452969)


def test_the_v2_plan_itself_grants_no_production_write():
    """Revised by W2 (ADR-056, 2026-12-03): the v002 title now has its own conversion, accepted from run
    ht02v2cal20261203a for [0.58, 0.995] only; the plan's staging points still grant nothing."""
    assert p.conversion_for_scope(TITLE, {"index": 5, "name": "Bass"}) == p.HT02_V2_CONVERSION_ID
    for staging in STAGING:
        with pytest.raises(p.ProtocolError):
            p.set_gain_db_command("ht02v2_db_0000", TITLE, 5, "Bass", staging, h_db(staging), -0.5)
        with pytest.raises(p.ProtocolError):
            p.restore_gain_command("ht02v2_rst_000", TITLE, 5, "Bass", 0.65, h_db(0.65), staging, h_db(staging))
    # v001's production conversion keeps its range: the v2 start is outside it.
    assert not p.conversion_admits(p.HT02_CONVERSION_ID, START["normalized"])


# --- protocol and device -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("plan", [[], {}, None, 7, True, "HT02-MIXER-CAL-V2", "ht02-mixer-cal-v2 "])
def test_malformed_or_near_miss_plan_values_are_invalid_without_host_access(plan):
    d, _ = load_device("v2")
    h = host()
    cmd = probe("ht02v2_plan_00", START, 0)
    cmd["plan"] = plan
    with pytest.raises(p.ProtocolError):
        p.validate_command(cmd)
    assert answer(d, h, {}, cmd)["status"] == "invalid_command"
    assert not h.calls and not h.writes


@pytest.mark.parametrize(
    "field,value",
    [
        ("project_title", p.HT02_TITLE),  # the v001 title under the v2 plan
        ("insert", {"index": 4, "name": "Bass"}),
        ("plan_digest", V1_DIGEST),
        ("plan_digest", HT01_DIGEST),
        ("plan", p.HT02_PLAN_ID),  # v1 ID with the v2 digest and title
        ("step", 60),
        ("step", -1),
        ("step", True),
        ("target_normalized", 0.78),  # v1's staging point
    ],
)
def test_cross_plan_or_off_sequence_commands_are_invalid_without_host_access(field, value):
    d, _ = load_device("v2")
    h = host()
    cmd = probe("ht02v2_bad_000", START, 0)
    cmd[field] = value
    assert answer(d, h, {}, cmd)["status"] == "invalid_command"
    assert not h.calls


def test_v2_restore_and_step_zero_are_bound_to_the_pinned_start():
    assert probe("ht02v2_rst_000", START, "restore")["target_normalized"] == START["normalized"]
    cmd = probe("ht02v2_rst_000", START, "restore")
    cmd["target_normalized"] = p.HT02_START["normalized"]  # the v1 start is not this plan's restoration
    with pytest.raises(p.ProtocolError):
        p.validate_command(cmd)
    with pytest.raises(p.ProtocolError):
        probe("ht02v2_step_00", p.HT02_START, 0)


@pytest.mark.parametrize("kwargs,error", [({"build": "other"}, "uncalibrated_build"), ({"api": 44}, "calibration_api")])
def test_v2_build_and_api_are_checked_before_writing(kwargs, error):
    d, _ = load_device("v2")
    h = host(**kwargs)
    assert answer(d, h, {}, probe("ht02v2_step_00", START, 0))["error"] == error
    assert not h.writes


def test_the_v001_project_cannot_run_the_v2_plan_and_vice_versa():
    """The title selects the plan's project: a v1 project open under a v2 probe (or the reverse) writes nothing."""
    d, _ = load_device("v2")
    v1 = v1_host()
    v1.volumes[5] = START["normalized"]  # even with the v2 start on the fader
    assert answer(d, v1, {}, probe("ht02v2_cross_0", START, 0))["status"] == "identity_mismatch"
    v2 = host()
    v2.volumes[5] = p.HT02_START["normalized"]
    assert answer(d, v2, {}, p.ht02_probe_command("ht02v1_cross_0", p.HT02_START, 0))["status"] == "identity_mismatch"
    assert not v1.writes and not v2.writes


def test_v2_live_start_must_equal_the_pinned_start_exactly():
    d, _ = load_device("v2")
    h = host()
    h.volumes[5] = 0.8540000002831221  # trial001's retained fader, not this plan's start
    result = answer(d, h, {}, probe("ht02v2_step_00", START, 0))
    assert result["status"] == "precondition_failed" and result["error"] == "start_gain"
    assert not h.writes


def test_v2_requires_order_and_a_started_session():
    d, _ = load_device("v2")
    h, history = host(), {}
    for step in (1, "restore"):
        assert (
            answer(d, h, history, probe(f"ht02v2_early_{step}", h.reading(5), step))["status"] == "precondition_failed"
        )
    assert answer(d, h, history, probe("ht02v2_order_0", h.reading(5), 0))["status"] == "applied"
    assert answer(d, h, history, probe("ht02v2_order_2", h.reading(5), 2))["error"] == "calibration_order"
    assert len(h.writes) == 1


def test_v2_staging_primary_and_maximum_land_then_restore_exactly():
    d, _ = load_device("v2")
    h, history = host(), {}
    for step in range(4):  # 0.56 (below the range), 0.58, 1.00 (fader maximum), 0.58
        result = answer(d, h, history, probe(f"ht02v2_step_{step:02d}", h.reading(5), step))
        assert result["status"] == "applied" and result["observed"]["after"]["normalized"] == p.HT02_V2_SEQUENCE[step]
    restore = answer(d, h, history, probe("ht02v2_restore", h.reading(5), "restore"))
    assert restore["status"] == "applied" and h.reading(5) == START
    assert h.writes == [(5, v) for v in (*p.HT02_V2_SEQUENCE[:4], START["normalized"])]


def test_an_uncertain_v2_write_refuses_every_further_v2_write():
    d, _ = load_device("v2")
    h, history = host(), {}
    assert answer(d, h, history, probe("ht02v2_first_0", h.reading(5), 0))["status"] == "applied"
    h.fail_after_set = RuntimeError("may have written")
    failed = probe("ht02v2_fail_01", h.reading(5), 1)
    assert answer(d, h, history, failed)["status"] == "uncertain"
    assert answer(d, h, history, failed)["observed"]["replayed"] is True
    h.fail_after_set = None
    before = len(h.writes)
    assert answer(d, h, history, probe("ht02v2_rst_001", h.reading(5), "restore"))["error"] == "calibration_uncertain"
    assert answer(d, h, history, probe("ht02v2_next_02", h.reading(5), 2))["status"] == "precondition_failed"
    assert answer(d, h, history, probe("ht02v2_again_0", START, 0))["status"] == "precondition_failed"  # no new session
    assert len(h.writes) == before


# --- runner and evaluator ------------------------------------------------------------------------------------------


class Transport:
    def __init__(self, change=None, h=None):
        self.device, _ = load_device("v2")
        self.host, self.history, self.sent, self.change = h or host(), {}, [], change

    def send(self, raw):
        command = p.decode(raw)
        self.sent.append(command)
        if self.change:
            self.change(self, command, raw)
        self.raw = self.device.handle(raw, self.host, self.history)

    def receive(self, timeout_s):
        return self.raw

    def close(self):
        pass


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def run(tmp_path, transport=None, run_id="ht02v2_test_run", log="cal.jsonl", plan=None):
    t = transport or Transport()
    path = tmp_path / log
    result = calibration.run_calibration(t, plan=plan or p.HT02_V2_PLAN_ID, path=path, run_id=run_id, timeout_s=5.0)
    return t, path, result


def test_complete_v2_run_writes_61_times_restores_exactly_and_evaluates(tmp_path):
    t, path, result = run(tmp_path)
    assert result == {"status": "completed", "reason": None, "restored_exact": True}
    assert t.host.reading(5) == START
    assert [c["step"] for c in t.sent if c["type"] == "probe_gain"] == [*range(60), "restore"]
    assert [c["type"] for c in t.sent].count("inspect") == 2 and len(t.host.writes) == 61
    rows = records(path)
    assert rows[0] == {"kind": "plan", "run_id": "ht02v2_test_run", "plan_digest": V2_DIGEST,
                       "plan_json": p.HT02_V2_PLAN_JSON}  # fmt: skip
    verdict = calibration.evaluate_calibration(rows)
    assert verdict["verdict"] == "H_accepted" and verdict["plan"] == p.HT02_V2_PLAN_ID
    assert verdict["range"] == [0.58, 0.995]
    assert calibration.release_evidence(rows, "ht02v2_test_run", result, plan=p.HT02_V2_PLAN_ID)


def test_v2_changed_initial_reading_stops_without_writes(tmp_path):
    t = Transport()
    t.host.volumes[5] = 0.8540000002831221  # trial001's retained fader is not this plan's start
    _, path, result = run(tmp_path, t)
    assert result == {"status": "stopped", "reason": "initial_inspect", "restored_exact": False}
    assert not t.host.writes
    assert calibration.release_evidence(records(path), "ht02v2_test_run", result, plan=p.HT02_V2_PLAN_ID)


def test_v2_wrong_title_stops_at_the_initial_inspection(tmp_path):
    t = Transport(h=host(title=p.HT02_TITLE))
    _, _, result = run(tmp_path, t)
    assert result["reason"] == "initial_inspect" and not t.host.writes


def test_v2_uncertain_reply_stops_without_a_speculative_restore(tmp_path):
    def fail(t, c, raw):
        if c["type"] == "probe_gain" and c["step"] == 9:
            t.host.fail_after_set = RuntimeError("may have written")

    t, path, result = run(tmp_path, Transport(fail))
    assert result == {"status": "stopped", "reason": "unknown_outcome", "restored_exact": False}
    assert [c["step"] for c in t.sent if c["type"] == "probe_gain"] == list(range(10))
    assert not calibration.release_evidence(records(path), "ht02v2_test_run", result, plan=p.HT02_V2_PLAN_ID)


def test_v2_lost_reply_stops_without_restore(tmp_path):
    class Lost(Transport):
        def receive(self, timeout_s):
            return None if self.sent[-1].get("step") == 3 else self.raw

    t, path, result = run(tmp_path, Lost())
    assert result["reason"] == "unknown_outcome" and "restore" not in [c.get("step") for c in t.sent]
    assert not calibration.release_evidence(records(path), "ht02v2_test_run", result, plan=p.HT02_V2_PLAN_ID)


def test_v2_replayed_reply_stops_without_restore(tmp_path):
    def duplicate(t, c, raw):
        if c["type"] == "probe_gain" and c["step"] == 2:
            t.device.handle(raw, t.host, t.history)  # the device has already answered this command ID

    t, path, result = run(tmp_path, Transport(duplicate))
    assert result == {"status": "stopped", "reason": "replayed_reply", "restored_exact": False}
    assert "restore" not in [c.get("step") for c in t.sent]
    assert not calibration.release_evidence(records(path), "ht02v2_test_run", result, plan=p.HT02_V2_PLAN_ID)


def test_v2_evidence_is_never_read_under_another_plan(tmp_path):
    _, path, result = run(tmp_path)
    rows = records(path)
    assert calibration.evaluate_ht01(rows)["verdict"] == "invalid_records"
    assert not calibration.release_evidence(rows, "ht02v2_test_run", result, plan=p.HT02_PLAN_ID)
    for digest in (V1_DIGEST, HT01_DIGEST):
        forged = copy.deepcopy(rows)
        forged[0]["plan_digest"] = digest
        assert calibration.evaluate_calibration(forged)["verdict"] == "invalid_records"


def test_a_reply_from_the_v1_plan_spliced_into_a_v2_log_is_rejected(tmp_path):
    _, v2_path, _ = run(tmp_path)
    v1_transport = Transport(h=v1_host())
    _, v1_path, _ = run(tmp_path, v1_transport, run_id="ht02v2_test_run", log="v1.jsonl", plan=p.HT02_PLAN_ID)
    v2_rows, v1_rows = records(v2_path), records(v1_path)
    position = next(i for i, r in enumerate(v2_rows) if r["kind"] == "exchange" and r["command"].get("step") == 1)
    spliced = copy.deepcopy(v2_rows)
    spliced[position]["reply"] = v1_rows[position]["reply"]
    assert calibration.evaluate_calibration(spliced)["verdict"] == "invalid_records"


def test_existing_v1_evidence_keeps_its_plan_and_range(tmp_path):
    _, path, _ = run(tmp_path, Transport(h=v1_host()), run_id="ht02_test_run", plan=p.HT02_PLAN_ID)
    verdict = calibration.evaluate_calibration(records(path))
    assert verdict["plan"] == p.HT02_PLAN_ID and verdict["range"] == [0.80, 0.995]


def test_truncated_or_altered_v2_log_is_not_accepted(tmp_path):
    _, path, _ = run(tmp_path)
    rows = records(path)
    assert calibration.evaluate_calibration(rows[:-1])["verdict"] == "incomplete"
    altered = copy.deepcopy(rows)
    row = next(r for r in altered if r["kind"] == "exchange" and r["command"].get("step") == 17)
    row["reply"]["observed"]["after"]["db"] += 0.02
    assert calibration.evaluate_calibration(altered)["verdict"] != "H_accepted"


# --- operator helper: plan selection and the one HT02 scope guard --------------------------------------------------


@pytest.fixture
def guards(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "_HELD", [])
    paths = {"ht01": tmp_path / "state" / "ht01" / "guard.json", "ht02": tmp_path / "state" / "ht02" / "guard.json"}
    monkeypatch.setattr(cli, "GUARD_PATH", paths["ht01"], raising=False)
    monkeypatch.setattr(cli, "HT02_GUARD_PATH", paths["ht02"], raising=False)
    return paths


def args(tmp_path, plan="ht02-v2", digest=V2_DIGEST, log="cal.jsonl", run_id="ht02v2_test_run"):
    return ["run", "--plan", plan, "--log", str(tmp_path / log), "--run-id", run_id, "--out", "cmd", "--in", "reply",
            "--authorize-plan-digest", digest]  # fmt: skip


def failing_at(step, h=None):
    def fail(t, c, raw):
        if c["type"] == "probe_gain" and c["step"] == step:
            t.host.fail_after_set = RuntimeError("may have written")

    return Transport(fail, h)


def test_helper_offers_the_v2_plan_without_changing_the_default(tmp_path, monkeypatch, guards):
    seen = []
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: seen.append(1) or Transport())
    assert cli.main(args(tmp_path)) == 0
    assert seen == [1] and not guards["ht02"].exists() and not guards["ht01"].exists()
    assert records(tmp_path / "cal.jsonl")[0]["plan_digest"] == V2_DIGEST
    with pytest.raises(SystemExit):
        cli.main(args(tmp_path, plan="ht02-mixer-cal-v2", log="other.jsonl"))  # only the listed choices


def test_helper_evaluates_a_v2_log(tmp_path, monkeypatch, guards, capsys):
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: Transport())
    assert cli.main(args(tmp_path)) == 0
    capsys.readouterr()
    assert cli.main(["evaluate", "--log", str(tmp_path / "cal.jsonl")]) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["verdict"] == "H_accepted" and out["plan"] == p.HT02_V2_PLAN_ID


@pytest.mark.parametrize("plan,digest", [("ht02-v2", V1_DIGEST), ("ht02-v2", HT01_DIGEST), ("ht02", V2_DIGEST)])
def test_each_plan_needs_its_own_digest(tmp_path, monkeypatch, guards, plan, digest):
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: pytest.fail("opened transport"))
    assert cli.main(args(tmp_path, plan=plan, digest=digest)) == 2
    assert not guards["ht02"].exists() and not (tmp_path / "cal.jsonl").exists()


def test_v2_arms_the_same_ht02_guard_and_names_its_plan(tmp_path, monkeypatch, guards):
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: failing_at(5))
    assert cli.main(args(tmp_path)) == 4
    record = json.loads(guards["ht02"].read_text(encoding="utf-8"))
    assert record["kind"] == "ht02_calibration_guard"
    assert (record["plan_id"], record["plan_digest"]) == (p.HT02_V2_PLAN_ID, V2_DIGEST)
    assert not guards["ht01"].exists()


def test_an_unresolved_v1_attempt_blocks_the_v2_plan(tmp_path, monkeypatch, guards):
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: failing_at(2, v1_host()))
    assert cli.main(args(tmp_path, plan="ht02", digest=V1_DIGEST, log="v1.jsonl", run_id="ht02_test_run")) == 4
    held = guards["ht02"].read_bytes()
    opened = []
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: opened.append(1))
    assert cli.main(args(tmp_path)) == 4
    assert not opened and guards["ht02"].read_bytes() == held and not (tmp_path / "cal.jsonl").exists()


def test_an_unresolved_v2_attempt_blocks_v1_and_a_later_v2_run(tmp_path, monkeypatch, guards):
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: failing_at(7))
    assert cli.main(args(tmp_path)) == 4
    held = guards["ht02"].read_bytes()
    opened = []
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: opened.append(1))
    assert cli.main(args(tmp_path, plan="ht02", digest=V1_DIGEST, log="v1.jsonl", run_id="ht02_test_run")) == 4
    assert cli.main(args(tmp_path, log="again.jsonl", run_id="ht02v2_again_1")) == 4
    assert not opened and guards["ht02"].read_bytes() == held
    assert not (tmp_path / "v1.jsonl").exists() and not (tmp_path / "again.jsonl").exists()


def test_a_v2_stop_with_unknown_outcome_keeps_the_guard_and_is_not_retried(tmp_path, monkeypatch, guards):
    class Lost(Transport):
        def receive(self, timeout_s):
            return None if self.sent[-1].get("step") == 0 else self.raw

    t = Lost()
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: t)
    assert cli.main(args(tmp_path)) == 4
    assert guards["ht02"].exists()
    assert [c.get("step") for c in t.sent if c["type"] == "probe_gain"] == [0]


def test_the_ht01_guard_neither_blocks_nor_is_released_by_v2(tmp_path, monkeypatch, guards):
    guards["ht01"].parent.mkdir(parents=True)
    guards["ht01"].write_text("unresolved HT01 attempt")
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: Transport())
    assert cli.main(args(tmp_path)) == 0
    assert guards["ht01"].read_text() == "unresolved HT01 attempt"
