"""Increment B1 (ADR-051): the owned hypothesis binding and its runtime consumers through the composition API.

Real internal components over synthetic numerical WAVs (unit-test data only, never evaluation data). Only the provider and
the FL device are labelled doubles; no provider call, MIDI device, export from a DAW or dataset file. A hypothesis never
justifies an action here: every write below rests on a producer-approved objective, an engineering outcome and neither a
fault diagnosis nor a perceptual improvement.
"""

import copy
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import fields, replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from agent_runtime_support import Setup, harness_approval, provider_config
from masking_diagnosis_support import experimental_plan, experimental_policy
from test_claude_decision_maker import ABSTAIN, NO_CHANGE, received
from test_coordinator import payloads, request_with
from test_daw_cli_status import apply_guards, files
from test_daw_control_stems import controlled_setup, guarded_by_t2
from test_deeply_nested_stores import FL_DAMAGE, assert_released, damage_ledger
from test_r5a_decision_evidence import binding as screened_binding

from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal, _fingerprint
from autonomous_mixing.core.records import provider_run
from autonomous_mixing.core.records.daw_correction import DawCorrectionSuspended
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
from autonomous_mixing.core.records.decision_gate import ObjectiveGateCode, ObjectiveNotEstablished, ReadyForAdmission
from autonomous_mixing.core.records.diagnosis import DiagnosisReport, ProblemFamily
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.masking_diagnosis import (
    ExperimentalMaskingHypothesisPolicy,
    experimental_hypothesis_method,
)
from autonomous_mixing.core.records.provider_run import (
    DawAgentBinding,
    HypothesisProviderRunBinding,
    ProviderRunBinding,
)
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run_report import RunReport, RunSuspended
from autonomous_mixing.core.records.run_trace import OperationObserved
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.drivers import agent_runtime
from autonomous_mixing.drivers.agent_runtime import DawAgentRuntime, RuntimeRefusal
from autonomous_mixing.drivers.cli import main
from autonomous_mixing.drivers.diagnosis_runtime import ConfiguredDiagnosisSource

MODE = "interaction_hypotheses"
BOTH = pytest.mark.parametrize("mode", ["screened", MODE])


def hypothesis_policy(source=None):
    source = source or experimental_policy()
    return ExperimentalMaskingHypothesisPolicy(experimental_hypothesis_method(source), source)


def owned(**changes):
    base = screened_binding()
    values = dict(provider=base.provider, prompt=base.prompt, response_schema=base.response_schema,
                  diagnosis_policy=hypothesis_policy(), mapping_sha256="a" * 64, runtime_settings='{"schema":1}')  # fmt: skip
    return provider_run.DawHypothesisAgentBinding(**{**values, **changes})


def make(tmp_path, *, objective=True, gains=(0.0,), mode=MODE, **kwargs):
    approvals = (harness_approval(),) if objective else ()
    return Setup(tmp_path, approvals=approvals, gains=gains, diagnosis_mode=mode, **kwargs)


def suspended(tmp_path, **kwargs):
    setup = make(tmp_path, **kwargs)
    with setup.create() as runtime:
        result = runtime.start()
    assert isinstance(result, RunSuspended), result
    return setup, result


def reopen(setup, opened=None, **kwargs):
    """Reopen with counting external factories; ``opened`` lists every external construction."""
    opened = [] if opened is None else opened

    def provider(config, key):
        opened.append("provider")
        return setup.provider

    def fl(journal):
        opened.append("midi")
        return setup.fl_factory(journal)

    values = dict(config=setup.config, run_id=setup.request_id, provider_config=provider_config(),
                  api_key="unit-test-only", clock=setup.clock, identities=setup.identities,
                  provider_transport_factory=provider, fl_transport_factory=fl)  # fmt: skip
    return DawAgentRuntime.reopen(**{**values, **kwargs})


def writes(setup, kind="set_gain_db"):
    return [] if setup.world is None else [m for m in setup.world.sent if m["type"] == kind]


def scripted(setup, *replies):
    """Scripted provider replies: each a text, or a function of the packet giving a document."""
    pending = list(replies)

    def send(body, *, timeout_seconds):
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        setup.provider.calls.append(packet)
        reply = pending.pop(0)
        return received(reply if isinstance(reply, str) else json.dumps(reply(packet)))

    setup.provider.send = send


def objective_reply(packet, **changes):
    entry = packet["approved_objectives"][0]
    reply = {"type": "propose_objective_action",
             "action": {"operation": "set_track_gain", "track": entry["track"], "gain_db": 0.0},
             "addressed_objective": entry["objective"], "evidence_refs": entry["evidence_refs"],
             "expected_effect": "fixture", "rationale": "fixture",
             "justification": {"reasoning": "fixture", "uncertainty": "uncalibrated", "assumptions": [],
                               "limitations": []}}  # fmt: skip
    return {**reply, **changes}


# --- binding records and compatibility ----------------------------------------------------------------------------------


def test_the_owned_binding_round_trips_exactly_and_adds_only_the_settings():
    value = owned()
    assert isinstance(value, HypothesisProviderRunBinding) and not isinstance(value, DawAgentBinding)
    assert decode(loads(dumps(encode(value)))) == value
    assert encode(value)["$t"] == "provider_run.DawHypothesisAgentBinding"
    assert [f.name for f in fields(value)] == [
        "provider", "prompt", "response_schema", "diagnosis_policy", "mapping_sha256", "runtime_settings",
    ]  # fmt: skip


@pytest.mark.parametrize("name", ["mapping_sha256", "runtime_settings", "diagnosis_policy"])
def test_a_stored_owned_binding_with_a_missing_or_additional_field_is_refused(name):
    stored = loads(dumps(encode(owned())))
    missing = {**stored, "f": {k: v for k, v in stored["f"].items() if k != name}}
    extra = {**stored, "f": {**stored["f"], "mode": "screened"}}
    for bad in (missing, extra):
        with pytest.raises(ValueError, match="fields"):
            decode(bad)


@pytest.mark.parametrize("digest", ["x", "A" * 64, None, "a" * 63])
def test_the_owned_binding_validates_its_mapping_digest(digest):
    with pytest.raises(ValueError, match="mapping"):
        owned(mapping_sha256=digest)


def test_the_owned_binding_refuses_the_screened_policy():
    with pytest.raises(ValueError, match="hypothesis diagnosis policy"):
        owned(diagnosis_policy=experimental_policy())


@pytest.mark.parametrize(
    "settings",
    ["{} ", "[]", '{"api_key":"secret"}', '{"schema":NaN}', '{"nested":{"authorization":"secret"}}',
     '{"a":[{"x_secret":1}]}', None],
)  # fmt: skip
def test_both_owned_bindings_apply_the_same_settings_rules(settings):
    base = screened_binding()
    with pytest.raises(ValueError) as screened:
        DawAgentBinding(base.provider, base.prompt, base.response_schema, base.diagnosis_policy, settings)
    with pytest.raises(ValueError) as hypothesis:
        owned(runtime_settings=settings)
    assert str(hypothesis.value) == str(screened.value)


