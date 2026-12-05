"""F2 configuration and audited-request tests; synthetic audio, fake provider and fake FL only."""

import json
from dataclasses import replace

import pytest
from agent_runtime_support import UTC, Setup, provider_config
from run_config_support import run_config_data
from test_claude_decision_maker import ABSTAIN, NO_CHANGE
from test_daw_cli_continue import export, gain_writes, proceed
from test_daw_cli_start import DB, NORMALIZED, RUN, make_env, start
from test_exploratory_core import first_situation
from test_exploratory_interface import exploratory, trial
from test_hypothesis_runtime import reopen, scripted, writes

from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, SYSTEM, build_claude_request
from autonomous_mixing.adapters.decision_agent.response import RESPONSE_SCHEMA, response_schema_for
from autonomous_mixing.core.records.run_report import RunSuspended
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.core.records.verification import ExploratoryFeedbackCriteria
from autonomous_mixing.drivers.cli import main
from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config


def feedback(setup, **guards):
    setup = exploratory(setup, **guards)
    original = setup.request

    def request(plan, diagnostics):
        q = original(plan, diagnostics)
        criteria = ExploratoryFeedbackCriteria(**vars(q.configuration.criteria))
        limits = replace(q.configuration.budget_limits, max_decision_calls=3, max_attempts=2, max_daw_writes=2)
        return replace(q, configuration=replace(q.configuration, criteria=criteria, budget_limits=limits))

    setup.request = request
    return setup


def data(setup, mode="screened"):
    return {**run_config_data(setup), "schema": 5, "diagnosis_mode": mode}


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_schema5_selects_feedback_and_preserves_explicit_budgets(tmp_path, mode):
    setup = feedback(Setup(tmp_path))
    path = tmp_path / "run.json"
    path.write_text(json.dumps(data(setup, mode)), encoding="utf-8")
    loaded = load_run_config(path, setup.config)
    assert type(loaded.run["criteria"]) is ExploratoryFeedbackCriteria and loaded.diagnosis_mode == mode
    assert loaded.run["budget_limits"].max_decision_calls == 3 and loaded.run["budget_limits"].max_attempts == 2
    assert (
        type(loaded.provisional_request(setup.request_id, setup.config).configuration.criteria)
        is ExploratoryFeedbackCriteria
    )


@pytest.mark.parametrize("schema", [1, 2, 3, 4])
def test_old_schemas_refuse_new_criteria(tmp_path, schema):
    setup = feedback(Setup(tmp_path))
    d = data(setup)
    d["schema"] = schema
    if schema in (1, 2):
        d.pop("diagnosis_mode")
    if schema in (2, 3):
        d["objective_approvals"] = []
    path = tmp_path / "run.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(ConfigError, match="run.criteria"):
        load_run_config(path, setup.config)


@pytest.mark.parametrize(
    "change,reason",
    [
        (lambda d: {**d, "objective_approvals": []}, "objective_approvals"),
        (lambda d: {k: v for k, v in d.items() if k != "diagnosis_mode"}, "diagnosis_mode"),
        (lambda d: {**d, "diagnosis_mode": "automatic"}, "diagnosis_mode"),
        (lambda d: {**d, "feedback": True}, "feedback"),
        (lambda d: {**d, "schema": True}, "schema"),
    ],
)
def test_invalid_schema5_refused_before_any_external_construction(tmp_path, monkeypatch, change, reason, capsys):
    setup = feedback(Setup(tmp_path))
    env = make_env(tmp_path, monkeypatch, setup=setup, data=change(data(setup)))
    assert start(env, accept=(NORMALIZED, DB)) == 2
    assert reason in capsys.readouterr().err
    assert env.constructed == [] and env.world.opened == 0 and setup.provider.calls == []
    assert not setup.config.store_path(RUN).exists()


def test_schema5_requires_exact_feedback_criteria(tmp_path):
    setup = exploratory(Setup(tmp_path))
    path = tmp_path / "run.json"
    path.write_text(json.dumps(data(setup)), encoding="utf-8")
    with pytest.raises(ConfigError, match="run.criteria"):
        load_run_config(path, setup.config)


