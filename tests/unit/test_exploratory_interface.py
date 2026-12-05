"""E1 (ADR-052): the exploratory option in packet, prompt, schema and parser, and the whole path through the DAW runtime and
``main``. Real internal components over synthetic WAVs; only provider and FL transports are labelled doubles.

The existing DAW profile stays cut-only: a boost is refused there without a write (bidirectional control is E3).
"""

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from agent_runtime_support import SPAN, Setup, harness_approval, provider_config
from agent_runtime_support import UTC as FIXTURE_UTC
from masking_support import Tokens
from run_config_support import run_config_data
from test_claude_decision_maker import ABSTAIN, NO_CHANGE
from test_daw_cli_continue import awaiting, export, gain_writes, proceed, restores
from test_daw_cli_start import DB, NORMALIZED, RUN, assert_factual, assert_nothing_created, make_env, start
from test_exploratory_core import explore
from test_hypothesis_runtime import payloads, reopen, rewrite, scripted, writes

from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, SYSTEM, build_claude_request
from autonomous_mixing.adapters.decision_agent.request import PACKET_SCHEMA
from autonomous_mixing.adapters.decision_agent.response import (
    RESPONSE_JSON_SCHEMA,
    RESPONSE_SCHEMA,
    ResponseLimits,
    parse_decision_response,
    response_schema_for,
)
from autonomous_mixing.adapters.journal.record_codec import encode
from autonomous_mixing.core.records.decision import ProposeExploratoryAction
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
from autonomous_mixing.core.records.decision_gate import ReadyForAdmission
from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId, VersionRef
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, Success
from autonomous_mixing.core.records.run import RunOutcome
from autonomous_mixing.core.records.run_report import RunReport, RunSuspended
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.core.records.verification import (
    AbsoluteGuard,
    AcceptanceCriteria,
    ComparisonOperator,
    ExploratoryCriteria,
    TargetStatus,
    VerificationResult,
)
from autonomous_mixing.drivers.agent_runtime import RuntimeRefusal
from autonomous_mixing.drivers.cli import main
from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config

BOTH = pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
ACCEPT = (NORMALIZED, DB)
RETAINED = "technically accepted exploratory candidate"
TRIAL = "exploratory gain trial: a reversible change judged worth trying"


def exploratory(setup, *, master_delta=5.0, ceiling=0.0):
    """Guard-only criteria over the fixture's own master measurement (labelled values, no musical meaning)."""
    original = setup.request

    def request(plan, diagnostics):
        base = original(plan, diagnostics)
        (guard,) = base.configuration.criteria.guards
        guard = replace(guard, maximum_absolute_delta=MeasuredScalar(master_delta, "dBFS"))
        peak = AbsoluteGuard(ConditionId("master-ceiling"), guard.selector, ComparisonOperator.LE,
                             MeasuredScalar(ceiling, "dBFS"))  # fmt: skip
        (measured,) = [m for m in base.measurements if m.condition_id == guard.condition_id]
        criteria = ExploratoryCriteria(CriteriaId("exploratory-guards"), "1", (), (), (peak, guard))
        return replace(base, configuration=replace(base.configuration, criteria=criteria),
                       measurements=(replace(measured, condition_id=peak.condition_id), measured))  # fmt: skip

    setup.request = request
    return setup


def make(tmp_path, mode=None, **guards):
    return exploratory(Setup(tmp_path, diagnosis_mode=mode), **guards)


def trial(gain_db, **changes):
    def reply(packet):
        document = {
            "type": "propose_exploratory_action",
            "action": {"operation": "set_track_gain", "track": packet["actions"]["set_track_gain"][0]["track"],
                       "gain_db": gain_db},
            "evidence_refs": [packet["observations"][0]["alias"]],
            "expected_effect": "labelled expected effect", "rationale": "labelled",
            "justification": {"reasoning": "labelled", "uncertainty": "uncertain", "assumptions": ["assumed"],
                              "limitations": []},
        }  # fmt: skip
        return {**document, **changes}

    return reply


def started(tmp_path, *replies, mode=None, **guards):
    setup = make(tmp_path, mode, **guards)
    scripted(setup, *replies)
    with setup.create() as runtime:
        result = runtime.start()
    return setup, result


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    setup, result = started(tmp_path_factory.mktemp("exploratory"), trial(0.0), mode="interaction_hypotheses")
    assert isinstance(result, RunSuspended), result
    (proof,) = [e.payload for e in result.trace.events if isinstance(e.payload, DecisionEvidenceVerified)]
    binding = result.request.provider_binding
    from autonomous_mixing.drivers.agent_runtime import _coverage

    return dict(setup=setup, proof=proof, situation=proof.situation, packet=setup.provider.calls[0],
                coverage=_coverage(binding.diagnosis_policy))  # fmt: skip