def test_existing_binding_encodings_are_byte_for_byte_unchanged():
    """Digests of the canonical text at 955b3ba, before this increment (literal prompt/schema references)."""
    base = replace(screened_binding(), prompt=VersionRef("pinned.prompt", "1"),
                   response_schema=VersionRef("pinned.schema", "1"))  # fmt: skip
    local = DawAgentBinding(base.provider, base.prompt, base.response_schema, base.diagnosis_policy, '{"schema":1}')
    pinned = {
        base: "283368ab83bd735b5e61606ea7ece36651859af46d6d6cda75f7972545a8160f",
        local: "214973d6db80d2ce9e11765a41e7fa065b26b86b865fecb5a528dc7c1180143a",
    }
    for value, digest in pinned.items():
        assert hashlib.sha256(dumps(encode(value)).encode()).hexdigest() == digest, type(value).__name__


def test_a_run_request_admits_only_the_supported_binding_types(tmp_path):
    setup = make(tmp_path, objective=False)
    with setup.create() as runtime:
        request = runtime.request
    assert type(request.provider_binding) is provider_run.DawHypothesisAgentBinding
    assert decode(loads(dumps(encode(request)))) == request
    value = request.provider_binding
    generic = HypothesisProviderRunBinding(*(getattr(value, f.name) for f in fields(HypothesisProviderRunBinding)))
    with pytest.raises(ValueError, match="not composed"):
        replace(request, provider_binding=generic)

    class Unsupported(provider_run.DawHypothesisAgentBinding):
        pass

    class UnsupportedScreened(ProviderRunBinding):
        pass

    base = screened_binding()
    for bad in (
        Unsupported(*(getattr(value, f.name) for f in fields(value))),
        UnsupportedScreened(*(getattr(base, f.name) for f in fields(base))),
    ):
        with pytest.raises(ValueError, match="unsupported provider binding"):
            replace(request, provider_binding=bad)


def test_the_owned_binding_needs_a_daw_session():
    with pytest.raises(ValueError, match="DAW session"):
        replace(request_with(), provider_binding=owned())
    assert replace(request_with(), provider_binding=screened_binding())  # the existing screened binding still does not


def test_the_accessor_returns_the_measurement_policy_and_never_the_outer_method():
    from autonomous_mixing.core.records.masking_diagnosis import measurement_policy_of

    source = experimental_policy()
    wrapped = hypothesis_policy(source)
    assert measurement_policy_of(source) is source and measurement_policy_of(wrapped) is source
    assert wrapped.method != measurement_policy_of(wrapped).method
    assert not hasattr(wrapped, "jobs") and not hasattr(wrapped, "measurement_plan")  # never transparent
    with pytest.raises(ValueError):
        measurement_policy_of(object())


# --- create -------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["hypothesis", "", None, True, "Screened"])
def test_an_unknown_mode_is_refused_before_any_artifact_or_transport(tmp_path, mode):
    setup = make(tmp_path)
    opened = []
    from agent_runtime_support import ALIGNMENT, LIMIT

    with pytest.raises(ValueError, match="diagnosis mode"):
        DawAgentRuntime.create(
            config=setup.config, run_id=setup.request_id, preparation=setup.preparation, request_factory=setup.request,
            provider_config=provider_config(), api_key="unit-test-only", max_evidence_bytes=LIMIT,
            max_audit_record_bytes=LIMIT, known_alignments=frozenset({ALIGNMENT.method}), diagnosis_mode=mode,
            provider_transport_factory=lambda *a: opened.append(a), fl_transport_factory=lambda *a: opened.append(a),
        )  # fmt: skip
    assert opened == [] and list(setup.config.run_store_dir.iterdir()) == [] and not setup.config.fl_journal.exists()


def test_the_default_and_explicit_screened_modes_build_the_same_existing_binding(tmp_path):
    bindings = []
    for name, mode in (("default", None), ("explicit", "screened")):
        root = tmp_path / name
        root.mkdir()
        setup = make(root, objective=False, mode=mode)
        with setup.create() as runtime:
            assert type(runtime.request.provider_binding) is DawAgentBinding
            bindings.append(json.loads(runtime.request.provider_binding.runtime_settings))
    assert set(bindings[0]) == set(bindings[1])
    assert not any("mode" in key for key in bindings[0])  # the binding type is the only mode


def test_create_binds_the_outer_method_the_mapping_and_the_same_prepared_support(tmp_path):
    from autonomous_mixing.adapters.decision_agent.coverage import HypothesisCoverageContext, mapping_sha256

    setup = make(tmp_path)
    with setup.create() as runtime:
        value = runtime.request.provider_binding
        coverage = runtime.decision_maker.coverage
        source = value.diagnosis_policy.source_policy
        assert value.diagnosis_policy.method == experimental_hypothesis_method(source)
        assert isinstance(coverage, HypothesisCoverageContext) and coverage.policy == value.diagnosis_policy
        assert value.mapping_sha256 == mapping_sha256(coverage)
        assert source.screening == setup.preparation.experimental_policy  # thresholds are not copied or changed
        assert runtime.request.configuration.analysis_spec.ref == source.measurement_plan.specification
        text = value.runtime_settings
    assert "unit-test-only" not in text
    assert setup.provider.calls == [] and setup.world is None


# --- hypothesis-only runs ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("reply, reason", [(ABSTAIN, R.INSUFFICIENT_EVIDENCE), (NO_CHANGE, R.NO_CHANGE_PROPOSED)])
def test_a_hypothesis_only_run_keeps_the_state_or_abstains_without_any_effect(tmp_path, reply, reason):
    setup = make(tmp_path, objective=False)
    scripted(setup, reply)
    with setup.create() as runtime:
        report = runtime.start()
    assert isinstance(report, RunReport) and report.final_run.termination_reason is reason
    (packet,) = setup.provider.calls
    assert packet["diagnosis"]["problem_candidates"] == [] and len(packet["diagnosis"]["interaction_hypotheses"]) == 1
    assert not packet["decision_options"]["propose_action"]["available"]
    assert report.final_run.usage.attempts == 0 and report.authoritative.sequence == 0
    assert report.final_run.outcome.value == "abstained"  # neither outcome claims success
    assert setup.world is None and list((tmp_path / "exports").iterdir()) == []
    assert payloads(report, DecisionEvidenceVerified) and not payloads(report, ReadyForAdmission)
    with pytest.raises(RuntimeRefusal, match="not resumable"):
        reopen(setup, opened := [])
    assert opened == []