def test_feedback_packet_is_versioned_and_describes_real_round_semantics():
    s = first_situation()
    s = replace(s, criteria=ExploratoryFeedbackCriteria(**vars(s.criteria)))
    q = build_claude_request(s, config=provider_config(), exchange_id="x", requested_at=UTC)
    doc = json.loads(q.packet.payload)
    assert q.packet.schema.version == "7" and doc["schema"] == ["autonomous_mixing.decision_packet", "7"]
    mode = doc["exploratory_feedback"]
    assert mode["mode"] == "bounded_feedback" and mode["retention"] == "technical_only"
    assert "absolute" in mode["gain_coordinate"] and "not added" in mode["gain_coordinate"]
    assert "current" in mode["after_retention"] and "history" in mode["after_retention"]
    assert "no further" in mode["exhausted_execution_budget"]
    assert "stop" in mode["unchanged_gain"] and "stop" in mode["failed_candidate"]
    assert json.loads(q.request_text)["system"] == SYSTEM and PROMPT.version == "7" and RESPONSE_SCHEMA.version == "4"
    assert response_schema_for(q.packet)["$id"] == "autonomous_mixing.decision_response@4"


def test_ordinary_request_stays_byte_identical_to_f1_pin():
    q = build_claude_request(first_situation(), config=provider_config(), exchange_id="compatibility", requested_at=UTC)
    assert q.request_sha256 == "86afc325078a6dd73e59acc7275db50a865e8753328110c94f0be872224d3fee"
    assert q.packet.schema.version == "6" and "exploratory_feedback" not in json.loads(q.packet.payload)


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_owned_runtime_reopens_twice_and_sends_current_measurements_and_history(tmp_path, mode):
    setup = feedback(Setup(tmp_path, diagnosis_mode=mode))
    scripted(setup, trial(0.0), trial(-1.0), NO_CHANGE)
    with setup.create() as runtime:
        first = runtime.start()
    assert isinstance(first, RunSuspended)
    with reopen(setup) as runtime:
        second = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert isinstance(second, RunSuspended)
    with reopen(setup) as runtime:
        final = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert final.authoritative.sequence == 2 and final.final_run.termination_reason is R.NO_CHANGE_PROPOSED
    assert len(writes(setup)) == 2 and len(setup.provider.calls) == 3
    assert [len(p["history"]) for p in setup.provider.calls] == [0, 1, 2]
    assert all(
        p["schema"][1] == "7" and p["exploratory_feedback"]["mode"] == "bounded_feedback" for p in setup.provider.calls
    )
    editable = [
        next(t for t in p["tracks"] if not t["protected"])["current_application_gain_db"] for p in setup.provider.calls
    ]
    assert editable == [2.0, 0.0, -1.0]
    measured = []
    for packet in setup.provider.calls:
        track = next(t["alias"] for t in packet["tracks"] if not t["protected"])
        peak = next(
            o
            for o in packet["observations"]
            if o["metric"][0] == "audio.sample_peak_dbfs" and o["scope"]["tracks"] == [track]
        )
        measured.append(peak["result"]["value"])
    assert measured[1] - measured[0] == pytest.approx(-2.0, abs=0.05)
    assert measured[2] - measured[1] == pytest.approx(-1.0, abs=0.05)


@pytest.mark.parametrize("reply,reason", [(NO_CHANGE, R.NO_CHANGE_PROPOSED), (ABSTAIN, R.INSUFFICIENT_EVIDENCE)])
def test_feedback_no_change_and_abstention_are_normal(tmp_path, reply, reason):
    setup = feedback(Setup(tmp_path))
    scripted(setup, reply)
    with setup.create() as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is reason
    assert not writes(setup) and len(setup.provider.calls) == 1


@pytest.mark.parametrize("format", ["plain", "json"])
def test_cli_continue_uses_stored_mode_after_run_file_removed(tmp_path, monkeypatch, capsys, format):
    setup = feedback(Setup(tmp_path))
    scripted(setup, trial(0.0), trial(-1.0), NO_CHANGE)
    env = make_env(tmp_path, monkeypatch, setup=setup, data=data(setup))
    assert start(env, accept=(NORMALIZED, DB)) == 0
    assert "exploratory feedback" in capsys.readouterr().out
    env.run.unlink()
    export(env)
    assert proceed(env) == 0
    export(env)
    assert proceed(env) == 0
    text = capsys.readouterr().out
    assert "no claim that the mix improved" in text and gain_writes(env) == 2
    assert len(setup.provider.calls) == 3
    args = ["daw", "status", "--config", str(env.tool), "--run-id", RUN]
    if format == "json":
        args.append("--json")
    assert main(args) == 4  # status preserves the existing unverified-provider-evidence exit
    shown = capsys.readouterr().out
    if format == "json":
        assert json.loads(shown)["exploratory_feedback"]["mode"] == "bounded_feedback"
    else:
        assert "exploratory feedback" in shown


