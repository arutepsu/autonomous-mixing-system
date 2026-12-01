"""Increment A: informational hypotheses, no hypothesis-based action authority. No external calls."""

import json
from dataclasses import replace

import pytest
from masking_support import Tokens
from test_coordinator import Diagnosis, Harness, operations, payloads, propose, usage_counts
from test_masking_hypothesis_prototype import _coverage, hypothesis_policy
from test_masking_hypothesis_prototype import recorded_run as recorded_run

from autonomous_mixing.core.admission.decision_gate import assess_decision
from autonomous_mixing.core.records.decision import DecisionResponse
from autonomous_mixing.core.records.decision_gate import EvidenceBlocked
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.masking_diagnosis import EXPERIMENTAL_HYPOTHESIS_METHOD_NAME
from autonomous_mixing.core.records.results import Success


class HypothesisDiagnosis(Diagnosis):
    """The labelled fixture source, reporting its candidate under the hypothesis method (custom, unbound wiring)."""

    def diagnose(self, request):
        report = super().diagnose(request).value
        method = VersionRef(EXPERIMENTAL_HYPOTHESIS_METHOD_NAME, "1+fixture")
        rows = tuple(replace(c, method=method) for c in report.coverage)
        return Success(replace(report, coverage=rows, candidates=tuple(replace(c, method=method)
                                                                       for c in report.candidates)))  # fmt: skip


def test_a_custom_coordinator_run_records_but_never_executes_a_hypothesis_proposal():
    """A whole unbound run. The attempt is charged before the gate, as for every structurally valid proposal."""
    from autonomous_mixing.core.records.feedback import DecisionFeedback, FeedbackStage
    from autonomous_mixing.core.records.run_trace import OperationKind
    from autonomous_mixing.core.records.termination import TerminationReason

    harness = Harness(decisions=(propose(-1.0),), diagnosis=HypothesisDiagnosis())
    report = harness.run()
    (blocked,) = payloads(report, EvidenceBlocked)
    assert blocked.blocked_candidate_ids == blocked.decision.outcome.candidate_ids
    assert harness.renderer.requests == [] and OperationKind.RENDER not in operations(report)
    assert usage_counts(report) == (1, 1, 0, 0)
    assert report.final_run.final_project_state.value == "unchanged"
    (feedback,) = payloads(report, DecisionFeedback)
    assert feedback.outcome.stage is FeedbackStage.EVIDENCE_GATE
    assert feedback.outcome.reason_code == "hypothesis_not_action_basis"
    assert report.final_run.termination_reason is TerminationReason.INSUFFICIENT_EVIDENCE
    for text in (feedback.outcome.explanation, report.final_run.termination_explanation):
        assert "not an action basis" in text and "lack" not in text


def test_a_candidate_that_really_lacks_evidence_keeps_the_historical_reason():
    from autonomous_mixing.core.records.feedback import DecisionFeedback

    report = Harness(decisions=(propose(-1.0),), diagnosis=Diagnosis(insufficient=True)).run()
    (feedback,) = payloads(report, DecisionFeedback)
    (candidate,) = payloads(report, EvidenceBlocked)[0].blocked_candidate_ids
    assert feedback.outcome.reason_code == "insufficient_evidence"
    assert feedback.outcome.explanation == f"candidates lack available evidence: {candidate}"
    assert report.final_run.termination_explanation == (
        f"the proposal's candidates lack sufficient available evidence: {candidate}"
    )