def test_a_forged_hypothesis_proposal_fails_in_the_parser_without_attempt_or_write(tmp_path):
    setup = make(tmp_path, objective=False)

    def forged(packet):
        (hypothesis,) = packet["diagnosis"]["interaction_hypotheses"]
        reply = objective_reply({"approved_objectives": [{"track": packet["actions"]["set_track_gain"][0]["track"],
                                                          "objective": None, "evidence_refs": None}]})  # fmt: skip
        del reply["addressed_objective"]
        return {**reply, "type": "propose_action", "addressed_problem_candidates": [hypothesis["alias"]],
                "evidence_refs": hypothesis["evidence_refs"]}  # fmt: skip

    scripted(setup, forged)
    with setup.create() as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is R.DECISION_FAILED
    assert "not an action basis" in report.final_run.termination_explanation
    assert report.final_run.usage.attempts == 0 and len(setup.provider.calls) == 1 and setup.world is None


def test_a_direct_decision_source_is_stopped_by_the_provider_evidence_gate(tmp_path):
    """A decision with no audited exchange is refused before the core gate, so no attempt is charged on this path."""
    from test_coordinator import propose

    setup = make(tmp_path, objective=False)
    with setup.create() as runtime:
        runtime.decision_maker = SimpleNamespace(decide=lambda situation, objectives=(): propose(-1.0)(situation, 1))
        report = runtime.start()
    assert report.final_run.termination_reason is R.DECISION_FAILED
    assert report.final_run.usage.attempts == 0 and setup.provider.calls == [] and setup.world is None


def test_neither_a_mismatched_evidence_claim_nor_the_core_gate_lets_a_hypothesis_proposal_through(tmp_path):
    """Labelled fault injection: an evidence source that vouches for a direct decision is refused by the evidence record
    itself; the core gate would block the proposal in this run's own Situation anyway (Increment A pins its charge)."""
    from test_coordinator import propose

    from autonomous_mixing.core.admission.decision_gate import assess_decision
    from autonomous_mixing.core.records.decision_gate import EvidenceBlocked

    setup = make(tmp_path, objective=False)
    scripted(setup, NO_CHANGE)
    held = {}
    with setup.create() as runtime:
        audited, real = runtime.decision_maker, runtime.evidence.verify

        def decide(situation, objectives=()):
            held.update(situation=situation, audited=audited.decide(situation), direct=propose(-1.0)(situation, 1))
            return held["direct"]

        runtime.decision_maker = SimpleNamespace(decide=decide)
        runtime.evidence.verify = lambda situation, result, objectives=(): replace(
            real(situation, held["audited"]), result=held["direct"].value
        )
        with pytest.raises(ValueError, match="completed decision differs"):
            runtime.start()
        snapshot = runtime.journal.snapshot().value
    assert not [e for e in snapshot.events if isinstance(e.payload, (ReadyForAdmission, DecisionEvidenceVerified))]
    assert snapshot.events[-1].usage.attempts == 0 and setup.world is None
    (candidate,) = held["situation"].diagnosis.candidates
    blocked = assess_decision(held["situation"], held["direct"].value)
    assert isinstance(blocked, EvidenceBlocked) and blocked.blocked_candidate_ids == (candidate.candidate_id,)


# --- diagnosis and analysis provenance in the loop -----------------------------------------------------------------------


def altered_source(runtime, change):
    real = runtime.diagnosis.diagnose

    def diagnose(request):
        return Success(change(real(request).value))

    runtime.diagnosis = SimpleNamespace(diagnose=diagnose)


def drop_masking(report: DiagnosisReport) -> DiagnosisReport:
    return replace(report, candidates=(), coverage=tuple(c for c in report.coverage
                                                         if c.family is not ProblemFamily.MASKING))  # fmt: skip


def name_other_family(report: DiagnosisReport) -> DiagnosisReport:
    return replace(report, coverage=tuple(
        replace(c, method=VersionRef("fixture.other", "1")) if c.family is ProblemFamily.PHASE_INTERACTION else c
        for c in report.coverage))  # fmt: skip


def relabel(method):
    def change(report):
        rows = tuple(replace(c, method=method(c.method)) if c.family is ProblemFamily.MASKING else c
                     for c in report.coverage)  # fmt: skip
        return replace(report, coverage=rows, candidates=())

    return change


@pytest.mark.parametrize(
    "change",
    [drop_masking, name_other_family, relabel(lambda m: VersionRef(m.name, m.version + "x")),
     relabel(lambda m: VersionRef("p1.experimental.diagnosis", m.version))],
)  # fmt: skip
def test_a_diagnosis_that_is_not_exactly_the_outer_rule_stops_before_any_provider_call(tmp_path, change):
    setup = make(tmp_path)
    with setup.create() as runtime:
        altered_source(runtime, change)
        report = runtime.start()
    assert isinstance(report, RunReport), report
    assert report.final_run.termination_reason is R.RUNTIME_CONTRACT_FAILED
    assert "invalid diagnosis response" in report.final_run.termination_explanation
    assert setup.provider.calls == [] and setup.world is None and report.final_run.usage.decision_calls == 0


def test_the_screened_source_of_the_same_plan_is_not_the_outer_rule(tmp_path):
    setup = make(tmp_path)
    with setup.create() as runtime:
        source = runtime.request.provider_binding.diagnosis_policy.source_policy
        runtime.diagnosis = ConfiguredDiagnosisSource(policy=source, identities=setup.identities)
        report = runtime.start()
    assert report.final_run.termination_reason is R.RUNTIME_CONTRACT_FAILED
    assert setup.provider.calls == [] and setup.world is None


def tampered_evidence(response, damage):
    """Labelled tampering that bypasses the record's own constructor check, so the later check is the one tested."""
    changed = copy.copy(response)
    evidence = () if damage == "missing" else tuple(replace(e, prepared_digest="0" * 64) for e in response.evidence)
    object.__setattr__(changed, "evidence", evidence)
    return changed


@BOTH
@pytest.mark.parametrize("damage", ["missing", "other plan"])
def test_analysis_evidence_of_another_prepared_plan_is_refused(tmp_path, mode, damage):
    setup = make(tmp_path, mode=mode)
    with setup.create() as runtime:
        real = runtime.analyzer

        def analyze(request):
            return Success(tampered_evidence(real.analyze(request).value, damage))

        runtime.analyzer = SimpleNamespace(analyze=analyze)
        report = runtime.start()
    assert report.final_run.termination_reason is R.RUNTIME_CONTRACT_FAILED
    assert "plan/evidence" in report.final_run.termination_explanation
    assert setup.provider.calls == [] and setup.world is None


# --- an independent objective beside a hypothesis -----------------------------------------------------------------------