def test_final_provider_proposal_is_recorded_but_execution_is_budget_blocked(tmp_path):
    setup = feedback(Setup(tmp_path))
    scripted(setup, trial(0.0), trial(-1.0), trial(-2.0))
    with setup.create() as runtime:
        first = runtime.start()
    assert isinstance(first, RunSuspended)
    with reopen(setup) as runtime:
        second = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert isinstance(second, RunSuspended)
    with reopen(setup) as runtime:
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert report.final_run.termination_reason is R.ATTEMPT_LIMIT
    assert len(writes(setup)) == 2 and len(setup.provider.calls) == 3
    assert setup.provider.calls[-1]["budget"]["remaining"]["attempts"] == 0
    assert setup.provider.calls[-1]["exploratory_feedback"]["mode"] == "bounded_feedback"


def test_a_provider_noop_stops_without_an_additional_device_write(tmp_path):
    setup = feedback(Setup(tmp_path))
    scripted(setup, trial(0.0), trial(0.0))
    with setup.create() as runtime:
        first = runtime.start()
    assert isinstance(first, RunSuspended)
    with reopen(setup) as runtime:
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert report.final_run.termination_reason is R.EXPLORATORY_GAIN_UNCHANGED
    assert len(setup.provider.calls) == 2 and len(writes(setup)) == 1


def test_feedback_guard_rejection_stops_instead_of_sending_another_provider_call(tmp_path):
    setup = feedback(Setup(tmp_path), master_delta=0.01)
    scripted(setup, trial(-1.0))
    with setup.create() as runtime:
        first = runtime.start()
    assert isinstance(first, RunSuspended)
    with reopen(setup) as runtime:
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert report.final_run.termination_reason is R.EXPLORATORY_CANDIDATE_REJECTED
    assert report.authoritative.sequence == 0 and len(writes(setup, "restore_gain")) == 1
    assert len(setup.provider.calls) == 1


def test_a_noop_outside_static_permission_is_recorded_without_a_phantom_attempt(tmp_path):
    setup = feedback(Setup(tmp_path))
    scripted(setup, trial(2.0), NO_CHANGE)
    with setup.create() as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is R.NO_CHANGE_PROPOSED
    assert not writes(setup) and len(setup.provider.calls) == 2
    assert report.final_run.usage.attempts == 0
    from autonomous_mixing.core.records.feedback import ActionFeedbackDisposition, DecisionFeedback

    first = next(e.payload for e in report.trace.events if isinstance(e.payload, DecisionFeedback))
    assert first.outcome.disposition is ActionFeedbackDisposition.NOT_EXECUTED
    assert first.outcome.attempt_id is None and first.outcome.reason_code == "out_of_bounds"


def test_a_noop_blocked_by_evidence_is_recorded_without_an_attempt(monkeypatch):
    from test_exploratory_feedback import explore, harness, request

    from autonomous_mixing.core.admission.decision_gate import assess_decision
    from autonomous_mixing.core.records.observation import Unavailable

    real = assess_decision

    def blocked(s, response, objectives=()):
        return real(
            replace(s, observations=tuple(replace(o, result=Unavailable("scripted")) for o in s.observations)),
            response,
            objectives,
        )

    monkeypatch.setattr("autonomous_mixing.core.loop.decision_round.assess_decision", blocked)
    h = harness(explore(0.0), request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.INSUFFICIENT_EVIDENCE
    assert report.final_run.usage.attempts == 0 and not h.renderer.requests
    from autonomous_mixing.core.records.feedback import ActionFeedbackDisposition, DecisionFeedback

    entry = next(e.payload for e in report.trace.events if isinstance(e.payload, DecisionFeedback))
    assert entry.outcome.disposition is ActionFeedbackDisposition.NOT_EXECUTED and entry.outcome.attempt_id is None