def request_for(recorded, situation=None):
    return build_claude_request(situation or recorded["situation"], config=provider_config(), exchange_id="x",
                                requested_at=FIXTURE_UTC, coverage=recorded["coverage"])  # fmt: skip


def variants(exchange):
    return {v["properties"]["type"]["const"]: v for v in response_schema_for(exchange.packet)["oneOf"]}


# --- packet, prompt and schema ----------------------------------------------------------------------------------------------


def test_the_interface_versions_are_new():
    assert (PACKET_SCHEMA.version, PROMPT.version, RESPONSE_SCHEMA.version) == ("6", "7", "4")
    assert "propose_exploratory_action" in RESPONSE_JSON_SCHEMA and "propose_exploratory_action" in SYSTEM


def test_an_exploratory_packet_offers_the_trial_and_states_no_target(recorded):
    doc = recorded["packet"]
    option = doc["decision_options"]["propose_exploratory_action"]
    assert option["available"] and option["unavailable_because"] == []
    assert "explicit_exploratory_run" in doc["decision_options"]["proposal_bases"]
    assert doc["criteria"]["targets"] == [] and doc["criteria"]["improvements"] == []
    assert len(doc["criteria"]["guards"]) == 2
    assert doc["diagnosis"]["problem_candidates"] == [] and len(doc["diagnosis"]["interaction_hypotheses"]) == 1
    assert not doc["decision_options"]["propose_action"]["available"]
    assert not doc["decision_options"]["propose_objective_action"]["available"]
    assert doc["decision_options"]["no_change"]["available"] and doc["decision_options"]["abstain"]["available"]


def test_the_model_text_permits_a_trial_under_uncertainty_without_promising_anything(recorded):
    semantics = recorded["packet"]["semantics"]
    text = " ".join([SYSTEM, semantics["exploratory"], semantics["interaction_hypotheses"]])
    for phrase in ("either direction", "no minimum change", "not a diagnosed problem", "no approved objective",
                   "uncertain", "no proposal is required", "does not show that the mix improved",
                   "not by itself an action basis"):  # fmt: skip
        assert phrase in text, phrase
    assert "never an action basis" not in json.dumps(recorded["packet"]) + SYSTEM
    assert "confidence" not in recorded["packet"]["semantics"]["exploratory"]


def test_the_complete_request_asks_for_checked_reasoning_without_a_new_condition(recorded):
    request = request_for(recorded)
    system = json.loads(request.request_text)["system"]
    for phrase in ("keep apart what was measured, what you assume and what is your musical judgement",
                   "moves each numerical relationship you rely on in the direction you claim",
                   "such as a combined level or peak, as an assumption",
                   "Explain the chosen amount as well as its direction",
                   "do not claim a minimum useful, audible or measurable step that is not supplied",
                   "Guard outcomes are predictions until they are measured after the fresh export",
                   "not further conditions for a proposal, and no_change and abstain remain normal choices",
                   "take every guard into account"):  # fmt: skip
        assert system.count(phrase) == 1, phrase
    assert "every producer constraint, guard and budget" not in request.request_text
    assert "never claim that they will pass before the fresh export" in system  # the exploratory sentence stays
    assert request.prompt == PROMPT


def test_the_schema_variant_has_exact_references_and_no_problem_or_objective(recorded):
    exchange = request_for(recorded)
    by_type = variants(exchange)
    assert set(by_type) == {"propose_exploratory_action", "no_change", "abstain"}
    properties = by_type["propose_exploratory_action"]["properties"]
    assert set(properties) == {"type", "action", "evidence_refs", "expected_effect", "rationale", "justification"}
    doc = recorded["packet"]
    assert properties["action"]["properties"]["track"]["enum"] == [g["track"] for g in doc["actions"]["set_track_gain"]]
    assert set(properties["evidence_refs"]["items"]["enum"]) == {o["alias"] for o in doc["observations"]}
    assert properties["evidence_refs"]["minItems"] == 1


