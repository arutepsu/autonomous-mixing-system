"""Pinned HT02 calibration plan, runner, evaluator and operator guard; fake device and host only, never live evidence."""

import copy
import hashlib
import json

import pytest
from fl_device_support import FakeHost, h_db, load_device

from autonomous_mixing.adapters.fl_studio import calibration
from autonomous_mixing.adapters.fl_studio import protocol as p
from autonomous_mixing.drivers import ht01_calibration as cli

START = {"normalized": 0.9074999997392297, "db": 3.03476881980896}
TITLE = "HT02 Live Calibration v001"
PRIMARY = (0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98, 0.99, 0.995)


def host(**kwargs):
    kwargs.setdefault("curve", lambda v: START["db"] if v == START["normalized"] else h_db(v))
    h = FakeHost(title=TITLE, names=("a", "b", "c", "d", "Bass"), **kwargs)
    h.volumes[5] = START["normalized"]
    return h


def answer(device, h, history, cmd):
    return p.decode(device.handle(p.encode(cmd), h, history))


def probe(cid, expected, step):
    return p.ht02_probe_command(cid, expected, step)


# --- protocol and device -------------------------------------------------------------------------------------------


def test_ht02_plan_is_pinned_and_includes_the_start_in_its_digest():
    assert p.HT02_PLAN_ID == "ht02-mixer-cal-v1"
    assert (p.HT02_TITLE, p.HT02_INSERT, p.HT02_API) == (TITLE, {"index": 5, "name": "Bass"}, 45)
    assert p.HT02_BUILD == "Producer Edition v26.1.7 [build 5654]"
    assert p.HT02_START == START
    assert p.HT02_RANGE == (0.80, 0.995) and p.HT02_PRIMARY == PRIMARY and p.HT02_STAGING == (0.78, 1.0)
    assert p.HT02_SEQUENCE == tuple(v for x in PRIMARY for v in (0.78, x, 1.0, x))
    assert len(p.HT02_SEQUENCE) == 48
    plan = json.loads(p.HT02_PLAN_JSON)
    assert plan["start"] == START and plan["range"] == [0.80, 0.995] and plan["id"] == p.HT02_PLAN_ID
    assert plan["roles"] == ["staging", "primary", "staging", "primary"] * 12
    assert p.HT02_PLAN_DIGEST == hashlib.sha256(p.HT02_PLAN_JSON.encode("ascii")).hexdigest()
    assert p.HT01_PLAN_DIGEST == "c7bcbf4aae3196d6235ffec995c8e0da7481ec9ace9ce8cdc1b31a6838358b39"  # unchanged


def test_every_ht02_target_and_the_start_lie_within_the_fader():
    assert all(0.0 < v <= 1.0 for v in p.HT02_SEQUENCE)
    low, high = p.HT02_RANGE
    assert low <= START["normalized"] <= high
    assert round(h_db(low) - START["db"], 3) == -3.035 and round(h_db(high) - START["db"], 3) == 2.418


@pytest.mark.parametrize(
    "field,value",
    [
        ("project_title", p.HT01_TITLE),
        ("insert", {"index": 4, "name": "Bass"}),
        ("step", True),
        ("step", 48),
        ("target_normalized", 0.81),
        ("plan_digest", p.HT01_PLAN_DIGEST),
        ("plan", p.HT01_PLAN_ID),
        ("plan", "ht02-mixer-cal-v2"),
    ],
)
def test_bad_ht02_commands_refused_without_host_access(field, value):
    d, _ = load_device("v2")
    h = host()
    cmd = probe("ht02_test_000", START, 0)
    cmd[field] = value
    assert answer(d, h, {}, cmd)["status"] == "invalid_command"
    assert not h.calls