def test_a_mixed_block_names_each_candidates_own_reason():
    from autonomous_mixing.core.records.diagnosis import DiagnosisCoverageStatus, ProblemFamily
    from autonomous_mixing.core.records.feedback import DecisionFeedback
    from autonomous_mixing.core.records.identifiers import DiagnosisCoverageId, ProblemCandidateId

    class Both(HypothesisDiagnosis):
        def diagnose(self, request):
            report = super().diagnose(request).value
            (row,), (hypothesis,) = report.coverage, report.candidates
            other = replace(row, coverage_id=DiagnosisCoverageId("cov-2"), family=ProblemFamily.FREQUENCY_BUILDUP,
                            status=DiagnosisCoverageStatus.ASSESSED, method=VersionRef("labelled-method", "0"))  # fmt: skip
            evidence = replace(hypothesis.evidence, insufficient_evidence=True, missing_information=("labelled",))
            weak = replace(hypothesis, candidate_id=ProblemCandidateId("weak"), coverage_id=other.coverage_id,
                           family=other.family, method=other.method, evidence=evidence)  # fmt: skip
            return Success(replace(report, coverage=(row, other), candidates=(hypothesis, weak)))

    def respond(situation, number):
        # both candidates cite the same observation; the fixture responder would cite it twice
        hypothesis, weak = situation.diagnosis.candidates
        one = replace(situation, diagnosis=replace(situation.diagnosis, candidates=(hypothesis,)))
        decision = propose(-1.0)(one, number).value.decision
        outcome = replace(decision.outcome, candidate_ids=(hypothesis.candidate_id, weak.candidate_id))
        return Success(DecisionResponse(replace(decision, outcome=outcome)))

    report = Harness(decisions=(respond,), diagnosis=Both()).run()
    (feedback,) = payloads(report, DecisionFeedback)
    assert feedback.outcome.reason_code == "insufficient_evidence"
    for text in (feedback.outcome.explanation, report.final_run.termination_explanation):
        assert "evidence: weak" in text and "not an action basis: cand-" in text


def context(run):
    from autonomous_mixing.adapters.decision_agent.coverage import HypothesisCoverageContext

    old = _coverage(run)
    return HypothesisCoverageContext(hypothesis_policy(run["policy"]), old.bands, old.fft_size)


def request(run):
    from agent_runtime_support import UTC, provider_config

    from autonomous_mixing.adapters.decision_agent.prompt import build_claude_request

    return build_claude_request(
        run["hypothesis"], config=provider_config(), exchange_id="hyp-a", requested_at=UTC, coverage=context(run)
    )


def test_explicit_context_exposes_hypotheses_without_action_option(recorded_run):
    from autonomous_mixing.adapters.decision_agent.response import response_schema_for

    exchange = request(recorded_run)
    doc = json.loads(exchange.packet.payload)
    assert doc["diagnosis"]["problem_candidates"] == []
    assert len(doc["diagnosis"]["interaction_hypotheses"]) == 1
    assert not doc["decision_options"]["propose_action"]["available"]
    text = json.dumps(doc)
    assert "not an action basis" in text and "not proven audible masking" in text
    rule = next(r["assessment"]["rule"] for r in doc["diagnosis"]["coverage"] if r["assessment"])
    assert "candidate_requires_all" not in rule
    assert rule["hypothesis_requires_all"] == {"minimum_tested_cells": 100, "minimum_consecutive_windows": 4}
    assert rule["informational_screened_fraction_cutoff"] == 0.25
    schema = response_schema_for(exchange.packet)
    assert '"const": "propose_action"' not in json.dumps(schema)


def test_model_text_explains_the_hypothesis_flag_and_strength_without_stale_claims(recorded_run):
    from autonomous_mixing.adapters.decision_agent.prompt import SYSTEM

    exchange = request(recorded_run)
    doc = json.loads(exchange.packet.payload)
    (hypothesis,) = doc["diagnosis"]["interaction_hypotheses"]
    assert hypothesis["statement"]["insufficient_evidence"] is False
    assert "offline prototype only" not in exchange.request_text
    assert "informational only" in " ".join(hypothesis["statement"]["limitations"])
    for text in (doc["semantics"]["interaction_hypotheses"], SYSTEM):
        assert "strength is not confidence" in text
        assert "insufficient_evidence false" in text and "own predicates" in text
    assert "hypothesis_requires_all" in doc["semantics"]["diagnosis_coverage"]


# --- provider binding -------------------------------------------------------------------------------------------------


def hypothesis_binding(run):
    from agent_runtime_support import provider_config

    from autonomous_mixing.adapters.decision_agent.coverage import mapping_sha256
    from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, provider_identity
    from autonomous_mixing.adapters.decision_agent.response import RESPONSE_SCHEMA
    from autonomous_mixing.core.records.provider_run import HypothesisProviderRunBinding

    return HypothesisProviderRunBinding(provider_identity(provider_config()), PROMPT, RESPONSE_SCHEMA,
                                        hypothesis_policy(run["policy"]), mapping_sha256(context(run)))  # fmt: skip