def test_an_ordinary_run_offers_no_trial(tmp_path):
    setup = Setup(tmp_path)
    with setup.create() as runtime:
        runtime.start()
        situation = [
            p for p in payloads(SimpleNamespace(trace=runtime.journal.snapshot().value), DecisionEvidenceVerified)
        ][0].situation
        exchange = build_claude_request(situation, config=provider_config(), exchange_id="x", requested_at=FIXTURE_UTC,
                                        coverage=runtime.decision_maker.coverage)  # fmt: skip
    option = setup.provider.calls[0]["decision_options"]["propose_exploratory_action"]
    assert option["available"] is False and option["unavailable_because"] == ["not_an_exploratory_run"]
    assert "propose_exploratory_action" not in variants(exchange)
    assert "explicit_exploratory_run" not in setup.provider.calls[0]["decision_options"]["proposal_bases"]


def test_the_complete_request_names_the_trial_wherever_it_names_both_older_bases(recorded):
    """No candidate, no objective, exploration available: no sentence of the whole request may overlook the trial."""
    s = recorded["situation"]
    request = json.loads(request_for(recorded, replace(s, diagnosis=replace(s.diagnosis, candidates=()))).request_text)
    packet = json.loads(request["messages"][0]["content"])
    assert packet["diagnosis"]["problem_candidates"] == packet["diagnosis"]["interaction_hypotheses"] == []
    assert packet["approved_objectives"] == []
    options = packet["decision_options"]
    assert options["propose_exploratory_action"]["available"]
    assert not options["propose_action"]["available"] and not options["propose_objective_action"]["available"]

    def texts(value):
        if isinstance(value, dict):
            return [t for item in value.values() for t in texts(item)]
        if isinstance(value, list):
            return [t for item in value for t in texts(item)]
        return [value] if isinstance(value, str) else []

    complete = [*texts({**request, "messages": []}), *texts(packet)]  # system, packet and output schema
    sentences = [sentence for text in complete for sentence in text.split(". ")]
    both = [x for x in sentences if "problem candidate" in x and "approved objective" in x]
    own = "it is not a diagnosed problem and needs no approved objective"  # the trial's own description, as "it"
    assert both and [x for x in both if "exploratory" not in x and own not in x] == []
    reason = options["abstain"]["reasons"]["no_justified_action"]
    assert reason in both
    assert "propose_exploratory_action is available" in reason and "worth trying" in reason
    assert "availability does not require a proposal" in reason


@pytest.mark.parametrize("case, reason", [("unavailable", "no_available_observation"), ("empty", "no_available_observation"),
                                          ("no control", "no_advertised_gain_control")])  # fmt: skip
def test_the_trial_needs_an_available_measurement_and_a_gain_control(recorded, case, reason):
    s = recorded["situation"]
    if case == "no control":
        s = replace(s, capabilities=replace(s.capabilities, gain_actions=()))
    else:
        missing = tuple(replace(o, result=Unavailable("labelled")) for o in s.observations)
        s = replace(s, observations=missing if case == "unavailable" else (),
                    diagnosis=replace(s.diagnosis, candidates=()))  # fmt: skip
    exchange = request_for(recorded, s)
    option = json.loads(exchange.packet.payload)["decision_options"]["propose_exploratory_action"]
    assert option["available"] is False and option["unavailable_because"] == [reason]
    assert "propose_exploratory_action" not in variants(exchange)


def test_exhausted_execution_budgets_do_not_hide_the_option(recorded):
    s = recorded["situation"]
    limits = replace(s.limits, max_daw_writes=s.usage.daw_writes)
    exchange = request_for(recorded, replace(s, limits=limits))
    option = json.loads(exchange.packet.payload)["decision_options"]["propose_exploratory_action"]
    assert option["available"] and option["execution_limits"] == ["no_remaining_daw_writes"]


# --- parser -----------------------------------------------------------------------------------------------------------------


def parse(recorded, document, situation=None):
    from test_decision_response_parser import recorded as as_response

    s = situation or recorded["situation"]
    exchange = request_for(recorded, s)
    body = json.dumps(document(json.loads(exchange.packet.payload))).encode()
    return parse_decision_response(as_response(body, exchange.packet, request=exchange), request=exchange, situation=s,
                                   identities=Tokens(), limits=ResponseLimits(1 << 20),
                                   coverage=recorded["coverage"])  # fmt: skip


@pytest.mark.parametrize("gain", [-3.0, -0.01, 1.5, 3.0])
def test_the_parser_accepts_either_direction_as_proposed(recorded, gain):
    parsed = parse(recorded, trial(gain))
    assert isinstance(parsed, Success), parsed
    proposal = parsed.value.decision.outcome
    assert type(proposal) is ProposeExploratoryAction and proposal.action.operation.value_db == gain  # nothing clamped
    assert proposal.justification.uncertainty == "uncertain"