def test_an_approved_objective_is_suspended_and_accepted_in_process(tmp_path):
    from autonomous_mixing.drivers.daw_commands import describe_outcome

    setup = make(tmp_path)
    with setup.create() as runtime:
        first = runtime.start()
        assert isinstance(first, RunSuspended), first
        (packet,) = setup.provider.calls
        assert len(packet["diagnosis"]["interaction_hypotheses"]) == 1
        assert packet["diagnosis"]["problem_candidates"] == []
        report = runtime.continue_export(first, setup.export(first))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET and report.authoritative.sequence == 1
    assert len(writes(setup)) == 1 and len(setup.provider.calls) == 1
    text = describe_outcome(report, run_id="run-1", tool_path="tool.json")
    assert "objective-driven engineering action" in text and "not a masking correction" in text
    assert "improved" not in text and "fault" not in text


@pytest.mark.parametrize("case, code", [
    ("uncited", ObjectiveGateCode.EVIDENCE_UNCITED), ("direction", ObjectiveGateCode.DIRECTION_MISMATCH),
])  # fmt: skip
def test_an_objective_proposal_still_needs_its_own_evidence_and_direction(tmp_path, case, code):
    setup = make(tmp_path)

    def reply(packet):
        base = objective_reply(packet)
        if case == "uncited":  # hypothesis observations cannot replace the target's evidence
            return {**base, "evidence_refs": packet["diagnosis"]["interaction_hypotheses"][0]["evidence_refs"]}
        return {**base, "action": {**base["action"], "gain_db": 2.0}}

    scripted(setup, reply)
    with setup.create() as runtime:
        report = runtime.start()
    (blocked,) = payloads(report, ObjectiveNotEstablished)
    assert blocked.code is code
    assert report.authoritative.sequence == 0 and setup.world is None


def test_an_objective_proposal_for_another_track_is_not_applied(tmp_path):
    setup = make(tmp_path)

    def reply(packet):
        base = objective_reply(packet)
        (other,) = [t["alias"] for t in packet["tracks"] if t["alias"] != base["action"]["track"]]
        return {**base, "action": {**base["action"], "track": other}}

    scripted(setup, reply)
    with setup.create() as runtime:
        report = runtime.start()
    assert isinstance(report, RunReport) and report.authoritative.sequence == 0 and setup.world is None
    assert not payloads(report, ReadyForAdmission)


def test_a_zero_write_budget_blocks_an_established_objective_before_any_write(tmp_path):
    from autonomous_mixing.core.records.budgets import BudgetLimits

    setup = make(tmp_path)
    original = setup.request

    def no_writes(plan, diagnostics):
        request = original(plan, diagnostics)
        limits = BudgetLimits(4, 3, 0, 7, 120.0, 0)
        return replace(request, configuration=replace(request.configuration, budget_limits=limits))

    setup.request = no_writes
    with setup.create() as runtime:
        report = runtime.start()
    assert payloads(report, ReadyForAdmission) and report.authoritative.sequence == 0
    assert writes(setup) == [] and report.final_run.usage.daw_writes == 0
    assert "budget" in report.final_run.termination_explanation


def stem_guarded(setup):
    """A fixture guard on the stem's own level that a -3 dB change breaks and a -2 dB change does not."""
    from autonomous_mixing.core.records.identifiers import ConditionId
    from autonomous_mixing.core.records.observation import MeasuredScalar
    from autonomous_mixing.core.records.verification import BaselineReference, DeltaGuard
    from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement

    original = setup.request

    def request(plan, definitions):
        base = original(plan, definitions)
        criteria = base.configuration.criteria
        guard = DeltaGuard(ConditionId("stem-guard"), criteria.targets[0].selector, BaselineReference.INITIAL,
                           MeasuredScalar(2.5, "dBFS"))  # fmt: skip
        measurement = ConditionMeasurement(guard.condition_id, base.measurements[0].definition)
        return replace(
            base,
            configuration=replace(base.configuration, criteria=replace(criteria, guards=(*criteria.guards, guard))),
            measurements=(*base.measurements, measurement),
        )

    setup.request = request
    return setup


def test_a_rejected_export_is_restored_and_a_later_round_is_decided_again(tmp_path):
    setup = stem_guarded(make(tmp_path, gains=(-1.0, 0.0)))
    with setup.create() as runtime:
        first = runtime.start()
        second = runtime.continue_export(first, setup.export(first))
        assert isinstance(second, RunSuspended), second
        assert second.checkpoint_event.payload.accepted.sequence == 0 and len(writes(setup, "restore_gain")) == 1
        assert len(setup.provider.calls) == 2 and setup.provider.calls[1]["history"]
        report = runtime.continue_export(second, setup.export(second))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET
    assert len(writes(setup)) == 2


def intermediate(tmp_path, gains):
    """An objective that the first accepted write improves but does not meet (fixture values, no tuning)."""
    from agent_runtime_support import RATE, T1

    from autonomous_mixing.core.records.masking_measurement import BandRegion
    from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar, TimeRange

    frames, threshold = 69120, MeasuredScalar(-15.8, "dBFS")
    approval = harness_approval(scope=AnalysisScope((T1,), TimeRange(0, frames / RATE)), threshold=threshold)
    setup = Setup(tmp_path, frames=frames, region=BandRegion("main-tone-test-band", (5,)), gains=gains,
                  approvals=(approval,), diagnosis_mode=MODE)  # fmt: skip
    original = setup.request

    def request(plan, definitions):
        base = original(plan, definitions)
        criteria = base.configuration.criteria
        target = replace(criteria.targets[0], threshold=threshold)
        return replace(base, configuration=replace(base.configuration, criteria=replace(criteria, targets=(target,))))

    setup.request = request
    return setup


def test_an_accepted_intermediate_write_then_abstention_keeps_the_accepted_state(tmp_path):
    setup = intermediate(tmp_path, gains=(0.0,))
    with setup.create() as runtime:
        first = runtime.start()
        report = runtime.continue_export(first, setup.export(first))
    assert isinstance(report, RunReport), report
    assert report.final_run.termination_reason is R.INSUFFICIENT_EVIDENCE
    assert report.authoritative.sequence == 1 and len(writes(setup)) == 1 and writes(setup, "restore_gain") == []
    assert len(setup.provider.calls) == 2


def test_an_accepted_intermediate_write_leads_to_a_second_round_after_a_reopen(tmp_path):
    setup = intermediate(tmp_path, gains=(0.0, -2.0))
    with setup.create() as runtime:
        first = runtime.start()
    with reopen(setup) as runtime:
        second = runtime.continue_export(runtime.suspended, setup.export(first))
        assert isinstance(second, RunSuspended), second
    assert second.checkpoint_event.payload.accepted.sequence == 1
    with reopen(setup) as runtime:
        assert runtime.suspended.checkpoint_event == second.checkpoint_event
        report = runtime.continue_export(runtime.suspended, setup.export(second))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET and report.authoritative.sequence == 2
    assert len(setup.provider.calls) == 2 and len(writes(setup)) == 2