def evidence_source(run, coverage, binding=None):
    from agent_runtime_support import provider_config

    from autonomous_mixing.drivers.decision_evidence import ConfiguredDecisionEvidenceSource

    return ConfiguredDecisionEvidenceSource(
        binding=binding or hypothesis_binding(run), config=provider_config(), audit=None, coverage=coverage
    )


def test_hypothesis_binding_is_additive_and_exact(recorded_run):
    from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads

    value = hypothesis_binding(recorded_run)
    assert decode(loads(dumps(encode(value)))) == value
    with pytest.raises(ValueError, match="hypothesis diagnosis policy"):
        replace(value, diagnosis_policy=recorded_run["policy"])
    for wrong in ("x", "A" * 64, None):
        with pytest.raises(ValueError, match="mapping"):
            replace(value, mapping_sha256=wrong)


def test_existing_binding_fields_and_tags_are_unchanged():
    from dataclasses import fields

    from autonomous_mixing.adapters.journal.record_codec import encode
    from autonomous_mixing.core.records.provider_run import DawAgentBinding, ProviderRunBinding

    old = ["provider", "prompt", "response_schema", "diagnosis_policy"]
    assert [f.name for f in fields(ProviderRunBinding)] == old
    assert [f.name for f in fields(DawAgentBinding)] == [*old, "runtime_settings"]
    from test_r5a_decision_evidence import binding

    stored = encode(binding())
    assert stored["$t"] == "provider_run.ProviderRunBinding" and set(stored["f"]) == set(old)


def test_the_evidence_source_accepts_only_the_bound_policy_and_mapping(recorded_run):
    good = context(recorded_run)
    assert evidence_source(recorded_run, good).binding == hypothesis_binding(recorded_run)
    first = good.bands[1]
    changed = replace(good, bands=(good.bands[0], ((first[0][0], first[0][1], 0.5), *first[1:]), *good.bands[2:]))
    for wrong in (changed, replace(good, fft_size=good.fft_size * 2)):
        with pytest.raises(ValueError, match="mapping"):
            evidence_source(recorded_run, wrong)
    with pytest.raises(ValueError, match="policy"):
        evidence_source(recorded_run, replace(good, policy=hypothesis_policy()))
    for wrong in (_coverage(recorded_run), None):
        with pytest.raises(ValueError, match="hypothesis"):
            evidence_source(recorded_run, wrong)


def test_a_binding_of_an_earlier_prompt_is_refused(recorded_run):
    from autonomous_mixing.adapters.decision_agent.prompt import PROMPT

    old = replace(hypothesis_binding(recorded_run), prompt=VersionRef(PROMPT.name, "4"))
    with pytest.raises(ValueError, match="differs from frozen run binding"):
        evidence_source(recorded_run, context(recorded_run), binding=old)


def test_no_run_can_be_requested_with_the_uncomposed_binding(recorded_run):
    """Refused as a record, so before any journal, dispatch or provider use, and when a stored request is decoded."""
    from test_coordinator import request_with

    from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads

    run_request = request_with()
    with pytest.raises(ValueError, match="not composed"):
        replace(run_request, provider_binding=hypothesis_binding(recorded_run))
    stored = loads(dumps(encode(run_request)))
    stored["f"]["provider_binding"] = encode(hypothesis_binding(recorded_run))
    with pytest.raises(ValueError, match="not composed"):
        decode(stored)


def test_daw_status_lists_a_forged_hypothesis_store_as_unreadable_beside_readable_runs(
    recorded_run, tmp_path, monkeypatch, capsys
):
    import shutil
    import sqlite3

    from test_daw_cli_start import RUN
    from test_daw_cli_status import apply_guards, status, suspended_env

    from autonomous_mixing.adapters.journal.record_codec import dumps, encode, loads
    from autonomous_mixing.adapters.journal.sqlite_run import _fingerprint

    env = suspended_env(tmp_path, monkeypatch)
    path = env.setup.config.store_path(RUN)
    forged = path.with_name("forged.sqlite")
    shutil.copyfile(path, forged)
    connection = sqlite3.connect(forged)
    (text,) = connection.execute("SELECT record_json FROM events WHERE seq = (SELECT MIN(seq) FROM events)").fetchone()
    event = loads(text)
    event["f"]["payload"]["f"]["provider_binding"] = encode(hypothesis_binding(recorded_run))
    changed = dumps(event)
    with connection:
        connection.execute("UPDATE events SET record_json = ?, fingerprint = ? WHERE seq = (SELECT MIN(seq) FROM events)",
                           (changed, _fingerprint(changed)))  # fmt: skip
    connection.close()
    capsys.readouterr()
    monkeypatch.undo()
    apply_guards(monkeypatch)
    status(env.tool, "--json")
    shown = {row["run_id"]: row for row in json.loads(capsys.readouterr().out)}
    assert shown["forged"]["classification"] in ("unreadable", "unavailable")
    assert shown[RUN]["classification"] == "provider_evidence_unavailable"


