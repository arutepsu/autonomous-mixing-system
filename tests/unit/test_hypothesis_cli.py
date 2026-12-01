"""Increment B2 (ADR-051): the run file's explicit diagnosis mode through ``main``; only external transports simulated.

Real preparation, measurement, diagnosis, audit, admission, verification and recovery over synthetic numerical WAVs (unit-test
data only). A hypothesis is informational in every output; an action rests on a producer-approved objective and is an
engineering action. No model is required to propose anything. No provider call, MIDI device or DAW export.
"""

import json
import re

import pytest
from agent_runtime_support import Setup, harness_approval
from run_config_support import run_config_data
from test_claude_decision_maker import ABSTAIN, NO_CHANGE
from test_daw_cli_continue import (
    ATTESTATION,
    OPERATOR,
    awaiting,
    child,
    export,
    gain_writes,
    proceed,
    restores,
)
from test_daw_cli_start import DB, NORMALIZED, RUN, assert_factual, assert_nothing_created, make_env, start, stores
from test_hypothesis_runtime import objective_reply, scripted, stem_guarded

from autonomous_mixing.adapters.journal.record_codec import encode
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal
from autonomous_mixing.core.records.provider_run import DawAgentBinding, DawHypothesisAgentBinding
from autonomous_mixing.drivers.cli import main
from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config

SCREENED, HYPOTHESES = "screened", "interaction_hypotheses"
BOTH = pytest.mark.parametrize("mode", [SCREENED, HYPOTHESES])
ACCEPT = (NORMALIZED, DB)
INFORMATIONAL = "interaction hypotheses in this run are informational: not diagnosed faults and never an action basis"
ENGINEERING = "objective-driven engineering action toward a producer-approved measured objective"


def schema3(setup, mode, **changes):
    data = run_config_data(setup)
    data.update(schema=3, diagnosis_mode=mode, objective_approvals=[encode(a) for a in setup.approvals])
    data.update(changes)
    return data


def environment(tmp_path, monkeypatch, mode, *, objective=True, gains=(0.0,), prepare=None):
    setup = Setup(tmp_path, approvals=(harness_approval(),) if objective else (), gains=gains)
    if prepare is not None:
        prepare(setup)
    return make_env(tmp_path, monkeypatch, setup=setup, data=schema3(setup, mode))


def binding(env):
    store = SqliteRunJournal.open_read_only(env.setup.config.store_path(RUN))
    try:
        return store.snapshot().value.events[0].payload.provider_binding
    finally:
        store.close()


def status(env, capsys):
    capsys.readouterr()
    main(["daw", "status", "--config", str(env.tool), "--run-id", RUN, "--json"])
    return json.loads(capsys.readouterr().out)


# --- the run file ---------------------------------------------------------------------------------------------------------


@BOTH
@pytest.mark.parametrize("approved", [True, False])
def test_schema_3_declares_the_mode_and_the_possibly_empty_approvals(tmp_path, mode, approved):
    setup = Setup(tmp_path, approvals=(harness_approval(),) if approved else ())
    path = tmp_path / "run.json"
    path.write_text(json.dumps(schema3(setup, mode)), encoding="utf-8")
    loaded = load_run_config(path, setup.config)
    assert loaded.diagnosis_mode == mode and loaded.objective_approvals == setup.approvals


@pytest.mark.parametrize("schema", [1, 2])
def test_older_schemas_stay_screened_and_load_exactly_as_before(tmp_path, schema):
    setup = Setup(tmp_path)
    data = run_config_data(setup)
    data.update({"schema": 2, "objective_approvals": []} if schema == 2 else {})
    path = tmp_path / "run.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    old = load_run_config(path, setup.config)
    assert old.diagnosis_mode == SCREENED
    path.write_text(json.dumps(schema3(setup, SCREENED)), encoding="utf-8")
    assert load_run_config(path, setup.config) == old  # an explicit screened selection declares the same run