def test_a_lost_write_reply_recovers_exactly_and_authority_is_unchanged(tmp_path):
    from autonomous_mixing.adapters.fl_studio import protocol

    setup = make(tmp_path)
    original = setup.fl_factory

    def lost_write(journal):
        transport = original(journal)
        send = transport.send

        def send_losing_apply(raw):
            if protocol.decode(raw)["type"] == "set_gain_db":
                setup.world.lose_next_reply = True
            send(raw)

        transport.send = send_losing_apply
        return transport

    setup.fl_factory = lost_write
    with setup.create() as runtime:
        report = runtime.start()
        assert not runtime.controller.control_state().value.unresolved
    assert report.final_run.termination_reason is R.RENDER_FAILED and report.authoritative.sequence == 0
    assert len(writes(setup)) == 1 and len(writes(setup, "restore_gain")) == 1


@pytest.mark.parametrize("t2_gain, accepted", [(1.0, True), (10 ** (0.2 / 20), False)])
def test_a_declared_control_stem_is_exported_fresh_and_verified_after_a_reopen(tmp_path, t2_gain, accepted):
    from agent_runtime_support import T2

    from autonomous_mixing.core.records.artifacts import ArtifactKind

    setup = guarded_by_t2(controlled_setup(tmp_path, gains=(0.0,), approvals=(harness_approval(),),
                                           diagnosis_mode=MODE))  # fmt: skip
    with setup.create() as runtime:
        first = runtime.start()
    assert isinstance(first, RunSuspended), first
    outputs = first.checkpoint_event.payload.awaiting.request.outputs
    assert any(o.kind is ArtifactKind.STEM and o.source_track_ids == (T2,) for o in outputs)
    with reopen(setup) as runtime:
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended, t2_gain=t2_gain))
    assert (report.authoritative.sequence == 1) is accepted
    assert len(writes(setup, "restore_gain")) == (0 if accepted else 1)


# --- reopen, restart and duplicates ------------------------------------------------------------------------------------------


def test_reopen_restores_the_recorded_mode_and_continues_without_resending(tmp_path):
    setup, first = suspended(tmp_path)
    with reopen(setup, provider_config=None) as runtime:  # the recorded identity decides the provider settings
        assert runtime.request == first.request
        assert type(runtime.request.provider_binding) is provider_run.DawHypothesisAgentBinding
        assert runtime.suspended.checkpoint_event == first.checkpoint_event
        assert runtime.objectives == (harness_approval(),)
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET
    assert len(setup.provider.calls) == 1 and len(writes(setup)) == 1
    with pytest.raises(RuntimeRefusal, match="finished"):
        reopen(setup, opened := [])
    assert opened == []


def test_a_duplicate_continuation_in_one_process_resends_nothing(tmp_path):
    setup, first = suspended(tmp_path)
    manifest = setup.export(first)
    with reopen(setup) as runtime:
        held = runtime.suspended
        runtime.continue_export(held, manifest)
        calls, sent = len(setup.provider.calls), list(setup.world.sent)
        again = runtime.continue_export(held, manifest)
        assert not isinstance(again, (RunReport, RunSuspended))
    assert len(setup.provider.calls) == calls and setup.world.sent == sent


def test_a_reopened_runtime_accepts_no_mode_choice():
    import inspect

    assert "diagnosis_mode" not in inspect.signature(DawAgentRuntime.reopen).parameters
    assert "diagnosis_mode" in inspect.signature(DawAgentRuntime.create).parameters


def rewrite(setup, change):
    """Replace the stored run request's canonical record (and fingerprint): labelled tampering, never a repair."""
    path = setup.config.store_path("run-1")
    connection = sqlite3.connect(path)
    try:
        first = "seq = (SELECT MIN(seq) FROM events)"
        (text,) = connection.execute(f"SELECT record_json FROM events WHERE {first}").fetchone()
        event = loads(text)
        request = event["f"]["payload"]["f"]
        request["provider_binding"] = change(request["provider_binding"])
        changed = dumps(event)
        with connection:
            connection.execute(f"UPDATE events SET record_json = ?, fingerprint = ? WHERE {first}",
                               (changed, _fingerprint(changed)))  # fmt: skip
    finally:
        connection.close()


def field(name, value):
    return lambda stored: {**stored, "f": {**stored["f"], name: value}}


def as_screened(stored):
    kept = {k: v for k, v in stored["f"].items() if k not in ("mapping_sha256", "diagnosis_policy")}
    source = stored["f"]["diagnosis_policy"]["f"]["source_policy"]
    return {"$t": "provider_run.DawAgentBinding", "f": {**kept, "diagnosis_policy": source}}


def as_generic(stored):
    kept = {k: v for k, v in stored["f"].items() if k != "runtime_settings"}
    return {"$t": "provider_run.HypothesisProviderRunBinding", "f": kept}


def wrong_outer_method(stored):
    policy = stored["f"]["diagnosis_policy"]
    source_method = policy["f"]["source_policy"]["f"]["method"]
    return field("diagnosis_policy", {**policy, "f": {**policy["f"], "method": source_method}})(stored)


def other_plan(stored):
    plan = experimental_plan(digest="b" * 64)
    return field("diagnosis_policy", encode(hypothesis_policy(experimental_policy(plan))))(stored)


def assert_refused_untouched(setup, match, **kwargs):
    """Refused before any provider or MIDI construction, with every stored file byte-identical; never repaired."""
    before, sent, calls = files(setup.root), list(setup.world.sent), len(setup.provider.calls)
    opened = []
    with pytest.raises(RuntimeRefusal, match=match):
        reopen(setup, opened, **kwargs)
    assert opened == []
    assert setup.world.sent == sent and len(setup.provider.calls) == calls
    assert files(setup.root) == before


TAMPERED = {
    "mapping": (field("mapping_sha256", "0" * 64), "mapping"),
    "mode to screened": (as_screened, "evidence"),
    "mode to generic": (as_generic, "run store"),
    "outer method": (wrong_outer_method, "run store"),
    "another plan": (other_plan, "manifest"),
    "prompt v4": (field("prompt", encode(VersionRef("autonomous_mixing.claude_prompt", "4"))), "drift"),
    "response schema": (field("response_schema", encode(VersionRef("autonomous_mixing.decision_response", "2"))), "drift"),
    "local settings": (
        lambda s: field("runtime_settings", s["f"]["runtime_settings"].replace('"session-1"', '"session-2"'))(s), "drift"),
}  # fmt: skip


@pytest.mark.parametrize("case", sorted(TAMPERED))
def test_a_tampered_stored_binding_is_refused_before_external_construction(tmp_path, case):
    change, match = TAMPERED[case]
    setup, _ = suspended(tmp_path)
    rewrite(setup, change)
    assert_refused_untouched(setup, match)