# --- projection refusals ------------------------------------------------------------------------------------------------


def test_mismatched_policy_is_refused(recorded_run):
    from autonomous_mixing.adapters.decision_agent.request import project_decision_input

    wrong = replace(context(recorded_run), policy=hypothesis_policy())
    with pytest.raises(ValueError, match="does not match exactly one job"):
        project_decision_input(recorded_run["hypothesis"], coverage=wrong)


@pytest.mark.parametrize("method", ["screened", "lookalike", "other_version"])
def test_a_misclassified_row_and_candidate_are_refused(recorded_run, method):
    from autonomous_mixing.adapters.decision_agent.request import project_decision_input

    s = recorded_run["hypothesis"]
    good = context(recorded_run).policy.method
    wrong = {"screened": recorded_run["policy"].method, "lookalike": VersionRef(good.name + "_diagnosed", good.version),
             "other_version": VersionRef(good.name, good.version + "x")}[method]  # fmt: skip
    (candidate,) = s.diagnosis.candidates
    rows = tuple(
        replace(r, method=wrong) if r.coverage_id == candidate.coverage_id else r for r in s.diagnosis.coverage
    )
    altered = replace(s, diagnosis=replace(s.diagnosis, coverage=rows, candidates=(replace(candidate, method=wrong),)))
    with pytest.raises(ValueError, match="does not match exactly one job"):
        project_decision_input(altered, coverage=context(recorded_run))


def test_a_mismatch_is_refused_before_any_audit_record_or_transport_call(recorded_run, tmp_path):
    from agent_runtime_support import provider_config
    from decision_support import Clock
    from test_claude_decision_maker import Transport

    from autonomous_mixing.adapters.decision_agent.claude import ClaudeDecisionMaker
    from autonomous_mixing.adapters.journal.decision_exchange import SqliteDecisionExchangeStore
    from autonomous_mixing.core.records.decision_exchange import ExchangeAbsent, call_key_of

    situation, transport = recorded_run["hypothesis"], Transport()
    store = SqliteDecisionExchangeStore.create(tmp_path / "x.sqlite", situation.run_id, max_record_bytes=1 << 20)
    try:
        maker = ClaudeDecisionMaker(config=provider_config(), transport=transport, audit=store, identities=Tokens(),
                                    clock=Clock(), coverage=replace(context(recorded_run), policy=hypothesis_policy()))  # fmt: skip
        with pytest.raises(ValueError, match="does not match exactly one job"):
            maker.decide(situation)
        assert transport.calls == [] and isinstance(store.read(call_key_of(situation)), ExchangeAbsent)
    finally:
        store.close()


def test_a_forged_hypothesis_reply_is_recorded_as_invalid_and_never_resent(recorded_run, tmp_path):
    from agent_runtime_support import provider_config
    from decision_support import Clock
    from test_claude_decision_maker import Transport, received

    from autonomous_mixing.adapters.decision_agent.claude import ClaudeDecisionMaker
    from autonomous_mixing.adapters.journal.decision_exchange import SqliteDecisionExchangeStore
    from autonomous_mixing.core.records.decision_exchange import ExchangeCompletion, call_key_of
    from autonomous_mixing.core.records.results import PortFailure, PortFailureCode

    situation = recorded_run["hypothesis"]
    transport = Transport(received(json.dumps(forged_proposal(json.loads(request(recorded_run).packet.payload)))))
    store = SqliteDecisionExchangeStore.create(tmp_path / "x.sqlite", situation.run_id, max_record_bytes=1 << 20)
    try:
        maker = ClaudeDecisionMaker(config=provider_config(), transport=transport, audit=store, identities=Tokens(),
                                    clock=Clock(), coverage=context(recorded_run))  # fmt: skip
        first = maker.decide(situation)
        assert isinstance(first, PortFailure) and first.code is PortFailureCode.INVALID_RESPONSE and not first.retryable
        assert maker.decide(situation) == first and len(transport.calls) == 1
        done = store.read(call_key_of(situation)).record.completion
        assert done.completion is ExchangeCompletion.INVALID_RESPONSE and done.decision is None
    finally:
        store.close()