def without(data, key):
    return {k: v for k, v in data.items() if k != key}


INVALID = {
    "mode missing": (lambda d: without(d, "diagnosis_mode"), "diagnosis_mode"),
    "mode null": (lambda d: {**d, "diagnosis_mode": None}, "diagnosis_mode"),
    "mode unknown": (lambda d: {**d, "diagnosis_mode": "hypotheses"}, "diagnosis_mode"),
    "mode casing": (lambda d: {**d, "diagnosis_mode": "Screened"}, "diagnosis_mode"),
    "mode padded": (lambda d: {**d, "diagnosis_mode": "screened "}, "diagnosis_mode"),
    "mode empty": (lambda d: {**d, "diagnosis_mode": ""}, "diagnosis_mode"),
    "mode boolean": (lambda d: {**d, "diagnosis_mode": True}, "diagnosis_mode"),
    "mode list": (lambda d: {**d, "diagnosis_mode": [HYPOTHESES]}, "diagnosis_mode"),
    "approvals missing": (lambda d: without(d, "objective_approvals"), "objective_approvals: missing (required by schema 3"),
    "approvals null": (lambda d: {**d, "objective_approvals": None}, "objective_approvals"),
    "approvals duplicated": (
        lambda d: {**d, "objective_approvals": [encode(harness_approval())] * 2}, "objective_approvals"),
    "unknown key": (lambda d: {**d, "test_mode": True}, "test_mode"),
    "schema 1 with a mode": (lambda d: {**without(d, "objective_approvals"), "schema": 1}, "diagnosis_mode: not allowed in schema 1"),
    "schema 2 with a mode": (lambda d: {**d, "schema": 2}, "diagnosis_mode: not allowed in schema 2"),
    "schema 2 with the screened mode": (lambda d: {**d, "schema": 2, "diagnosis_mode": SCREENED}, "diagnosis_mode: not allowed in schema 2"),
    "schema 4": (lambda d: {**d, "schema": 4}, "schema"),
    "schema true": (lambda d: {**d, "schema": True}, "schema"),
    "schema text": (lambda d: {**d, "schema": "3"}, "schema"),
}  # fmt: skip


@pytest.mark.parametrize("case", sorted(INVALID))
def test_an_invalid_selection_is_a_configuration_error_before_any_effect(tmp_path, monkeypatch, capsys, case):
    change, key = INVALID[case]
    setup = Setup(tmp_path)
    data = change(schema3(setup, HYPOTHESES))
    env = make_env(tmp_path, monkeypatch, setup=setup, data=data)
    with pytest.raises(ConfigError, match=re.escape(key)):
        load_run_config(env.run, setup.config)
    assert start(env, accept=ACCEPT) == 2
    captured = capsys.readouterr()
    assert key in captured.err and captured.out == ""
    assert_nothing_created(env, fl_journal=False)
    assert env.world.opened == 0 and env.provider.calls == []


@pytest.mark.parametrize("command", ["start", "continue"])
def test_no_command_takes_a_mode_option(tmp_path, monkeypatch, capsys, command):
    env = environment(tmp_path, monkeypatch, SCREENED)
    if command == "start":
        assert start(env, "--diagnosis-mode", HYPOTHESES, accept=ACCEPT) == 2
    else:
        assert proceed(env, export_id="x", extra=("--diagnosis-mode", HYPOTHESES)) == 2
    assert_nothing_created(env, fl_journal=False)


def test_a_failed_selection_does_not_fall_back_to_the_screened_rule(tmp_path, monkeypatch, capsys):
    env = make_env(tmp_path, monkeypatch, setup=(setup := Setup(tmp_path)), data=schema3(setup, "unsupported"))
    assert start(env, accept=ACCEPT) == 2
    assert stores(env) == []


# --- start ------------------------------------------------------------------------------------------------------------------