def test_a_screened_run_is_never_translated_into_a_hypothesis_run(tmp_path):
    from autonomous_mixing.adapters.decision_agent.coverage import mapping_sha256

    setup, first = suspended(tmp_path, mode=None, objective=False)
    assert type(first.request.provider_binding) is DawAgentBinding
    policy = hypothesis_policy(first.request.provider_binding.diagnosis_policy)
    digest = mapping_sha256(agent_runtime._coverage(policy))
    rewrite(setup, lambda s: {"$t": "provider_run.DawHypothesisAgentBinding",
                              "f": {**s["f"], "diagnosis_policy": encode(policy), "mapping_sha256": digest}})  # fmt: skip
    assert_refused_untouched(setup, "evidence")


def test_a_changed_model_mapping_is_refused_before_external_construction(tmp_path, monkeypatch):
    setup, _ = suspended(tmp_path)
    bands = agent_runtime.dist10_long_band_fft_bins()
    (first, *rest) = bands[1]
    changed = (bands[0], ((first[0], first[1], 0.5), *rest), *bands[2:])
    monkeypatch.setattr(agent_runtime, "dist10_long_band_fft_bins", lambda: changed)
    assert_refused_untouched(setup, "mapping")


def test_another_provider_configuration_is_refused(tmp_path):
    setup, _ = suspended(tmp_path)
    assert_refused_untouched(setup, "drift", provider_config=replace(provider_config(), model="other"))


def _runtime_directory(setup):
    return setup.config.run_store_dir / "run-1.runtime"


def remove_manifest(directory):
    next((directory / "plans").glob("*.json")).unlink()


def alter_manifest(directory):
    path = next((directory / "plans").glob("*.json"))
    path.write_bytes(path.read_bytes().replace(b"t1", b"t9", 1))


def remove_evidence(directory):
    next((directory / "evidence").glob("*.json")).unlink()


def alter_evidence(directory):
    path = next((directory / "evidence").glob("*.json"))
    path.write_bytes(path.read_bytes() + b" ")


def alter_audit(directory):
    connection = sqlite3.connect(directory / "decisions.sqlite")
    with connection:
        connection.execute("DELETE FROM phases")
    connection.close()


def alter_objective(directory):
    path = next((directory / "objectives").iterdir())
    path.write_bytes(path.read_bytes().replace(b"Approved", b"approved"))


DAMAGE = {
    remove_manifest: "manifest is unusable",
    alter_manifest: "manifest is unusable",
    remove_evidence: "evidence cannot be verified",
    alter_evidence: "evidence cannot be verified",
    alter_audit: "evidence cannot be verified",
    alter_objective: "frozen objective approvals were altered",
}


@BOTH
@pytest.mark.parametrize("damage", list(DAMAGE))
def test_missing_or_altered_stored_evidence_is_refused_before_external_construction(tmp_path, mode, damage):
    """Both owned modes: the reopen order now verifies everything before constructing a provider or MIDI transport."""
    setup, _ = suspended(tmp_path, mode=mode)
    damage(_runtime_directory(setup))
    assert_refused_untouched(setup, DAMAGE[damage])


def test_an_unresumable_run_constructs_no_external_transport(tmp_path):
    """Control for both reasons a stored run may not resume: here the recorded suspension was continued and finished."""
    setup, first = suspended(tmp_path, mode="screened", objective=False)
    with reopen(setup) as runtime:
        runtime.continue_export(runtime.suspended, setup.export(first))
    assert_refused_untouched(setup, "not resumable")


def test_the_evidence_verifier_detects_a_plan_association_of_another_plan(tmp_path):
    """The historical check reads the source plan; the outer wrapper has no plan of its own."""
    setup, first = suspended(tmp_path)
    with reopen(setup) as runtime:
        snapshot = runtime.journal.snapshot().value
        assert runtime.evidence.verify_run(snapshot) is None
        events = []
        for event in snapshot.events:
            payload = event.payload
            if isinstance(payload, OperationObserved) and getattr(payload.outcome, "evidence", ()):
                outcome, payload = tampered_evidence(payload.outcome, "other plan"), copy.copy(payload)
                object.__setattr__(payload, "outcome", outcome)
            events.append(SimpleNamespace(event_id=event.event_id, payload=payload))
        assert "another frozen plan" in runtime.evidence.verify_run(SimpleNamespace(events=tuple(events)))


# --- new processes -------------------------------------------------------------------------------------------------------------


def child(directory, command, *, crash=None):
    env = dict(os.environ)
    if crash is not None:
        env["B1_CHILD_CRASH"] = crash
    script = Path(__file__).with_name("hypothesis_runtime_child.py")
    done = subprocess.run([sys.executable, str(script), str(directory), command], capture_output=True, text=True,
                          env=env, cwd=str(Path(__file__).parents[2]))  # fmt: skip
    return done, json.loads(done.stdout.splitlines()[-1]) if done.stdout.strip() else None


def counts(directory):
    return (json.loads((directory / "provider_calls.json").read_text()),
            len(json.loads((directory / "host.json").read_text())["writes"]))  # fmt: skip


def started_in_a_child(tmp_path):
    setup = make(
        tmp_path
    )  # before the run: a WAV header holds a timestamp, so rewriting an input later changes its hash
    done, shown = child(tmp_path, "start")
    assert done.returncode == 0, done.stderr
    assert shown == {"binding": "DawHypothesisAgentBinding", "outcome": "RunSuspended", "decision_calls": 1}
    store = SqliteRunJournal.open_read_only(setup.config.store_path("run-1"))
    try:
        checkpoint = store.snapshot().value.events[-1]
    finally:
        store.close()
    assert isinstance(checkpoint.payload, DawCorrectionSuspended)
    manifest = setup.export(SimpleNamespace(checkpoint_event=checkpoint))
    (tmp_path / "manifest.json").write_text(dumps(encode(manifest)), encoding="utf-8")


def test_a_new_process_continues_the_recorded_mode_once_and_refuses_a_duplicate(tmp_path):
    started_in_a_child(tmp_path)
    assert counts(tmp_path) == (1, 1)
    done, shown = child(tmp_path, "continue")
    assert done.returncode == 0, done.stderr
    assert shown["binding"] == "DawHypothesisAgentBinding" and shown["sequence"] == 1 and shown["decision_calls"] == 1
    assert counts(tmp_path) == (1, 1)  # neither the decision nor the write was resent
    done, shown = child(tmp_path, "continue")
    assert done.returncode == 4 and "finished" in shown["refused"]
    assert counts(tmp_path) == (1, 1)


def test_an_interrupted_continuation_is_not_adopted_by_a_new_process(tmp_path):
    started_in_a_child(tmp_path)
    crashed, _ = child(tmp_path, "continue", crash="after_continuation_started")
    assert crashed.returncode == 77, crashed.stderr
    before = counts(tmp_path)
    done, shown = child(tmp_path, "continue")
    assert done.returncode == 4 and "continuation_interrupted" in shown["refused"]
    assert counts(tmp_path) == before == (1, 1)