@pytest.mark.parametrize(
    "changes, reason",
    [
        (dict(evidence_refs=[]), "observation"),
        (dict(evidence_refs=["obs-000000000000"]), "reference"),
        (dict(evidence_refs="obs"), "evidence_refs"),
        (dict(addressed_problem_candidates=[]), "shape"),
        (dict(addressed_objective="cond-000000000000"), "shape"),
        (dict(confidence=0.9), "shape"),
        (dict(expected_effect=" "), "expected_effect"),
        (dict(justification={"reasoning": "x"}), "justification"),
        (dict(action={"operation": "set_track_gain", "track": "trk-000000000000", "gain_db": 1.0}), "reference"),
        (dict(action={"operation": "set_track_gain", "track": "trk", "gain_db": "1"}), "reference"),
        (dict(action={"operation": "boost", "track": "trk", "gain_db": 1.0}), "operation"),
    ],
)
def test_malformed_or_unbound_trials_are_invalid_responses(recorded, changes, reason):
    parsed = parse(recorded, trial(0.0, **changes))
    assert isinstance(parsed, PortFailure) and parsed.code is PortFailureCode.INVALID_RESPONSE
    assert reason in parsed.message


def test_a_hypothesis_alias_is_no_trial_evidence_and_still_no_diagnosed_basis(recorded):
    def cites_hypothesis(packet):
        return {**trial(0.0)(packet), "evidence_refs": [packet["diagnosis"]["interaction_hypotheses"][0]["alias"]]}

    assert isinstance(parse(recorded, cites_hypothesis), PortFailure)

    def cites_its_measurements(packet):
        return {
            **trial(0.0)(packet),
            "evidence_refs": packet["diagnosis"]["interaction_hypotheses"][0]["evidence_refs"],
        }

    assert isinstance(parse(recorded, cites_its_measurements), Success)  # uncertain measurements may inform a trial


def test_a_trial_reply_in_an_ordinary_run_is_an_invalid_response(tmp_path):
    setup = Setup(tmp_path)
    scripted(setup, trial(0.0))
    with setup.create() as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is R.DECISION_FAILED
    assert "exploratory" in report.final_run.termination_explanation and setup.world is None


# --- the DAW runtime --------------------------------------------------------------------------------------------------------


@BOTH
def test_a_trial_is_exported_verified_and_retained_technically(tmp_path, mode):
    setup, first = started(tmp_path, trial(0.0), mode=mode)
    assert isinstance(first, RunSuspended), first
    (ready,) = [p for p in payloads(first, ReadyForAdmission)]
    assert type(ready.decision.outcome) is ProposeExploratoryAction
    with reopen(setup) as runtime:  # a new runtime over the durable stores
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert (report.final_run.outcome, report.final_run.termination_reason) == (
        RunOutcome.TECHNICALLY_ACCEPTED, R.EXPLORATORY_CANDIDATE_RETAINED)  # fmt: skip
    assert report.authoritative.sequence == 1 and report.verified == report.authoritative
    assert {v.target_status for v in payloads(report, VerificationResult)} == {TargetStatus.NOT_CONFIGURED}
    assert len(writes(setup)) == 1 and len(setup.provider.calls) == 1  # one retained trial ends the run
    with pytest.raises(RuntimeRefusal, match="finished"):
        reopen(setup)


def test_a_failed_guard_restores_the_fader_and_a_later_round_is_bounded(tmp_path):
    setup, first = started(tmp_path, trial(-1.0), NO_CHANGE, master_delta=0.01)
    with reopen(setup) as runtime:
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert report.final_run.termination_reason is R.NO_CHANGE_PROPOSED
    assert report.authoritative.sequence == 0 and len(writes(setup, "restore_gain")) == 1
    assert setup.world.host.volumes[2] == 0.76 and len(setup.provider.calls) == 2
    history = setup.provider.calls[1]["history"]
    assert "not_configured" in json.dumps(history)