@BOTH
def test_start_forwards_the_declared_mode_to_the_existing_runtime(tmp_path, monkeypatch, capsys, mode):
    env = environment(tmp_path, monkeypatch, mode)
    assert start(env, accept=ACCEPT) == 0
    out = capsys.readouterr().out
    assert out.startswith("SUSPENDED") and ENGINEERING in out
    assert type(binding(env)) is (DawHypothesisAgentBinding if mode == HYPOTHESES else DawAgentBinding)
    (packet,) = env.provider.calls
    candidates, hypotheses = (packet["diagnosis"][k] for k in ("problem_candidates", "interaction_hypotheses"))
    assert (len(candidates), len(hypotheses)) == ((0, 1) if mode == HYPOTHESES else (1, 0))
    assert (INFORMATIONAL in out) is (mode == HYPOTHESES)
    assert gain_writes(env) == 1
    assert status(env, capsys)["provider"]["diagnosis_mode"] == mode


@pytest.mark.parametrize("reply, first", [(ABSTAIN, "ABSTAINED: insufficient_evidence"),
                                          (NO_CHANGE, "ABSTAINED: no_change_proposed")])  # fmt: skip
def test_a_hypothesis_run_without_an_objective_may_keep_the_state_or_abstain(
    tmp_path, monkeypatch, capsys, reply, first
):
    env = environment(tmp_path, monkeypatch, HYPOTHESES, objective=False)
    scripted(env.setup, reply)
    assert start(env, accept=ACCEPT) == 0  # a normal recorded outcome
    out = capsys.readouterr().out
    assert out.startswith(first) and INFORMATIONAL in out
    assert ENGINEERING not in out and "ACCEPTED" not in out
    (packet,) = env.provider.calls
    assert not packet["decision_options"]["propose_action"]["available"]
    assert not packet["decision_options"]["propose_objective_action"]["available"]
    assert gain_writes(env) == 0 and restores(env) == 0 and list((tmp_path / "exports").iterdir()) == []


def test_an_approved_objective_does_not_require_an_action_either(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, HYPOTHESES)
    scripted(env.setup, ABSTAIN)
    assert start(env, accept=ACCEPT) == 0
    out = capsys.readouterr().out
    assert out.startswith("ABSTAINED") and INFORMATIONAL in out and ENGINEERING not in out
    assert env.provider.calls[0]["decision_options"]["propose_objective_action"]["available"]
    assert gain_writes(env) == 0


def test_a_forged_hypothesis_action_is_refused_without_a_write(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, HYPOTHESES)

    def forged(packet):
        (hypothesis,) = packet["diagnosis"]["interaction_hypotheses"]
        reply = objective_reply(packet, type="propose_action", evidence_refs=hypothesis["evidence_refs"])
        del reply["addressed_objective"]
        return {**reply, "addressed_problem_candidates": [hypothesis["alias"]]}

    scripted(env.setup, forged)
    assert start(env, accept=ACCEPT) == 0
    out = capsys.readouterr().out
    assert out.startswith("FAILED: decision_failed") and "not an action basis" in out
    assert len(env.provider.calls) == 1 and gain_writes(env) == 0


# --- continue: the recorded mode only ----------------------------------------------------------------------------------------


@BOTH
@pytest.mark.parametrize("run_file", ["kept", "removed", "other mode"])
def test_continue_follows_the_recorded_mode_whatever_the_run_file_says(tmp_path, monkeypatch, capsys, mode, run_file):
    env = environment(tmp_path, monkeypatch, mode)
    assert start(env, accept=ACCEPT) == 0
    recorded, calls = binding(env), len(env.provider.calls)
    if run_file == "removed":
        env.run.unlink()
    elif run_file == "other mode":
        other = SCREENED if mode == HYPOTHESES else HYPOTHESES
        env.run.write_text(json.dumps(schema3(env.setup, other)), encoding="utf-8")
    export(env)
    capsys.readouterr()
    assert proceed(env) == 0
    out = capsys.readouterr().out
    assert out.startswith("ACCEPTED") and ENGINEERING in out and "engineering criteria only" in out
    assert (INFORMATIONAL in out) is (mode == HYPOTHESES)
    assert binding(env) == recorded and status(env, capsys)["provider"]["diagnosis_mode"] == mode
    assert len(env.provider.calls) == calls == 1 and gain_writes(env) == 1