# --- read-only status --------------------------------------------------------------------------------------------------------


def status(setup, *args):
    return main(["daw", "status", "--config", str(setup.config.path), *args])


@BOTH
def test_status_shows_the_mode_and_digests_read_only_in_json_and_plain_form(tmp_path, monkeypatch, capsys, mode):
    setup, first = suspended(tmp_path, mode=mode)
    value = first.request.provider_binding
    policy = value.diagnosis_policy
    source = policy if mode == "screened" else policy.source_policy
    before = files(tmp_path)
    apply_guards(monkeypatch)
    assert status(setup, "--run-id", "run-1", "--json") == 4
    shown = json.loads(capsys.readouterr().out)
    assert status(setup, "--run-id", "run-1") == 4
    plain = capsys.readouterr().out
    assert files(tmp_path) == before
    provider = shown["provider"]
    assert shown["classification"] == "provider_evidence_unavailable" and shown["recorded_state"]["verified"] is False
    assert shown["recorded_state"]["classification"] == "suspended_resumable"
    assert provider["binding"] == type(value).__name__ and provider["diagnosis_mode"] == mode
    assert provider["diagnosis_method"] == f"{policy.method.name}@{policy.method.version}"
    assert provider["prepared_plan_sha256"] == source.measurement_plan.prepared_digest
    assert provider["runtime_settings_sha256"] == hashlib.sha256(value.runtime_settings.encode()).hexdigest()
    assert f"diagnosis mode {mode}" in plain and provider["prepared_plan_sha256"] in plain
    if mode == MODE:
        assert provider["band_mapping_sha256"] == value.mapping_sha256 and value.mapping_sha256 in plain
        assert "informational, not an action basis" in plain
        assert policy.method.version in plain and "p1.experimental.interaction_hypothesis" in plain
    else:
        assert "band_mapping_sha256" not in provider and "informational" not in plain
    for text in (json.dumps(shown), plain):
        assert value.runtime_settings not in text and str(setup.config.fl_journal) not in text
        assert str(setup.config.run_store_dir) not in text and "improvement" not in text and "fault" not in text


def test_status_lists_a_healthy_hypothesis_run_beside_unsupported_and_corrupt_stores(tmp_path, monkeypatch, capsys):
    setup, _ = suspended(tmp_path)
    good = setup.config.store_path("run-1")
    stores = setup.config.run_store_dir
    keep = good.read_bytes()
    rewrite(setup, as_generic)
    shutil.copyfile(good, stores / "generic.sqlite")
    good.write_bytes(keep)
    rewrite(setup, wrong_outer_method)
    shutil.copyfile(good, stores / "forged.sqlite")
    good.write_bytes(keep)
    (stores / "garbage.sqlite").write_bytes(b"not a database")
    before = files(tmp_path)
    apply_guards(monkeypatch)
    status(setup, "--json")
    shown = {row["run_id"]: row for row in json.loads(capsys.readouterr().out)}
    status(setup)
    plain = capsys.readouterr().out
    assert shown["run-1"]["provider"]["diagnosis_mode"] == MODE
    for name in ("generic", "forged", "garbage"):
        assert shown[name]["classification"] in ("unavailable", "unreadable") and "provider" not in shown[name]
        assert f"{name}: {shown[name]['classification']}" in plain
    assert "run-1: provider_evidence_unavailable" in plain
    assert files(tmp_path) == before


def test_status_keeps_unavailable_fl_facts_and_a_busy_store_as_they_are(tmp_path, monkeypatch, capsys):
    setup, _ = suspended(tmp_path)
    holder = SqliteRunJournal.open(setup.config.store_path("run-1"))
    try:
        with monkeypatch.context() as guarded:
            apply_guards(guarded)
            status(setup, "--run-id", "run-1", "--json")
            assert json.loads(capsys.readouterr().out)["classification"] == "in_use"
    finally:
        holder.close()
    setup.config.fl_journal.write_bytes(b"not an FL journal")
    apply_guards(monkeypatch)
    status(setup, "--run-id", "run-1", "--json")
    shown = json.loads(capsys.readouterr().out)
    assert shown["fl"]["available"] is False and shown["recorded_state"]["classification"] != "suspended_resumable"
    assert shown["provider"]["diagnosis_mode"] == MODE


def test_status_survives_a_store_that_becomes_busy_after_its_open(tmp_path, monkeypatch, capsys):
    from test_daw_cli_status import _no_downstream_access, _reader_spy

    setup, _ = suspended(tmp_path)
    real_exclusive = SqliteRunJournal.open.__func__
    apply_guards(monkeypatch)
    holders = []
    with monkeypatch.context() as guarded:
        _reader_spy(guarded, after_open=lambda path, reader: holders.append(real_exclusive(SqliteRunJournal, path)))
        _no_downstream_access(guarded)
        try:
            status(setup, "--run-id", "run-1", "--json")
            shown = json.loads(capsys.readouterr().out)
        finally:
            for holder in holders:
                holder.close()
    assert shown["classification"] in ("unavailable", "in_use") and "provider" not in shown


# --- damaged local stores: typed refusals, released locks and no local side effect -------------------------------------------

DEEP = '{"a":' * 5000 + "1" + "}" * 5000


def deep_row(setup):
    connection = sqlite3.connect(setup.config.store_path("run-1"))
    text = "[" * 100000 + "]" * 100000
    with connection:
        connection.execute("UPDATE events SET record_json = ?, fingerprint = ? WHERE seq = (SELECT MIN(seq) FROM events)",
                           (text, _fingerprint(text)))  # fmt: skip
    connection.close()


DEEPLY_NESTED = {"row": deep_row, "settings": lambda setup: rewrite(setup, field("runtime_settings", DEEP))}


@BOTH
@pytest.mark.parametrize("case", sorted(DEEPLY_NESTED))
def test_a_deeply_nested_store_never_hides_the_other_runs_from_status(tmp_path, monkeypatch, capsys, mode, case):
    setup, _ = suspended(tmp_path, mode=mode)
    good = setup.config.store_path("run-1")
    keep = good.read_bytes()
    DEEPLY_NESTED[case](setup)
    good.replace(good.with_name("deep.sqlite"))
    good.write_bytes(keep)
    before = files(tmp_path)
    apply_guards(monkeypatch)
    status(setup, "--json")
    shown = {row["run_id"]: row for row in json.loads(capsys.readouterr().out)}
    status(setup)
    plain = capsys.readouterr().out
    assert shown["deep"]["classification"] in ("unavailable", "unreadable") and "provider" not in shown["deep"]
    assert shown["run-1"]["classification"] == "provider_evidence_unavailable"
    assert "deep: " in plain and "run-1: provider_evidence_unavailable" in plain
    assert files(tmp_path) == before