@pytest.mark.parametrize("plan", [[], {}, None, 7, True])
@pytest.mark.parametrize("build", [p.ht01_probe_command, p.ht02_probe_command])
def test_malformed_plan_values_are_invalid_commands_without_host_access(plan, build):
    """Review fix: an unhashable or non-text plan is a protocol error, never an uncaught exception in the device."""
    d, _ = load_device("v2")
    h = host()
    cmd = build("ht0x_plan_000", p.HT01_START if build is p.ht01_probe_command else START, 0)
    cmd["plan"] = plan
    with pytest.raises(p.ProtocolError):
        p.validate_command(cmd)
    assert answer(d, h, {}, cmd)["status"] == "invalid_command"
    assert not h.calls and not h.writes


def test_ht02_restore_must_target_the_pinned_start():
    cmd = probe("ht02_test_000", START, "restore")
    assert cmd["target_normalized"] == START["normalized"]
    cmd["target_normalized"] = 0.9
    with pytest.raises(p.ProtocolError):
        p.validate_command(cmd)


def test_ht02_step_zero_requires_the_recorded_start_as_expected():
    with pytest.raises(p.ProtocolError):
        probe("ht02_test_000", {"normalized": 0.9, "db": h_db(0.9)}, 0)
    cmd = probe("ht02_test_000", START, 0)
    cmd["expected"] = {"normalized": 0.9, "db": h_db(0.9)}
    d, _ = load_device("v2")
    h = host()
    assert answer(d, h, {}, cmd)["status"] == "invalid_command"
    assert not h.writes


@pytest.mark.parametrize("kwargs,error", [({"build": "other"}, "uncalibrated_build"), ({"api": 44}, "calibration_api")])
def test_ht02_build_and_api_are_checked_before_writing(kwargs, error):
    d, _ = load_device("v2")
    h = host(**kwargs)
    assert answer(d, h, {}, probe("ht02_test_000", START, 0))["error"] == error
    assert not h.writes


def test_ht02_live_start_must_equal_the_pinned_start():
    d, _ = load_device("v2")
    h = host()
    h.volumes[5] = 0.9
    result = answer(d, h, {}, probe("ht02_test_000", START, 0))
    assert result["status"] == "precondition_failed" and result["error"] == "start_gain"
    assert not h.writes


def test_ht02_requires_order_and_a_started_session():
    d, _ = load_device("v2")
    h, history = host(), {}
    for step in (1, "restore"):
        assert (
            answer(d, h, history, probe("ht02_test_" + str(step), h.reading(5), step))["status"]
            == "precondition_failed"
        )
    assert answer(d, h, history, probe("ht02_order_00", h.reading(5), 0))["status"] == "applied"
    assert answer(d, h, history, probe("ht02_order_02", h.reading(5), 2))["error"] == "calibration_order"
    assert len(h.writes) == 1


def test_ht02_boost_and_cut_probes_land_and_restore_exactly():
    d, _ = load_device("v2")
    h, history = host(), {}
    for step in range(4):  # 0.78 (below the range), 0.80, 1.00 (fader maximum), 0.80
        result = answer(d, h, history, probe(f"ht02_step_{step:03d}", h.reading(5), step))
        assert result["status"] == "applied" and result["observed"]["after"]["normalized"] == p.HT02_SEQUENCE[step]
    assert [w for w in h.writes] == [(5, v) for v in p.HT02_SEQUENCE[:4]]
    restore = answer(d, h, history, probe("ht02_restore_00", h.reading(5), "restore"))
    assert restore["status"] == "applied" and h.reading(5) == START


def test_uncertain_ht02_session_refuses_further_writes():
    d, _ = load_device("v2")
    h, history = host(), {}
    assert answer(d, h, history, probe("ht02_before_0", h.reading(5), 0))["status"] == "applied"
    h.fail_after_set = RuntimeError("may have written")
    failed = probe("ht02_failed_1", h.reading(5), 1)
    assert answer(d, h, history, failed)["status"] == "uncertain"
    assert answer(d, h, history, failed)["observed"]["replayed"] is True
    h.fail_after_set = None
    before = len(h.writes)
    assert answer(d, h, history, probe("ht02_restore_1", h.reading(5), "restore"))["error"] == "calibration_uncertain"
    assert answer(d, h, history, probe("ht02_next_0002", h.reading(5), 2))["status"] == "precondition_failed"
    assert len(h.writes) == before