def test_an_unusable_candidate_is_restored_and_never_retained(tmp_path):
    import hashlib
    from pathlib import Path

    import soundfile as sf

    setup, first = started(tmp_path, trial(0.0), mode="interaction_hypotheses")
    with reopen(setup) as runtime:
        manifest = setup.export(runtime.suspended)
        changed = []
        for entry in manifest.files:
            path = Path(runtime.suspended.checkpoint_event.payload.awaiting.workspace_directory) / entry.file_name
            values, rate = sf.read(path, always_2d=True)
            values[:, 1] *= 0.5
            sf.write(path, values, rate, subtype="DOUBLE")
            changed.append(replace(entry, content_hash=hashlib.sha256(path.read_bytes()).hexdigest()))
        report = runtime.continue_export(runtime.suspended, replace(manifest, files=tuple(changed)))
    assert report.authoritative.sequence == 0
    assert report.final_run.termination_reason is not R.EXPLORATORY_CANDIDATE_RETAINED
    assert setup.world.host.volumes[2] == 0.76 and len(writes(setup, "restore_gain")) == 1


def test_a_boost_is_refused_by_the_existing_cut_only_profile_without_a_write(tmp_path):
    """E1 changes no device capability: the proposal stays in the audit exactly as made and nothing is substituted."""
    setup, report = started(tmp_path, trial(3.0), ABSTAIN)
    assert isinstance(report, RunReport)
    (ready,) = [p for p in payloads(report, ReadyForAdmission)]
    assert ready.decision.outcome.action.operation.value_db == 3.0
    assert writes(setup) == [] and report.authoritative.sequence == 0 and len(setup.provider.calls) == 2


@pytest.mark.parametrize("reply, reason", [(NO_CHANGE, R.NO_CHANGE_PROPOSED), (ABSTAIN, R.INSUFFICIENT_EVIDENCE)])
def test_no_change_and_abstention_end_normally(tmp_path, reply, reason):
    setup, report = started(tmp_path, reply)
    assert report.final_run.outcome is RunOutcome.ABSTAINED and report.final_run.termination_reason is reason
    assert setup.world is None


def test_a_failing_baseline_guard_calls_no_provider_and_opens_no_device(tmp_path):
    setup, report = started(tmp_path, trial(0.0), ceiling=-60.0)
    assert report.final_run.termination_reason is R.INITIAL_GUARD_FAILED
    assert "master-ceiling" in report.final_run.termination_explanation
    assert setup.provider.calls == [] and setup.world is None


def test_approved_objectives_are_refused_with_exploratory_criteria(tmp_path):
    setup = exploratory(Setup(tmp_path, approvals=(harness_approval(),)))
    with pytest.raises(ValueError, match="target"):
        setup.create()
    assert setup.world is None and setup.provider.calls == []


def test_an_earlier_interface_is_readable_but_not_continued(tmp_path):
    setup, first = started(tmp_path, trial(0.0))
    rewrite(setup, lambda s: {**s, "f": {**s["f"], "prompt": encode(VersionRef(PROMPT.name, "5"))}})
    opened = []
    with pytest.raises(RuntimeRefusal, match="drift"):
        reopen(setup, opened)
    assert opened == []


# --- the run file and the command line ---------------------------------------------------------------------------------------


def schema4(setup, mode="interaction_hypotheses", **changes):
    return {**run_config_data(setup), "schema": 4, "diagnosis_mode": mode, **changes}


def environment(tmp_path, monkeypatch, mode="interaction_hypotheses", **guards):
    setup = exploratory(Setup(tmp_path), **guards)
    return make_env(tmp_path, monkeypatch, setup=setup, data=schema4(setup, mode))


@BOTH
def test_schema_4_declares_exactly_one_exploratory_run(tmp_path, mode):
    setup = exploratory(Setup(tmp_path))
    path = tmp_path / "run.json"
    path.write_text(json.dumps(schema4(setup, mode)), encoding="utf-8")
    loaded = load_run_config(path, setup.config)
    assert type(loaded.run["criteria"]) is ExploratoryCriteria and loaded.diagnosis_mode == mode
    assert loaded.objective_approvals == ()


def ordinary(tmp_path):
    return Setup(tmp_path)


INVALID = {
    "schema 4 with target criteria": (ordinary, lambda d: d, "run.criteria"),
    "schema 1 with exploratory criteria": (None, lambda d: {**without(d, "diagnosis_mode"), "schema": 1}, "run.criteria"),
    "schema 2 with exploratory criteria": (
        None, lambda d: {**without(d, "diagnosis_mode"), "schema": 2, "objective_approvals": []}, "run.criteria"),
    "schema 3 with exploratory criteria": (
        None, lambda d: {**d, "schema": 3, "objective_approvals": []}, "run.criteria"),
    "schema 4 with approvals": (None, lambda d: {**d, "objective_approvals": []}, "objective_approvals: not allowed in schema 4"),
    "schema 4 without a mode": (None, lambda d: without(d, "diagnosis_mode"), "diagnosis_mode"),
    "schema 4 with a flag": (None, lambda d: {**d, "exploratory": True}, "exploratory"),
    "schema 5 with single-trial criteria": (None, lambda d: {**d, "schema": 5}, "run.criteria"),
}  # fmt: skip