@BOTH
@pytest.mark.parametrize("case", sorted(DEEPLY_NESTED))
def test_a_deeply_nested_store_is_refused_on_reopen_and_releases_its_lock(tmp_path, mode, case):
    setup, _ = suspended(tmp_path, mode=mode)
    good = setup.config.store_path("run-1")
    keep = good.read_bytes()
    DEEPLY_NESTED[case](setup)
    for _ in range(2):  # the second refusal has the same reason: no lock was left behind
        assert_refused_untouched(setup, "run store cannot be read: the run store failed verification")
    good.write_bytes(keep)
    with reopen(setup) as runtime:
        assert runtime.suspended is not None


@BOTH
@pytest.mark.parametrize("case", sorted(FL_DAMAGE))
def test_a_deeply_nested_fl_journal_is_a_typed_refusal_that_releases_it(tmp_path, mode, case):
    setup, _ = suspended(tmp_path, mode=mode)
    path = setup.config.fl_journal
    keep = path.read_bytes()
    FL_DAMAGE[case](path)
    for _ in range(2):  # the second refusal has the same reason: nothing was left held
        assert_refused_untouched(setup, "FL command journal of the recorded run is unusable")
    for database in (path, setup.config.store_path("run-1"), _runtime_directory(setup) / "decisions.sqlite"):
        assert_released(database)
    path.write_bytes(keep)
    with reopen(setup) as runtime:
        assert runtime.suspended is not None


@BOTH
def test_status_of_a_run_beside_a_deeply_nested_fl_journal(tmp_path, monkeypatch, capsys, mode):
    setup, _ = suspended(tmp_path, mode=mode)
    damage_ledger(setup.config.fl_journal)
    apply_guards(monkeypatch)
    assert status(setup, "--run-id", "run-1", "--json") == 4
    shown = json.loads(capsys.readouterr().out)
    assert shown["fl"]["available"] is False and shown["provider"]["diagnosis_mode"] == mode
    assert shown["recorded_state"]["classification"] != "suspended_resumable"


def settings_with(change):
    def altered(stored):
        value = json.loads(stored["f"]["runtime_settings"])
        change(value)
        return field("runtime_settings", json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False))(
            stored
        )

    return altered


UNUSABLE_SETTINGS = {
    "minimal": field("runtime_settings", '{"schema":1}'),
    "alignment shape": settings_with(lambda v: v.__setitem__("known_alignments", [["a", "b", "c"]])),
    "alignment null": settings_with(lambda v: v.__setitem__("known_alignments", None)),
    "limit text": settings_with(lambda v: v.__setitem__("max_evidence_bytes", "many")),
    "limit zero": settings_with(lambda v: v.__setitem__("max_audit_record_bytes", 0)),
}


@BOTH
@pytest.mark.parametrize("case", sorted(UNUSABLE_SETTINGS))
def test_unusable_recorded_settings_are_a_typed_refusal(tmp_path, mode, case):
    setup, _ = suspended(tmp_path, mode=mode)
    rewrite(setup, UNUSABLE_SETTINGS[case])
    assert_refused_untouched(setup, "recorded runtime settings are unusable")


def audit(setup):
    return _runtime_directory(setup) / "decisions.sqlite"


def fl(setup):
    return setup.config.fl_journal


def other_session(setup):
    """A well-formed FL journal that belongs to another configured session."""
    connection = sqlite3.connect(fl(setup))
    with connection:
        connection.execute("UPDATE metadata SET session_key = 'another-session'")
    connection.close()


UNUSABLE_DATABASES = {
    "audit missing": (lambda s: audit(s).unlink(), "decision audit"),
    "audit empty": (lambda s: audit(s).write_bytes(b""), "decision audit"),
    "audit garbage": (lambda s: audit(s).write_bytes(b"garbage" * 100), "decision audit"),
    "audit truncated": (lambda s: audit(s).write_bytes(audit(s).read_bytes()[:600]), "decision audit"),
    "fl missing": (lambda s: fl(s).unlink(), "FL command journal"),
    "fl empty": (lambda s: fl(s).write_bytes(b""), "FL command journal"),
    "fl garbage": (lambda s: fl(s).write_bytes(b"garbage" * 100), "FL command journal"),
    "fl of another session": (other_session, "FL command journal"),
    "run empty": (lambda s: s.config.store_path("run-1").write_bytes(b""), "run store"),
}


@BOTH
@pytest.mark.parametrize("case", sorted(UNUSABLE_DATABASES))
def test_an_unusable_local_database_is_a_typed_refusal_that_creates_and_changes_nothing(tmp_path, mode, case):
    damage, match = UNUSABLE_DATABASES[case]
    setup, _ = suspended(tmp_path, mode=mode)
    damage(setup)
    assert_refused_untouched(setup, match)


@BOTH
def test_unverifiable_evidence_is_refused_before_the_fl_journal_is_opened(tmp_path, mode, monkeypatch):
    setup, _ = suspended(tmp_path, mode=mode)
    remove_evidence(_runtime_directory(setup))

    def opened(*args, **kwargs):
        raise AssertionError("the FL journal was opened before the stored evidence was verified")

    monkeypatch.setattr(agent_runtime, "SqliteCommandJournal", opened)
    assert_refused_untouched(setup, "evidence cannot be verified")


@BOTH
def test_continue_names_the_reason_of_an_unusable_local_store(tmp_path, mode, monkeypatch, capsys):
    """Through the existing CLI refusal: a reason and exit 4, not only an exception type; nothing external is built."""
    setup, first = suspended(tmp_path, mode=mode)
    audit(setup).write_bytes(b"garbage")
    made = []
    for name in ("ClaudeMessagesTransport", "WinMMTransport"):
        monkeypatch.setattr(agent_runtime, name, lambda *a, **k: made.append("external"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unit-test-only")
    export_id = first.checkpoint_event.payload.awaiting.request.export_id
    code = main(["daw", "continue", "--config", str(setup.config.path), "--run-id", "run-1", "--export-id", export_id,
                 "--operator", "labelled", "--attestation", "labelled"])  # fmt: skip
    err = capsys.readouterr().err
    assert code == 4 and made == [] and "decision audit" in err and "no provider call or fader write" in err


# --- boundary: nothing in the operator surface selects the mode ------------------------------------------------------------


def test_no_run_file_or_cli_surface_selects_the_mode(tmp_path):
    from run_config_support import run_config_data, write_run_config

    from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config

    for command in ("start", "continue"):
        with pytest.raises(SystemExit):
            main(["daw", command, "--diagnosis-mode", MODE])
    setup = Setup(tmp_path)
    data = {**run_config_data(setup), "diagnosis_mode": MODE}
    with pytest.raises(ConfigError, match="diagnosis_mode"):
        load_run_config(write_run_config(setup, data), setup.config)
    data = {**run_config_data(setup), "schema": 3}
    with pytest.raises(ConfigError, match="schema"):
        load_run_config(write_run_config(setup, data), setup.config)