def test_ht01_and_ht02_device_sessions_are_independent():
    """Progress is keyed by plan: an HT01 session neither starts nor blocks an HT02 one (one device history)."""
    d, _ = load_device("v2")
    history = {}
    h1 = FakeHost(title=p.HT01_TITLE, names=("a", "b", "c", "d", "Bass"),
                  curve=lambda v: p.HT01_START["db"] if v == p.HT01_START["normalized"] else h_db(v))  # fmt: skip
    h1.volumes[5] = p.HT01_START["normalized"]
    h1.fail_after_set = RuntimeError("uncertain HT01 write")
    assert answer(d, h1, history, p.ht01_probe_command("ht01_failed_0", p.HT01_START, 0))["status"] == "uncertain"
    h2 = host()
    assert answer(d, h2, history, probe("ht02_first_00", START, 0))["status"] == "applied"


def test_the_calibration_plan_itself_grants_no_production_write():
    """Revised by S2 (ADR-055): HT02 now has a production conversion, but only for [0.80, 0.995]; the calibration's
    staging points and targets outside the approved range still grant nothing."""
    for staging in p.HT02_STAGING:
        with pytest.raises(p.ProtocolError):
            p.set_gain_db_command("ht02_db_00000", TITLE, 5, "Bass", staging, h_db(staging), -0.5)
        with pytest.raises(p.ProtocolError):
            p.restore_gain_command("ht02_restore_0", TITLE, 5, "Bass", 0.9, h_db(0.9), staging, h_db(staging))
    with pytest.raises(p.ProtocolError):  # +2.5 dB from the start would leave the approved range
        p.set_gain_db_command("ht02_db_00001", TITLE, 5, "Bass", START["normalized"], START["db"], 2.5)


# --- runner and evaluator ------------------------------------------------------------------------------------------


class Transport:
    def __init__(self, change=None):
        self.device, _ = load_device("v2")
        self.host, self.history, self.sent, self.change = host(), {}, [], change

    def send(self, raw):
        command = p.decode(raw)
        self.sent.append(command)
        if self.change:
            self.change(self, command)
        self.raw = self.device.handle(raw, self.host, self.history)

    def receive(self, timeout_s):
        return self.raw

    def close(self):
        pass


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def run(tmp_path, transport=None, run_id="ht02_test_run"):
    t = transport or Transport()
    path = tmp_path / "cal.jsonl"
    result = calibration.run_calibration(t, plan=p.HT02_PLAN_ID, path=path, run_id=run_id, timeout_s=5.0)
    return t, path, result


def test_complete_ht02_run_restores_exactly_and_evaluates(tmp_path):
    t, path, result = run(tmp_path)
    assert result == {"status": "completed", "reason": None, "restored_exact": True}
    assert t.host.reading(5) == START
    assert [c["step"] for c in t.sent if c["type"] == "probe_gain"] == [*range(48), "restore"]
    assert len(t.host.writes) == 49
    rows = records(path)
    assert rows[0] == {"kind": "plan", "run_id": "ht02_test_run", "plan_digest": p.HT02_PLAN_DIGEST,
                       "plan_json": p.HT02_PLAN_JSON}  # fmt: skip
    verdict = calibration.evaluate_calibration(rows)
    assert (
        verdict["verdict"] == "H_accepted" and verdict["range"] == [0.80, 0.995] and verdict["plan"] == p.HT02_PLAN_ID
    )
    assert calibration.release_evidence(rows, "ht02_test_run", result, plan=p.HT02_PLAN_ID)


def test_ht02_changed_initial_reading_stops_without_writes(tmp_path):
    t = Transport()
    t.host.volumes[5] = 0.9
    _, path, result = run(tmp_path, t)
    assert result["reason"] == "initial_inspect" and not t.host.writes
    assert calibration.evaluate_calibration(records(path))["verdict"] != "H_accepted"