def mixed(run):
    from autonomous_mixing.core.records.diagnosis import DiagnosisCoverageStatus, ProblemFamily
    from autonomous_mixing.core.records.identifiers import DiagnosisCoverageId, ProblemCandidateId

    s = run["hypothesis"]
    h = s.diagnosis.candidates[0]
    row = replace(
        s.diagnosis.coverage[1],
        coverage_id=DiagnosisCoverageId("other-row"),
        status=DiagnosisCoverageStatus.ASSESSED,
        method=VersionRef("fixture.other", "1"),
    )
    c = replace(
        h,
        candidate_id=ProblemCandidateId("other-candidate"),
        family=ProblemFamily.FREQUENCY_BUILDUP,
        coverage_id=row.coverage_id,
        method=row.method,
    )
    report = replace(s.diagnosis, coverage=(s.diagnosis.coverage[0], row, s.diagnosis.coverage[2]), candidates=(h, c))
    return replace(s, diagnosis=report)


def test_a_row_of_an_unvalidated_method_is_refused_under_the_hypothesis_policy(recorded_run):
    """Only the frozen policy's own method is validated, so nothing else may become an action basis beside it."""
    from autonomous_mixing.adapters.decision_agent.request import project_decision_input

    s = mixed(recorded_run)
    without = replace(s, diagnosis=replace(s.diagnosis, candidates=s.diagnosis.candidates[:1]))
    for situation in (s, without):
        with pytest.raises(ValueError, match="only its own method"):
            project_decision_input(situation, coverage=context(recorded_run))


@pytest.fixture
def unvalidated_rows(monkeypatch):
    """Bypass the refusal above: the section, schema and parser barriers must hold on their own (defence in depth)."""
    from autonomous_mixing.adapters.decision_agent import request as module
    from autonomous_mixing.core.records.diagnosis import ProblemFamily

    real = module.matched_jobs

    def lenient(report, coverage):
        rows = tuple(r for r in report.coverage if r.family is ProblemFamily.MASKING)
        kept = {r.coverage_id for r in rows}
        return real(
            replace(report, coverage=rows, candidates=tuple(c for c in report.candidates if c.coverage_id in kept)),
            coverage,
        )

    monkeypatch.setattr(module, "matched_jobs", lenient)


def test_mixed_packet_only_advertises_eligible_candidates(recorded_run, unvalidated_rows):
    from autonomous_mixing.adapters.decision_agent.request import PacketLimits, build_decision_packet
    from autonomous_mixing.adapters.decision_agent.response import response_schema_for

    s = mixed(recorded_run)
    packet = build_decision_packet(s, limits=PacketLimits(1 << 20), coverage=context(recorded_run))
    doc = json.loads(packet.payload)
    (hyp,) = doc["diagnosis"]["interaction_hypotheses"]
    (other,) = doc["diagnosis"]["problem_candidates"]
    assert doc["decision_options"]["propose_action"]["available"]
    variant = next(
        v for v in response_schema_for(packet)["oneOf"] if v["properties"]["type"]["const"] == "propose_action"
    )
    assert variant["properties"]["addressed_problem_candidates"]["items"]["enum"] == [other["alias"]]
    assert hyp["alias"] != other["alias"]


@pytest.mark.parametrize("selected", ["hypothesis", "mixed", "eligible"])
def test_direct_gate_blocks_every_hypothesis_even_in_mixed_proposal(recorded_run, selected):
    from autonomous_mixing.core.records.decision_gate import ReadyForAdmission

    s = mixed(recorded_run)
    ids = tuple(c.candidate_id for c in s.diagnosis.candidates)
    selected_ids = {"hypothesis": ids[:1], "mixed": ids, "eligible": ids[1:]}[selected]
    decision = recorded_run["proof"].result.decision
    response = DecisionResponse(replace(decision, outcome=replace(decision.outcome, candidate_ids=selected_ids)))
    result = assess_decision(s, response)
    if selected == "eligible":
        assert isinstance(result, ReadyForAdmission)
    else:
        assert isinstance(result, EvidenceBlocked) and result.blocked_candidate_ids == ids[:1]