@BOTH
def test_continue_refuses_a_run_configuration_option(tmp_path, monkeypatch, capsys, mode):
    env = environment(tmp_path, monkeypatch, mode)
    assert start(env, accept=ACCEPT) == 0
    assert proceed(env, extra=("--run-config", str(env.run))) == 2 and gain_writes(env) == 1


def test_a_rejected_export_is_restored_and_the_next_round_is_still_informational(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, HYPOTHESES, gains=(-1.0, 0.0), prepare=stem_guarded)
    assert start(env, accept=ACCEPT) == 0
    first = awaiting(env).request.export_id
    export(env)
    capsys.readouterr()
    assert proceed(env) == 0
    out = capsys.readouterr().out
    assert out.startswith("SUSPENDED") and INFORMATIONAL in out and ENGINEERING in out
    assert restores(env) == 1 and awaiting(env).request.export_id != first
    assert len(env.provider.calls) == 2 and env.provider.calls[1]["diagnosis"]["problem_candidates"] == []
    export(env)
    assert proceed(env) == 0
    assert capsys.readouterr().out.startswith("ACCEPTED") and gain_writes(env) == 2


def test_a_duplicate_continuation_of_a_hypothesis_run_is_refused(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, HYPOTHESES)
    assert start(env, accept=ACCEPT) == 0
    export_id = awaiting(env).request.export_id
    export(env)
    assert proceed(env) == 0
    capsys.readouterr()
    assert proceed(env, export_id=export_id) == 4
    assert "finished" in capsys.readouterr().err
    assert len(env.provider.calls) == 1 and gain_writes(env) == 1


def test_a_new_process_continues_a_hypothesis_run_without_resending(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, HYPOTHESES)
    assert start(env, accept=ACCEPT) == 0
    export_id = awaiting(env).request.export_id
    export(env)
    argv = ["daw", "continue", "--config", str(env.tool), "--run-id", RUN, "--export-id", export_id,
            "--operator", OPERATOR, "--attestation", ATTESTATION]  # fmt: skip
    done = child(tmp_path, argv)
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("ACCEPTED") and INFORMATIONAL in done.stdout and ENGINEERING in done.stdout
    assert not (tmp_path / "provider_calls.json").exists()  # the new process made no decision call
    assert len(json.loads((tmp_path / "host.json").read_text())["writes"]) == 1
    again = child(tmp_path, argv)
    assert again.returncode == 4 and "finished" in again.stderr


# --- labels -------------------------------------------------------------------------------------------------------------------


def test_the_hypothesis_labels_claim_no_fault_correction_or_improvement(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, HYPOTHESES)
    assert start(env, accept=ACCEPT) == 0
    suspended = capsys.readouterr().out
    export(env)
    assert proceed(env) == 0
    for out in (suspended, capsys.readouterr().out):
        assert_factual(out)
        text = out.replace(str(tmp_path), "").replace(INFORMATIONAL, "").replace("not a masking correction", "")
        text = text.replace("not a diagnosed-problem correction", "").replace(
            "not evidence of perceptual improvement", ""
        )
        for claim in ("fault", "correction", "improve", "masking", "hypothes"):
            assert claim not in text.lower(), claim


def test_the_start_help_names_the_accepted_run_file_schemas(capsys):
    with pytest.raises(SystemExit):
        main(["daw", "start", "--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "schemas 1 to 4" in text and "--diagnosis-mode" not in text