def test_ht02_uncertain_reply_stops_without_a_speculative_restore(tmp_path):
    def fail(t, c):
        if c["type"] == "probe_gain" and c["step"] == 5:
            t.host.fail_after_set = RuntimeError("may have written")

    t, path, result = run(tmp_path, Transport(fail))
    assert result == {"status": "stopped", "reason": "unknown_outcome", "restored_exact": False}
    assert [c["step"] for c in t.sent if c["type"] == "probe_gain"] == list(range(6))
    assert not calibration.release_evidence(records(path), "ht02_test_run", result, plan=p.HT02_PLAN_ID)


def test_ht02_lost_reply_stops_without_restore(tmp_path):
    class Lost(Transport):
        def receive(self, timeout_s):
            return None if self.sent[-1].get("step") == 3 else self.raw

    t, _, result = run(tmp_path, Lost())
    assert result["reason"] == "unknown_outcome"
    assert "restore" not in [c.get("step") for c in t.sent]


def test_evaluation_never_mixes_plans(tmp_path):
    _, path, result = run(tmp_path)
    rows = records(path)
    assert calibration.evaluate_ht01(rows)["verdict"] == "invalid_records"
    assert not calibration.release_evidence(rows, "ht02_test_run", result)  # HT01 by default
    forged = copy.deepcopy(rows)
    forged[0]["plan_digest"] = p.HT01_PLAN_DIGEST
    assert calibration.evaluate_calibration(forged)["verdict"] == "invalid_records"


def test_truncated_or_altered_ht02_log_is_not_accepted(tmp_path):
    _, path, _ = run(tmp_path)
    rows = records(path)
    assert calibration.evaluate_calibration(rows[:-1])["verdict"] == "incomplete"
    altered = copy.deepcopy(rows)
    row = next(r for r in altered if r["kind"] == "exchange" and r["command"]["type"] == "probe_gain")
    row["reply"]["observed"]["after"]["db"] += 0.02
    assert calibration.evaluate_calibration(altered)["verdict"] != "H_accepted"


def test_ht01_runner_behaviour_is_unchanged(tmp_path):
    from test_ht01_calibration import Transport as Ht01Transport

    t = Ht01Transport()
    path = tmp_path / "ht01.jsonl"
    result = calibration.run_ht01(t, path=path, run_id="ht01_test_run", timeout_s=5.0)
    assert result["status"] == "completed" and len(t.host.writes) == 37
    assert records(path)[0]["plan_digest"] == p.HT01_PLAN_DIGEST
    assert calibration.evaluate_calibration(records(path))["verdict"] == "H_accepted"


# --- operator helper and the HT02 scope guard ----------------------------------------------------------------------


@pytest.fixture
def guards(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "_HELD", [])
    paths = {"ht01": tmp_path / "state" / "ht01" / "guard.json", "ht02": tmp_path / "state" / "ht02" / "guard.json"}
    monkeypatch.setattr(cli, "GUARD_PATH", paths["ht01"], raising=False)
    monkeypatch.setattr(cli, "HT02_GUARD_PATH", paths["ht02"], raising=False)
    return paths


def ht02_args(tmp_path, log="cal.jsonl", run_id="ht02_test_run"):
    return ["run", "--plan", "ht02", "--log", str(tmp_path / log), "--run-id", run_id, "--out", "cmd", "--in", "reply",
            "--authorize-plan-digest", p.HT02_PLAN_DIGEST]  # fmt: skip


def test_operator_runs_ht02_and_releases_only_its_guard(tmp_path, monkeypatch, guards, capsys):
    t = Transport()
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: t)
    assert cli.main(ht02_args(tmp_path)) == 0
    assert not guards["ht02"].exists() and not guards["ht01"].exists()
    assert cli.main(["evaluate", "--log", str(tmp_path / "cal.jsonl")]) == 0
    assert "H_accepted" in capsys.readouterr().out