def parse_for(run, doc, *, s=None):
    from agent_runtime_support import UTC, provider_config
    from test_decision_response_parser import recorded

    from autonomous_mixing.adapters.decision_agent.prompt import build_claude_request
    from autonomous_mixing.adapters.decision_agent.response import ResponseLimits, parse_decision_response

    s = s or run["hypothesis"]
    exchange = build_claude_request(
        s, config=provider_config(), exchange_id="parsed", requested_at=UTC, coverage=context(run)
    )
    doc = doc(json.loads(exchange.packet.payload))
    response = recorded(json.dumps(doc).encode(), exchange.packet, request=exchange)
    return parse_decision_response(
        response,
        request=exchange,
        situation=s,
        identities=Tokens(),
        limits=ResponseLimits(1 << 20),
        coverage=context(run),
    )


@pytest.mark.parametrize("kind", ["no_change", "abstain"])
def test_hypothesis_rejection_and_abstention_are_normal(recorded_run, kind):
    def document(packet):
        base = {"type": kind, "rationale": "hypothesis does not establish a fault", "evidence_refs": []}
        if kind == "no_change":
            return {**base, "explanation": "retain current state without claiming criteria success"}
        return {**base, "reason": "insufficient_evidence", "requested_context": []}

    assert isinstance(parse_for(recorded_run, document), Success)


def forged_proposal(packet, *, mixed_proposal=False):
    hyp = packet["diagnosis"]["interaction_hypotheses"][0]
    refs = [hyp["alias"]]
    if mixed_proposal:
        refs += [packet["diagnosis"]["problem_candidates"][0]["alias"]]
    return {
        "type": "propose_action",
        "rationale": "fixture",
        "addressed_problem_candidates": refs,
        "evidence_refs": hyp["evidence_refs"],
        "action": {"operation": "set_track_gain", "track": packet["tracks"][0]["alias"], "gain_db": -0.5},
        "expected_effect": "fixture",
        "justification": {"reasoning": "fixture", "uncertainty": "uncalibrated", "assumptions": [], "limitations": []},
    }


@pytest.mark.parametrize("mixed_proposal", [False, True])
def test_parser_refuses_hypothesis_alias_despite_its_presence_in_local_binding(
    recorded_run, mixed_proposal, unvalidated_rows
):
    from autonomous_mixing.core.records.results import PortFailure, PortFailureCode

    def document(packet):
        return forged_proposal(packet, mixed_proposal=mixed_proposal)

    result = parse_for(recorded_run, document, s=mixed(recorded_run) if mixed_proposal else None)
    assert isinstance(result, PortFailure) and result.code is PortFailureCode.INVALID_RESPONSE
    assert "hypotheses are not an action basis" in result.message


def test_parser_accepts_the_eligible_candidate_alone(recorded_run, unvalidated_rows):
    """Control: the parser barrier refuses the hypothesis reference, not every proposal."""

    def document(packet):
        (eligible,) = packet["diagnosis"]["problem_candidates"]
        return {**forged_proposal(packet), "addressed_problem_candidates": [eligible["alias"]]}

    assert isinstance(parse_for(recorded_run, document, s=mixed(recorded_run)), Success)


def test_no_hypothesis_candidate_does_not_invent_one(recorded_run):
    from autonomous_mixing.adapters.decision_agent.request import project_decision_input

    s = recorded_run["hypothesis"]
    s = replace(s, diagnosis=replace(s.diagnosis, candidates=()))
    payload, _ = project_decision_input(s, coverage=context(recorded_run))
    doc = json.loads(payload)
    assert doc["diagnosis"]["interaction_hypotheses"] == []
    assert not doc["decision_options"]["propose_action"]["available"]


def test_independent_objective_gate_still_requires_its_own_evidence_with_a_hypothesis_present():
    from test_objective_proposals import evidence_for, objective_decision, objective_situation

    from autonomous_mixing.core.records.decision_gate import ObjectiveNotEstablished, ReadyForAdmission

    s = objective_situation(entries=())
    c = s.diagnosis.candidates[0]
    method = VersionRef(EXPERIMENTAL_HYPOTHESIS_METHOD_NAME, "fixture")
    rows = tuple(replace(r, method=method) if r.coverage_id == c.coverage_id else r for r in s.diagnosis.coverage)
    c = replace(c, method=method)
    s = replace(s, diagnosis=replace(s.diagnosis, coverage=rows, candidates=(c,)))
    evidence = evidence_for(s)
    assert isinstance(assess_decision(s, objective_decision(s), (evidence,)), ReadyForAdmission)
    assert isinstance(
        assess_decision(s, objective_decision(s), (replace(evidence, assessment=None, result=None),)),
        ObjectiveNotEstablished,
    )


