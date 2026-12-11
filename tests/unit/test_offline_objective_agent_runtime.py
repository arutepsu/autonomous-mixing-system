"""C2a owned offline gain-objective runtime: real synthetic WAV/DSP/renderer/stores, scripted non-network transport.

Engineering evidence only: deterministic sines in temporary folders and scripted replies, never study audio, model
behaviour or musical evaluation. The objective calculator stays disabled; no calculation section is ever sent.
"""

import hashlib
import json
import socket
import sqlite3
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from offline_objective_support import (
    DECLARED,
    SECRET,
    TARGET_ID,
    ScriptedTransport,
    approval_of,
    create_kwargs,
    initial_rms_db,
    setup,
)
from test_file_audio_analyzer import ALIGNMENT, SPEC, T1, UTC, Clock, source_of
from test_file_audio_analyzer import job as level_job
from test_file_band_spectrum_analyzer import FULL

from autonomous_mixing.adapters.dsp_analysis.file_analyzer import (
    SAMPLE_PEAK_DBFS,
    SAMPLE_RMS_DBFS,
    band_spectrum_definitions,
)
from autonomous_mixing.adapters.journal.decision_exchange import DecisionExchangeStoreError
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.journal.sqlite_run import RunStoreError
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
from autonomous_mixing.core.records.decision_exchange import call_key_of, canonical_json
from autonomous_mixing.core.records.diagnosis import DiagnosisCoverageStatus, DiagnosisReport
from autonomous_mixing.core.records.identifiers import CriteriaId, VersionRef
from autonomous_mixing.core.records.mix import EqRule
from autonomous_mixing.core.records.objective_calculation import OBJECTIVE_GAIN_ALGORITHM
from autonomous_mixing.core.records.objectives import ObjectiveApprovalSet
from autonomous_mixing.core.records.observation import MeasuredScalar, TimeRange
from autonomous_mixing.core.records.provider_run import OfflineAgentBinding, OfflineObjectiveAgentBinding
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.run_trace import OperationKind, OperationObserved
from autonomous_mixing.core.records.termination import TerminationReason
from autonomous_mixing.core.records.verification import (
    AcceptanceCriteria,
    ComparisonOperator,
    ExploratoryFeedbackCriteria,
    TargetCondition,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement
from autonomous_mixing.drivers.offline_objective_runtime import OfflineObjectiveAgentRuntime

CALCULATOR_KEYS = ("objective_calculation", "objective_calculator", "offered_absolute_gain_db")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*a, **k):
        raise RuntimeError("network blocked in C2a tests")

    for name in ("create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, name, blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def create(tmp_path, request, files, transport, approvals, **overrides):
    return OfflineObjectiveAgentRuntime.create(
        **create_kwargs(tmp_path, request, files, transport, approvals, **overrides)
    )


def packets(transport):
    return [json.loads(json.loads(body)["messages"][0]["content"]) for body in transport.calls]


def file_hashes(directory):
    return {
        p.relative_to(directory).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


def originals_unchanged(before):
    """The synthetic input/mix files that existed before the run keep their bytes (outputs may add workspaces)."""
    return all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in before.items())


def assert_no_calculator_and_legacy_identity(transport):
    for body in transport.calls:
        document = json.loads(body)
        packet = json.loads(document["messages"][0]["content"])
        assert packet["schema"] == ["autonomous_mixing.decision_packet", "6"]
        assert not any(key in body.decode("utf-8") for key in CALCULATOR_KEYS)
        assert "set_track_bell_eq" not in json.dumps(packet["actions"])


def assert_audit_matches_sent(runtime, report, transport):
    assert runtime.evidence.verify_run(report.trace) is None
    proofs = [e.payload for e in report.trace.events if isinstance(e.payload, DecisionEvidenceVerified)]
    assert len(proofs) == len(transport.calls)
    for proof, sent in zip(proofs, transport.calls, strict=True):
        record = runtime.audit.read(call_key_of(proof.situation)).record
        assert record.request.request_text.encode("utf-8") == sent
        assert (record.request.prompt.version, record.request.response_schema.version) == ("7", "4")


# --- 3. single correction ------------------------------------------------------------------------------------------


def test_one_objective_correction_renders_measures_verifies_and_ends_at_the_met_target(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([-3.5])
    before = f.hashes()
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        assert type(runtime.request.provider_binding) is OfflineObjectiveAgentBinding
        assert runtime.request.provider_binding.objective_calculator is None
        assert runtime.objectives == (approval,)
        report = runtime.start()
        assert report.final_run.termination_reason is TerminationReason.CANDIDATE_CRITERIA_MET
        assert report.authoritative.sequence == 1 and report.final_run.usage.render_calls == 1
        gain = {g.track_id: g.gain_db for g in report.authoritative.state.processing.track_gains}
        assert gain[T1] == -3.5 and report.authoritative.state.equalization is None
        sets = [e.payload for e in report.trace.events if isinstance(e.payload, ObjectiveApprovalSet)]
        assert sets == [ObjectiveApprovalSet(r.run_id, (approval,))]
        diagnoses = [e.payload.outcome for e in report.trace.events
                     if isinstance(e.payload, OperationObserved) and isinstance(e.payload.outcome, DiagnosisReport)]  # fmt: skip
        assert diagnoses and all(not d.candidates for d in diagnoses)
        assert all(row.method is None and row.status is DiagnosisCoverageStatus.UNAVAILABLE
                   for d in diagnoses for row in d.coverage)  # fmt: skip
        assert_audit_matches_sent(runtime, report, t)
    assert len(t.calls) == 1 and t.closed == 1 and originals_unchanged(before)
    (packet,) = packets(t)
    assert_no_calculator_and_legacy_identity(t)
    (objective,) = packet["approved_objectives"]
    assert objective["status"] == "unmet" and packet["decision_options"]["propose_objective_action"]["available"]
    assert packet["diagnosis"]["problem_candidates"] == [] and packet["history"] == []


# --- 4. initially satisfied target ----------------------------------------------------------------------------------


def test_an_initially_met_target_ends_before_any_provider_send_or_render(tmp_path):
    f, r, approval = setup(tmp_path, target_offset=+1.0)
    t = ScriptedTransport([])
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is TerminationReason.INITIAL_CRITERIA_MET
    assert not t.calls and report.final_run.usage.render_calls == 0 and report.authoritative.sequence == 0


# --- 5. feedback: accepted partial improvement, then the target-reaching correction ---------------------------------


def test_partial_improvement_is_retained_and_fed_back_before_the_target_reaching_correction(tmp_path):
    f, r, approval = setup(tmp_path, target_offset=-3.0, minimum_delta=0.5)
    t = ScriptedTransport([-1.5, -3.5])
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
        assert_audit_matches_sent(runtime, report, t)
    assert report.final_run.termination_reason is TerminationReason.CANDIDATE_CRITERIA_MET
    assert report.authoritative.sequence == 2 and report.final_run.usage.render_calls == 2 and len(t.calls) == 2
    first, second = packets(t)
    assert_no_calculator_and_legacy_identity(t)
    track = first["approved_objectives"][0]["track"]
    gains = [{x["alias"]: x["current_application_gain_db"] for x in p["tracks"]}[track] for p in (first, second)]
    assert gains == [0.0, -1.5]
    assert first["history"] == [] and second["history"]
    assert second["approved_objectives"][0]["status"] == "unmet"
    assert {o["alias"] for o in first["observations"] if o["current"]} != {
        o["alias"] for o in second["observations"] if o["current"]
    }
    # The retained partial state is measured, not assumed: its RMS lies between the input and the target.
    initial = initial_rms_db(f)
    current = [o["result"]["value"] for o in second["observations"]
               if o["current"] and o["metric"][0] == SAMPLE_RMS_DBFS.name]  # fmt: skip
    assert len(current) == 1 and initial - 3.0 < current[0] < initial - 1.0


# --- 6. rejection and other existing outcomes -----------------------------------------------------------------------


def test_overshoot_guard_rejection_restores_the_last_accepted_state(tmp_path):
    f, r, approval = setup(tmp_path, target_offset=-3.0, floor_offset=-4.0)
    t = ScriptedTransport([-6.0, "no_change"])
    before = f.hashes()
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
    assert report.authoritative.sequence == 0
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED
    assert report.final_run.termination_reason is not TerminationReason.CANDIDATE_CRITERIA_MET
    assert originals_unchanged(before) and len(t.calls) <= 2


@pytest.mark.parametrize("choice", ["no_change", "abstain", "invalid", "wrong_track", 2.0])
def test_stops_invalid_replies_and_gate_refusals_never_render(tmp_path, choice):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([choice, "no_change", "no_change"])
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
    assert report.final_run.usage.render_calls == 0 and report.authoritative.sequence == 0
    assert report.final_run.termination_reason is not TerminationReason.CANDIDATE_CRITERIA_MET


def test_one_decision_budget_never_sends_twice(tmp_path):
    f, r, approval = setup(tmp_path)
    r = replace(r, configuration=replace(r.configuration, budget_limits=replace(
        r.configuration.budget_limits, max_decision_calls=1)))  # fmt: skip
    t = ScriptedTransport([-1.5, -3.5])
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
    assert len(t.calls) == 1 and report.authoritative.sequence == 1


def test_changed_source_audio_stops_before_any_provider_send(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([-3.5])
    with (f.dirs["inputs"] / "s1.wav").open("ab") as stream:
        stream.write(b"changed")
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
    assert not t.calls and report.final_run.usage.render_calls == 0


# --- 2. create validation before any effect -----------------------------------------------------------------------


def _assert_refused_without_effects(tmp_path, kwargs, match=None):
    factory_calls = []
    kwargs = dict(kwargs)
    inner = kwargs["provider_transport_factory"]
    kwargs["provider_transport_factory"] = lambda cfg, key: factory_calls.append(1) or inner(cfg, key)
    with pytest.raises(ValueError, match=match):
        OfflineObjectiveAgentRuntime.create(**kwargs)
    assert not (tmp_path / "run").exists() and not factory_calls


def _target_request(r, approval_scope=None, **target_changes):
    target = replace(r.configuration.criteria.targets[0], **target_changes)
    criteria = replace(r.configuration.criteria, targets=(target,))
    return replace(r, configuration=replace(r.configuration, criteria=criteria)), target


@pytest.mark.parametrize(
    "case",
    ["empty", "two", "list", "not_approval", "future", "changed_threshold", "other_condition", "selection_v1",
     "selection_unknown", "selection_text", "credential", "roots_missing_key", "roots_not_mapping", "limits",
     "audit_bytes", "bound_request", "naive_clock", "clock_missing", "identities_missing"],
)  # fmt: skip
def test_malformed_setup_refuses_before_directory_or_transport(tmp_path, case):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    k = create_kwargs(tmp_path, r, f, t, (approval,))
    if case == "empty":
        k["objective_approvals"] = ()
    elif case == "two":
        k["objective_approvals"] = (approval, replace(approval, statement="second"))
    elif case == "list":
        k["objective_approvals"] = [approval]
    elif case == "not_approval":
        k["objective_approvals"] = (object(),)
    elif case == "future":
        k["objective_approvals"] = (replace(approval, declared_by=replace(approval.declared_by,
                                                                      recorded_at=datetime(2026, 12, 31, tzinfo=timezone.utc))),)  # fmt: skip
    elif case == "changed_threshold":
        k["objective_approvals"] = (
            replace(approval, threshold=MeasuredScalar(approval.threshold.value - 0.1, "dBFS")),
        )
    elif case == "other_condition":
        from autonomous_mixing.core.records.identifiers import ConditionId

        k["objective_approvals"] = (replace(approval, condition_id=ConditionId("improve")),)
    elif case == "selection_v1":
        k["objective_calculator"] = OBJECTIVE_GAIN_ALGORITHM
    elif case == "selection_unknown":
        k["objective_calculator"] = VersionRef("objective.unknown", "1")
    elif case == "selection_text":
        k["objective_calculator"] = "objective.linear_rms_gain@1"
    elif case == "credential":
        k["api_key"] = "  "
    elif case == "roots_missing_key":
        k["roots"] = {"inputs": f.roots["inputs"]}
    elif case == "roots_not_mapping":
        k["roots"] = None
    elif case == "limits":
        k["limits"] = (1, 2)
    elif case == "audit_bytes":
        k["max_audit_record_bytes"] = 0
    elif case == "bound_request":
        k["request"] = replace(r, provider_binding=OfflineAgentBinding(
            *(getattr(_dummy_binding(), x) for x in ("provider", "prompt", "response_schema")), None,
            canonical_json({"schema": 1})))  # fmt: skip
    elif case == "naive_clock":
        k["clock"] = SimpleNamespace(read=lambda: SimpleNamespace(utc=datetime(2026, 11, 11, 9, 0)))  # not a reading
    elif case == "clock_missing":
        k["clock"] = object()
    elif case == "identities_missing":
        k["identities"] = None
    _assert_refused_without_effects(tmp_path, k)


def _dummy_binding():
    from test_claude_config import config

    from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, provider_identity
    from autonomous_mixing.adapters.decision_agent.response import RESPONSE_SCHEMA

    return SimpleNamespace(provider=provider_identity(config()), prompt=PROMPT, response_schema=RESPONSE_SCHEMA)


@pytest.mark.parametrize("case", ["peak_metric", "mix_source", "partial_window", "operator_lt", "unit",
                                  "two_targets", "eq_rule", "band_analyzer", "exploratory", "no_gain_permission"])  # fmt: skip
def test_unsupported_objective_or_processing_refuses_before_effects(tmp_path, case):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    target = r.configuration.criteria.targets[0]
    if case == "peak_metric":
        peak = level_job(SAMPLE_PEAK_DBFS, f.s1, FULL)
        r = _with_target(r, replace(target, selector=peak.selector), peak)
    elif case == "mix_source":
        mix = level_job(SAMPLE_RMS_DBFS, f.mix, FULL, tracks=(T1,))
        r = _with_target(r, replace(target, selector=mix.selector), mix)
    elif case == "partial_window":
        half = TimeRange(0.0, FULL.end_seconds / 2)
        part = level_job(SAMPLE_RMS_DBFS, f.s1, half)
        r = _with_target(r, replace(target, selector=part.selector), part)
    elif case == "operator_lt":
        r = _with_target(r, replace(target, operator=ComparisonOperator.LT))
    elif case == "unit":
        dB = replace(r.measurements[0].definition, unit="dB")
        r = _with_target(r, replace(target, threshold=MeasuredScalar(target.threshold.value, "dB")), dB)
    elif case == "two_targets":
        extra = TargetCondition(
            __import__("autonomous_mixing.core.records.identifiers", fromlist=["ConditionId"]).ConditionId("target-2"),
            target.selector, ComparisonOperator.LE, MeasuredScalar(0.0, "dBFS"))  # fmt: skip
        criteria = replace(r.configuration.criteria, targets=(target, extra))
        measurements = (*r.measurements, ConditionMeasurement(extra.condition_id, r.measurements[0].definition))
        r = replace(r, configuration=replace(r.configuration, criteria=criteria), measurements=measurements)
    elif case == "eq_rule":
        r = replace(
            r,
            processing_spec=replace(r.processing_spec, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN),
        )
    elif case == "band_analyzer":
        bands = band_spectrum_definitions(source_of(f.s1), time_range=FULL, analysis_spec=SPEC, alignment=ALIGNMENT)
        definitions = (*r.analysis_definitions, *bands)
        r = replace(r, analysis_definitions=definitions, configuration=replace(
            r.configuration, analysis_spec=replace(r.configuration.analysis_spec, metric_ids=tuple(
                dict.fromkeys(d.selector.metric for d in definitions)))))  # fmt: skip
    elif case == "exploratory":
        c = r.configuration.criteria
        r = replace(r, configuration=replace(r.configuration, criteria=ExploratoryFeedbackCriteria(
            CriteriaId("exploratory"), "1", (), (), c.guards)), measurements=tuple(
            m for m in r.measurements if m.condition_id.value == "peak"))  # fmt: skip
    elif case == "no_gain_permission":
        r = replace(r, policy=replace(r.policy, gain_permissions=()))
    criteria = r.configuration.criteria
    current = criteria.targets[0] if isinstance(criteria, AcceptanceCriteria) and criteria.targets else target
    k = create_kwargs(tmp_path, r, f, t, (approval_of(current),))
    _assert_refused_without_effects(tmp_path, k)


# Codex review 2026-12-11 (objective-runtime-c2a-codex-review-v001): promoted create-time regressions. Each must refuse
# for its own stated reason before any directory, store or transport exists.
REVIEW_REFUSALS = {
    "eq_capability_only": "EQ",
    "missing_target_gain": "current application gain",
    "extra_p1_metric": "supported level job",
    "extra_frequency_band_job": "supported level job",
    "oversized_target_frame_count": "duration",
    "band_limited_target": "supported level job|full band",
}


@pytest.mark.parametrize("case", list(REVIEW_REFUSALS))
def test_review_unsupported_configuration_refuses_before_effects(tmp_path, case):
    from test_eq_execution import BOUNDS

    from autonomous_mixing.core.records.observation import FrequencyRange

    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    target = r.configuration.criteria.targets[0]
    if case == "eq_capability_only":  # capability alone, with no EQ rule, permission or state
        r = replace(r, renderer_capabilities=replace(r.renderer_capabilities, bell_eq=BOUNDS))
    elif case == "missing_target_gain":
        state = r.initial_state
        gains = tuple(g for g in state.processing.track_gains if g.track_id != T1)
        r = replace(r, initial_state=replace(state, processing=replace(state.processing, track_gains=gains)))
    elif case in ("extra_p1_metric", "extra_frequency_band_job"):
        d = r.analysis_definitions[0]
        if case == "extra_p1_metric":
            extra = replace(
                d, selector=replace(d.selector, metric=VersionRef("p1.experimental.partial.valid_cells", "1"))
            )
        else:
            scope = replace(d.selector.scope, frequency_range=FrequencyRange(50.0, 100.0))
            extra = replace(d, selector=replace(d.selector, scope=scope))
        definitions = (*r.analysis_definitions, extra)
        r = replace(r, analysis_definitions=definitions, configuration=replace(r.configuration, analysis_spec=replace(
            r.configuration.analysis_spec, metric_ids=tuple(dict.fromkeys(d.selector.metric for d in definitions)))))  # fmt: skip
    elif case == "oversized_target_frame_count":  # finite declared metadata whose derived duration is unrepresentable
        old = next(m.definition for m in r.measurements if m.condition_id == TARGET_ID)
        bad = replace(old, sources=(replace(old.sources[0], frame_count=10**400),))
        r = replace(r, analysis_definitions=tuple(bad if d == old else d for d in r.analysis_definitions),
                    measurements=tuple(replace(m, definition=bad) if m.definition == old else m
                                       for m in r.measurements))  # fmt: skip
    elif case == "band_limited_target":
        band = level_job(SAMPLE_RMS_DBFS, f.s1, FULL, frequency_range=FrequencyRange(50.0, 100.0))
        r = _with_target(r, replace(target, selector=band.selector), band)
    current = r.configuration.criteria.targets[0]
    k = create_kwargs(tmp_path, r, f, t, (approval_of(current),))
    _assert_refused_without_effects(tmp_path, k, match=REVIEW_REFUSALS[case])


def test_review_nominal_control_still_creates(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    with create(tmp_path, r, f, t, (approval,)):
        pass
    assert (tmp_path / "run").exists() and not t.calls


def _with_target(r, target, definition=None):
    """Replace the target (and, if given, every use of its measurement definition) so the request stays valid."""
    criteria = replace(r.configuration.criteria, targets=(target,))
    if definition is None:
        return replace(r, configuration=replace(r.configuration, criteria=criteria))
    old = next(m.definition for m in r.measurements if m.condition_id == TARGET_ID)
    measurements = tuple(replace(m, definition=definition) if m.definition == old else m for m in r.measurements)
    definitions = tuple(dict.fromkeys(definition if d == old else d for d in r.analysis_definitions))
    improvements = tuple(replace(c, selector=definition.selector, minimum_delta=MeasuredScalar(
        c.minimum_delta.value, definition.unit)) if c.selector == old.selector else c
        for c in criteria.improvements)  # fmt: skip
    guards = tuple(replace(g, selector=definition.selector) if g.selector == old.selector else g
                   for g in criteria.guards)  # fmt: skip
    criteria = replace(criteria, improvements=improvements, guards=guards)
    return replace(r, configuration=replace(r.configuration, criteria=criteria, analysis_spec=replace(
        r.configuration.analysis_spec, metric_ids=tuple(dict.fromkeys(d.selector.metric for d in definitions)))),
        measurements=measurements, analysis_definitions=definitions)  # fmt: skip


def test_create_freezes_request_approvals_digest_and_creation_time_without_transport_or_events(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    factory = []
    with create(tmp_path, r, f, t, (approval,), provider_transport_factory=lambda c, k: factory.append(1) or t) as rt:
        assert rt.classification == "not_started" and not rt.snapshot.events
    run = tmp_path / "run"
    settings = json.loads(
        decode(loads((run / "request.json").read_text(encoding="utf-8"))).provider_binding.runtime_settings
    )
    assert set(settings) == {"schema", "roots", "max_file_bytes", "max_decoded_bytes", "max_audit_record_bytes",
                             "created_at_utc", "objective_approvals_sha256"}  # fmt: skip
    frozen = (run / "objectives" / f"{settings['objective_approvals_sha256']}.json").read_bytes()
    assert hashlib.sha256(frozen).hexdigest() == settings["objective_approvals_sha256"]
    assert frozen.decode("utf-8") == dumps(encode((approval,)))
    assert settings["created_at_utc"] == (UTC + timedelta(seconds=1)).isoformat()
    assert not factory and not t.calls
    assert all(SECRET not in p.read_bytes().decode("utf-8", "ignore") for p in run.rglob("*") if p.is_file())


def test_create_is_create_only_and_a_failed_create_is_not_retried_into_the_same_directory(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    with create(tmp_path, r, f, t, (approval,)):
        pass
    before = file_hashes(tmp_path / "run")
    with pytest.raises(FileExistsError):
        create(tmp_path, r, f, t, (approval,))
    assert file_hashes(tmp_path / "run") == before and t.closed == 0


# --- 7. reopen: inspection only -------------------------------------------------------------------------------------


def _finished(tmp_path, choices=(-3.5,)):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport(list(choices))
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
    return f, r, approval, t, report


def test_finished_run_reopens_for_inspection_without_provider_or_resend(tmp_path, monkeypatch):
    f, r, approval, t, report = _finished(tmp_path, (-1.5, -3.5))
    import autonomous_mixing.drivers.offline_objective_runtime as module

    def no_transport(*a, **k):
        raise AssertionError("reopen must never construct a provider transport")

    monkeypatch.setattr(module, "ClaudeMessagesTransport", no_transport)
    with OfflineObjectiveAgentRuntime.reopen(tmp_path / "run") as reopened:
        assert reopened.classification == "finished" and reopened.objectives == (approval,)
        assert reopened.snapshot.accepted == report.authoritative
        events = len(reopened.snapshot.events)
        with pytest.raises(ValueError, match="cannot be started again or resumed"):
            reopened.start()
        assert len(reopened.snapshot.events) == events
    assert len(t.calls) == 2


def test_a_prepared_run_refuses_a_modified_approval_file_by_its_digest(tmp_path):
    """Before any trace exists, only the creation digest protects the frozen approvals."""
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    with create(tmp_path, r, f, t, (approval,)):
        pass
    (frozen,) = list((tmp_path / "run" / "objectives").iterdir())
    frozen.write_bytes(frozen.read_bytes().replace(b"Synthetic", b"Changed"))
    with pytest.raises(ValueError, match="altered after run creation"):
        OfflineObjectiveAgentRuntime.reopen(tmp_path / "run")
    assert not t.calls


def test_reopen_signature_accepts_no_overrides(tmp_path):
    _finished(tmp_path)
    for extra in (dict(objective_calculator=None), dict(objective_approvals=()), dict(mode="objective")):
        with pytest.raises(TypeError):
            OfflineObjectiveAgentRuntime.reopen(tmp_path / "run", **extra)


def test_prepared_run_reopens_as_not_started_and_cannot_start(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    with create(tmp_path, r, f, t, (approval,)):
        pass
    with OfflineObjectiveAgentRuntime.reopen(tmp_path / "run") as reopened:
        assert reopened.classification == "not_started" and reopened.objectives == (approval,)
        with pytest.raises(ValueError, match="cannot be started again or resumed"):
            reopened.start()
    assert not t.calls and t.closed == 0


def test_prepared_run_reopen_uses_the_recorded_creation_time_not_a_new_clock(tmp_path, monkeypatch):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    with create(tmp_path, r, f, t, (approval,)):
        pass
    # An approval declared after creation would be refused at create; on reopen only the recorded time matters.
    run = tmp_path / "run"
    _rewrite_settings(run, created_at_utc=(DECLARED - timedelta(days=1)).isoformat())
    with pytest.raises(ValueError, match="declared after"):
        OfflineObjectiveAgentRuntime.reopen(run)


def test_interrupted_provider_call_is_refused_on_reopen_and_never_resent(tmp_path):
    class Interrupted(ScriptedTransport):
        def send(self, body, **kw):
            self.calls.append(body)
            raise RuntimeError("scripted interrupted send")

    f, r, approval = setup(tmp_path)
    t = Interrupted([])
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        with pytest.raises(RuntimeError, match="interrupted send"):
            runtime.start()
    assert len(t.calls) == 1
    with pytest.raises(ValueError, match="never resume or resend"):
        OfflineObjectiveAgentRuntime.reopen(tmp_path / "run")
    assert len(t.calls) == 1


class Abort(BaseException):
    """A process-level stop (like KeyboardInterrupt) that the coordinator does not convert into a terminal record."""


def test_run_interrupted_after_a_verified_decision_reopens_as_interrupted_and_cannot_resume(tmp_path):
    class InterruptingClock(Clock):
        runtime = None

        def read(self):
            if self.runtime is not None and any(
                isinstance(e.payload, OperationObserved) and e.payload.operation is OperationKind.DECIDE
                for e in self.runtime.journal.snapshot().value.events
            ):
                raise Abort("scripted interruption after the recorded decision")
            return super().read()

    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([-3.5, -3.5])
    clock = InterruptingClock()
    runtime = create(tmp_path, r, f, t, (approval,), clock=clock)
    clock.runtime = runtime
    with runtime, pytest.raises(Abort, match="scripted interruption"):
        runtime.start()
    assert len(t.calls) == 1
    with OfflineObjectiveAgentRuntime.reopen(tmp_path / "run") as reopened:
        assert reopened.classification == "interrupted_offline"
        with pytest.raises(ValueError, match="cannot be started again or resumed"):
            reopened.start()
    assert len(t.calls) == 1


def _rewrite_request(run, change):
    path = run / "request.json"
    request = decode(loads(path.read_text(encoding="utf-8")))
    path.write_text(dumps(encode(change(request))), encoding="utf-8")


def _rewrite_settings(run, **changes):
    def change(request):
        settings = json.loads(request.provider_binding.runtime_settings)
        settings.update(changes)
        return replace(request, provider_binding=replace(request.provider_binding,
                                                         runtime_settings=canonical_json(settings)))  # fmt: skip

    _rewrite_request(run, change)


@pytest.mark.parametrize(
    "case",
    ["missing_request", "approval_bytes", "approval_missing", "approval_extra", "digest", "created_at",
     "created_at_malformed", "settings_extra", "settings_schema", "owner", "selection", "context",
     "missing_audit", "changed_audit", "run_id"],
)  # fmt: skip
def test_reopen_refuses_changed_frozen_evidence_and_releases_stores(tmp_path, case):
    f, r, approval, t, _ = _finished(tmp_path)
    run = tmp_path / "run"
    (folder,) = [run / "objectives"]
    (frozen,) = list(folder.iterdir())
    if case == "missing_request":
        (run / "request.json").unlink()
    elif case == "approval_bytes":
        frozen.write_bytes(frozen.read_bytes().replace(b"Synthetic", b"Changed"))
    elif case == "approval_missing":
        frozen.unlink()
    elif case == "approval_extra":
        (folder / ("0" * 64 + ".json")).write_text("[]", encoding="utf-8")
    elif case == "digest":
        _rewrite_settings(run, objective_approvals_sha256="1" * 64)
    elif case == "created_at":
        _rewrite_settings(run, created_at_utc=(UTC + timedelta(seconds=7)).isoformat())
    elif case == "created_at_malformed":
        _rewrite_settings(run, created_at_utc="2026-11-11 09:00:01")
    elif case == "settings_extra":
        _rewrite_settings(run, objective_calculator=None)
    elif case == "settings_schema":
        _rewrite_settings(run, schema=2)
    elif case == "owner":
        _rewrite_request(run, lambda q: replace(q, provider_binding=OfflineAgentBinding(
            q.provider_binding.provider, q.provider_binding.prompt, q.provider_binding.response_schema, None,
            q.provider_binding.runtime_settings)))  # fmt: skip
    elif case == "selection":
        path = run / "request.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["f"]["provider_binding"]["f"]["objective_calculator"] = json.loads(
            dumps(encode(OBJECTIVE_GAIN_ALGORITHM))
        )
        path.write_text(json.dumps(document), encoding="utf-8")
    elif case == "context":
        _rewrite_request(run, lambda q: replace(q, configuration=replace(q.configuration, context=replace(
            q.configuration.context, version="changed"))))  # fmt: skip
    elif case == "missing_audit":
        (run / "decisions.sqlite").rename(run / "retained-audit.sqlite")
    elif case == "changed_audit":
        db = sqlite3.connect(run / "decisions.sqlite")
        with db:
            db.execute("UPDATE phases SET fingerprint=?", ("0" * 64,))
        db.close()  # the test's own handle; the rename below checks only the runtime's handles
    elif case == "run_id":
        from autonomous_mixing.core.records.identifiers import RunId

        _rewrite_request(run, lambda q: replace(q, run_id=RunId("other-run")))
    with pytest.raises((ValueError, FileNotFoundError, DecisionExchangeStoreError, RunStoreError)):
        OfflineObjectiveAgentRuntime.reopen(run)
    # Every acquired handle was released: the stores can be removed/renamed on Windows.
    for name in ("run.sqlite", "decisions.sqlite"):
        if (run / name).exists():
            (run / name).rename(run / f"{name}.released")
    assert len(t.calls) == 1


def test_reopen_refuses_an_unknown_current_gain_interface(tmp_path, monkeypatch):
    import autonomous_mixing.adapters.decision_agent.prompt as prompt_module

    _finished(tmp_path)
    monkeypatch.setattr(prompt_module, "PROMPT", VersionRef("autonomous_mixing.claude_prompt", "70"))
    with pytest.raises(ValueError):
        OfflineObjectiveAgentRuntime.reopen(tmp_path / "run")


def test_reopen_keeps_logical_stores_and_frozen_files_unchanged(tmp_path):
    _, _, _, t, report = _finished(tmp_path)
    run = tmp_path / "run"
    frozen = {k: v for k, v in file_hashes(run).items() if not k.endswith(".sqlite")}
    with OfflineObjectiveAgentRuntime.reopen(run) as reopened:
        events = reopened.snapshot.events
        assert reopened.audit.read(
            call_key_of(next(e.payload.situation for e in events if isinstance(e.payload, DecisionEvidenceVerified)))
        ).record
    with OfflineObjectiveAgentRuntime.reopen(run) as again:
        assert again.snapshot.events == events and again.snapshot.accepted == report.authoritative
    assert {k: v for k, v in file_hashes(run).items() if not k.endswith(".sqlite")} == frozen
    assert len(t.calls) == 1


# Trace approval comparison is exercised on the owner's frozen-approval check with fabricated trace prefixes, since a
# started trace cannot be edited through any public store interface.
@pytest.mark.parametrize("events", ["none_started", "two", "different"])
def test_trace_approval_set_must_be_exactly_one_equal_set(tmp_path, events):
    from autonomous_mixing.drivers import offline_objective_runtime as module

    _, r, approval, _, report = _finished(tmp_path)
    kept = [e for e in report.trace.events if not isinstance(e.payload, ObjectiveApprovalSet)]
    other = ObjectiveApprovalSet(r.run_id, (replace(approval, statement="other"),))
    payloads = {
        "none_started": kept,
        "two": [*report.trace.events, SimpleNamespace(payload=ObjectiveApprovalSet(r.run_id, (approval,)))],
        "different": [*kept, SimpleNamespace(payload=other)],
    }[events]
    with pytest.raises(ValueError, match="approval"):
        module.check_recorded_approvals(SimpleNamespace(events=payloads), r.run_id, (approval,))
    module.check_recorded_approvals(report.trace, r.run_id, (approval,))
    module.check_recorded_approvals(SimpleNamespace(events=[]), r.run_id, (approval,))


# --- 8. lifecycle -----------------------------------------------------------------------------------------------


def test_start_is_one_shot_and_close_is_idempotent(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([-3.5])
    runtime = create(tmp_path, r, f, t, (approval,))
    runtime.start()
    with pytest.raises(ValueError, match="cannot be started again or resumed"):
        runtime.start()
    runtime.close()
    runtime.close()
    assert t.closed == 1 and len(t.calls) == 1
    with pytest.raises(ValueError, match="cannot be started again or resumed"):
        runtime.start()
    with pytest.raises(ValueError):
        runtime.__enter__()


def test_start_after_close_refuses_without_transport(tmp_path):
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([])
    factory = []
    runtime = create(tmp_path, r, f, t, (approval,), provider_transport_factory=lambda c, k: factory.append(1) or t)
    runtime.close()
    with pytest.raises(ValueError, match="cannot be started again or resumed"):
        runtime.start()
    assert not factory


def test_credential_is_never_persisted(tmp_path):
    _finished(tmp_path, (-1.5, -3.5))
    for p in (tmp_path / "run").rglob("*"):
        if p.is_file():
            assert SECRET.encode() not in p.read_bytes()


# --- 9. existing owners and C1 are untouched ----------------------------------------------------------------------


def test_c1_is_never_reached_and_no_calculation_information_is_sent(tmp_path, monkeypatch):
    import autonomous_mixing.core.loop.objective_calculation as c1

    def forbidden(*a, **k):
        raise AssertionError("C2a must not call the C1 calculator")

    monkeypatch.setattr(c1, "calculate_objective_gain", forbidden)
    f, r, approval = setup(tmp_path)
    t = ScriptedTransport([-1.5, -3.5])
    with create(tmp_path, r, f, t, (approval,)) as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is TerminationReason.CANDIDATE_CRITERIA_MET
    assert_no_calculator_and_legacy_identity(t)


def test_offline_eq_owner_still_requires_its_eq_rule_and_refuses_the_objective_owner_record(tmp_path):
    from test_offline_agent_runtime import Transport
    from test_offline_agent_runtime import create as eq_create
    from test_offline_agent_runtime import setup as eq_setup

    from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime

    (tmp_path / "eq").mkdir()
    f, r = eq_setup(tmp_path / "eq")
    eq = Transport(["no_change"])
    with pytest.raises(ValueError, match="EQ"):
        eq_create(tmp_path / "eq", replace(r, processing_spec=replace(r.processing_spec, eq_rule=None)), f, eq)
    _finished(tmp_path)
    with pytest.raises(ValueError, match="not an owned offline run"):
        OfflineAgentRuntime.reopen(tmp_path / "run")