def without(data, key):
    return {k: v for k, v in data.items() if k != key}


@pytest.mark.parametrize("case", sorted(INVALID))
def test_a_contradictory_declaration_is_refused_before_any_effect(tmp_path, monkeypatch, capsys, case):
    build, change, key = INVALID[case]
    setup = build(tmp_path) if build else exploratory(Setup(tmp_path))
    env = make_env(tmp_path, monkeypatch, setup=setup, data=change(schema4(setup)))
    with pytest.raises(ConfigError, match=key):
        load_run_config(env.run, setup.config)
    assert start(env, accept=ACCEPT) == 2
    captured = capsys.readouterr()
    assert key in captured.err and captured.out == ""
    assert_nothing_created(env, fl_journal=False)
    assert env.world.opened == 0 and env.provider.calls == []


@BOTH
def test_main_runs_a_trial_to_a_labelled_technical_retention(tmp_path, monkeypatch, capsys, mode):
    env = environment(tmp_path, monkeypatch, mode)
    scripted(env.setup, trial(0.0))
    assert start(env, accept=ACCEPT) == 0
    out = capsys.readouterr().out
    assert out.startswith("SUSPENDED") and TRIAL in out and RETAINED not in out
    export(env)
    assert proceed(env) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"TECHNICALLY ACCEPTED: {RETAINED} (run {RUN})"
    assert TRIAL in out and "no claim that the mix improved" in out
    assert gain_writes(env) == 1 and restores(env) == 0
    assert_factual(out)
    for absent in ("ACCEPTED: the latest candidate met", "objective-driven", "never an action basis"):
        assert absent not in out
    text = out.lower().replace("no claim that the mix improved", "").replace("not a diagnosed fault", "")
    text = text.replace("not diagnosed faults", "").replace("not evidence of an improved mix", "")
    for claim in ("improve", "fault", "correct", "success"):
        assert claim not in text, claim


def test_main_restores_a_rejected_trial_and_ends_normally(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, master_delta=0.01)
    scripted(env.setup, trial(-1.0), ABSTAIN)
    assert start(env, accept=ACCEPT) == 0
    export(env)
    capsys.readouterr()
    assert proceed(env) == 0
    out = capsys.readouterr().out
    assert out.startswith("ABSTAINED: insufficient_evidence") and RETAINED not in out
    assert restores(env) == 1 and gain_writes(env) == 1


@pytest.mark.parametrize("reply, first", [(ABSTAIN, "ABSTAINED: insufficient_evidence"),
                                          (NO_CHANGE, "ABSTAINED: no_change_proposed")])  # fmt: skip
def test_main_needs_no_proposal(tmp_path, monkeypatch, capsys, reply, first):
    env = environment(tmp_path, monkeypatch)
    scripted(env.setup, reply)
    assert start(env, accept=ACCEPT) == 0
    out = capsys.readouterr().out
    assert out.startswith(first) and TRIAL not in out and gain_writes(env) == 0


def test_main_reports_a_failing_baseline_guard_before_any_decision(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch, ceiling=-60.0)
    assert start(env, accept=ACCEPT) == 0
    out = capsys.readouterr().out
    assert out.startswith("FAILED: initial_guard_failed") and "master-ceiling" in out
    assert env.provider.calls == [] and gain_writes(env) == 0


def test_status_of_a_retained_trial_stays_read_only_and_claims_nothing(tmp_path, monkeypatch, capsys):
    env = environment(tmp_path, monkeypatch)
    scripted(env.setup, trial(0.0))
    assert start(env, accept=ACCEPT) == 0
    export_id = awaiting(env).request.export_id
    export(env)
    assert proceed(env, export_id=export_id) == 0
    capsys.readouterr()
    main(["daw", "status", "--config", str(env.tool), "--run-id", RUN, "--json"])
    shown = json.loads(capsys.readouterr().out)
    assert shown["recorded_state"]["classification"] == "finished" and shown["authoritative"]["sequence"] == 1


assert AcceptanceCriteria and SPAN and explore  # shared fixtures of the two exploratory test modules