def test_ht02_digest_is_required_for_the_ht02_plan(tmp_path, monkeypatch, guards):
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: pytest.fail("opened transport"))
    a = ht02_args(tmp_path)
    a[-1] = p.HT01_PLAN_DIGEST
    assert cli.main(a) == 2
    assert not guards["ht02"].exists()


def test_unresolved_ht02_attempt_blocks_any_later_ht02_run(tmp_path, monkeypatch, guards):
    def fail(t, c):
        if c["type"] == "probe_gain" and c["step"] == 2:
            t.host.fail_after_set = RuntimeError("may have written")

    t = Transport(fail)
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: t)
    assert cli.main(ht02_args(tmp_path)) == 4
    assert guards["ht02"].exists()
    opened = []
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: opened.append(1))
    assert cli.main(ht02_args(tmp_path, log="other.jsonl", run_id="ht02_other_run")) == 4
    assert not opened and not (tmp_path / "other.jsonl").exists()


def test_ht02_guard_does_not_depend_on_plan_digest_run_or_log(tmp_path, monkeypatch, guards):
    """Any record at the HT02 scope path blocks, whatever plan version, digest, run ID or log it names."""
    guards["ht02"].parent.mkdir(parents=True)
    guards["ht02"].write_text(json.dumps({"kind": "ht02_calibration_guard", "plan_id": "ht02-mixer-cal-v0",
                                          "plan_digest": "0" * 64, "run_id": "unrelated", "log": "elsewhere"}))  # fmt: skip
    opened = []
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: opened.append(1))
    assert cli.main(ht02_args(tmp_path)) == 4
    assert not opened


def test_a_revised_ht02_digest_cannot_bypass_an_unresolved_attempt(tmp_path, monkeypatch, guards):
    def fail(t, c):
        if c["type"] == "probe_gain" and c["step"] == 2:
            t.host.fail_after_set = RuntimeError("may have written")

    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: Transport(fail))
    assert cli.main(ht02_args(tmp_path)) == 4
    held = guards["ht02"].read_bytes()
    monkeypatch.setattr(cli.protocol, "HT02_PLAN_DIGEST", "f" * 64)  # a revised plan version
    opened = []
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: opened.append(1))
    a = ht02_args(tmp_path, log="revised.jsonl", run_id="ht02_revised_1")
    a[-1] = "f" * 64
    assert cli.main(a) == 4
    assert not opened and guards["ht02"].read_bytes() == held and not (tmp_path / "revised.jsonl").exists()


def test_ht01_and_ht02_guards_are_independent(tmp_path, monkeypatch, guards):
    from test_ht01_calibration import Transport as Ht01Transport

    guards["ht01"].parent.mkdir(parents=True)
    guards["ht01"].write_text("unresolved HT01 attempt")
    t = Transport()
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: t)
    assert cli.main(ht02_args(tmp_path)) == 0
    assert guards["ht01"].read_text() == "unresolved HT01 attempt"
    guards["ht01"].unlink()
    guards["ht02"].parent.mkdir(parents=True, exist_ok=True)
    guards["ht02"].write_text("unresolved HT02 attempt")
    t1 = Ht01Transport()
    monkeypatch.setattr(cli, "WinMMTransport", lambda *a: t1)
    ht01 = ["run", "--log", str(tmp_path / "ht01.jsonl"), "--run-id", "ht01_test_run", "--out", "cmd", "--in", "reply",
            "--authorize-plan-digest", p.HT01_PLAN_DIGEST]  # fmt: skip
    assert cli.main(ht01) == 0
    assert guards["ht02"].read_text() == "unresolved HT02 attempt"


def test_ht01_guard_location_is_unchanged():
    import importlib
    import os

    module = importlib.reload(cli)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        assert str(module.GUARD_PATH).endswith(
            os.path.join("autonomous-mixing-system", "ht01", "ht01-calibration.guard.json")
        )
        assert str(module.HT02_GUARD_PATH).endswith(
            os.path.join("autonomous-mixing-system", "ht02", "ht02-calibration.guard.json")
        )