def test_an_objective_beside_a_hypothesis_is_the_only_proposal_and_needs_its_own_evidence(tmp_path):
    from agent_runtime_support import UTC, Setup, harness_approval, provider_config

    from autonomous_mixing.adapters.decision_agent.coverage import HypothesisCoverageContext
    from autonomous_mixing.adapters.decision_agent.prompt import build_claude_request
    from autonomous_mixing.adapters.decision_agent.response import response_schema_for
    from autonomous_mixing.core.diagnosis.masking import diagnose_experimental_masking_hypotheses
    from autonomous_mixing.core.loop.objectives import objective_evidence_at
    from autonomous_mixing.core.records.coordinator_runtime import DiagnosisRequest
    from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
    from autonomous_mixing.core.records.decision_gate import ObjectiveGateCode, ReadyForAdmission
    from autonomous_mixing.core.records.objectives import ObjectiveApprovalSet

    setup = Setup(tmp_path, approvals=(harness_approval(),))
    with setup.create() as runtime:
        outcome = runtime.start()
        source = runtime.request.provider_binding.diagnosis_policy
    trace = [e.payload for e in outcome.trace.events]
    (proof,) = [x for x in trace if isinstance(x, DecisionEvidenceVerified)]
    (approved,) = [x for x in trace if isinstance(x, ObjectiveApprovalSet)]
    s, policy = proof.situation, hypothesis_policy(source)
    objectives = objective_evidence_at(trace[: trace.index(proof)], approved.approvals, s.state)
    report = diagnose_experimental_masking_hypotheses(DiagnosisRequest(s.state, s.scope, s.observations),
                                                      policy=policy, identities=setup.identities)  # fmt: skip
    s = replace(s, diagnosis=report)
    (hypothesis,) = report.candidates
    old = _coverage({"policy": source})
    exchange = build_claude_request(s, config=provider_config(), exchange_id="x", requested_at=UTC, objectives=objectives,
                                    coverage=HypothesisCoverageContext(policy, old.bands, old.fft_size))  # fmt: skip
    variants = [v["properties"]["type"]["const"] for v in response_schema_for(exchange.packet)["oneOf"]]
    assert sorted(variants) == ["abstain", "no_change", "propose_objective_action"]
    decision = proof.result.decision
    assert isinstance(assess_decision(s, DecisionResponse(decision), objectives), ReadyForAdmission)
    substituted = replace(decision, evidence_ids=hypothesis.evidence_ids)
    assert assess_decision(s, DecisionResponse(substituted), objectives).code is ObjectiveGateCode.EVIDENCE_UNCITED


def test_empty_measurements_omit_evidence_field_without_inventing_results(recorded_run):
    from autonomous_mixing.adapters.decision_agent.request import (
        PacketLimits,
        build_decision_packet,
    )
    from autonomous_mixing.adapters.decision_agent.response import response_schema_for

    s = recorded_run["hypothesis"]
    s = replace(s, observations=(), diagnosis=replace(s.diagnosis, candidates=()))
    packet = build_decision_packet(s, limits=PacketLimits(1 << 20), coverage=context(recorded_run))
    assert json.loads(packet.payload)["observations"] == []
    assert all("evidence_refs" not in v["properties"] for v in response_schema_for(packet)["oneOf"])


def test_hypothesis_method_cannot_cover_another_problem_family(recorded_run):
    from autonomous_mixing.adapters.decision_agent.request import project_decision_input

    s = recorded_run["hypothesis"]
    rows = list(s.diagnosis.coverage)
    rows[1] = replace(rows[1], method=context(recorded_run).policy.method)
    altered = replace(s, diagnosis=replace(s.diagnosis, coverage=tuple(rows)))
    with pytest.raises(ValueError, match="another problem family"):
        project_decision_input(altered, coverage=context(recorded_run))
