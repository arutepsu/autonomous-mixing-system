"""E2f owned offline loop with real WAV/DSP/stores and scripted non-network provider responses."""

import json
from dataclasses import replace

import pytest
from test_claude_config import config
from test_claude_decision_maker import received
from test_eq_execution import BOUNDS
from test_file_audio_analyzer import ALIGNMENT, SPEC, T1, T2, Clock, Tokens, source_of
from test_file_audio_analyzer import job as level_job
from test_file_band_spectrum_analyzer import FULL, LIMIT, RATE, Files
from test_file_run_renderer import PROCESSING, RECIPE
from test_run_recording_contracts import _configuration, _run_request

from autonomous_mixing.adapters.dsp_analysis.file_analyzer import SAMPLE_PEAK_DBFS, band_spectrum_definitions
from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.core.records.admission import StemBinding
from autonomous_mixing.core.records.budgets import BudgetLimits
from autonomous_mixing.core.records.equalization import TrackEqPermission
from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId
from autonomous_mixing.core.records.integrity import ArtifactRootBinding
from autonomous_mixing.core.records.mix import EqRule
from autonomous_mixing.core.records.observation import AnalysisScope, AnalysisSpec, MeasuredScalar, RenderSpec
from autonomous_mixing.core.records.provider_run import OfflineAgentBinding
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.verification import AbsoluteGuard, ComparisonOperator, ExploratoryFeedbackCriteria
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime


class Transport:
    def __init__(self, choices):
        self.config = config()
        self.choices = list(choices)
        self.calls = []
        self.closed = 0

    def send(self, body, **kw):
        self.calls.append(body)
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        choice = self.choices.pop(0)
        refs = [next(o["alias"] for o in packet["observations"] if o["current"] and "value" in o["result"])]
        if choice == "invalid":
            return received("invalid-json")
        if choice == "no_change":
            answer = dict(type="no_change", rationale="scripted", evidence_refs=refs, explanation="keep")
        elif choice == "abstain":
            answer = dict(
                type="abstain",
                rationale="scripted",
                evidence_refs=refs,
                reason="insufficient_evidence",
                requested_context=[],
            )
        else:
            op, amount = choice
            action = dict(operation=op, track=packet["actions"][op][0]["track"], gain_db=amount)
            if op == "set_track_bell_eq":
                action.update(centre_frequency_hz=1000.0, q=1.0)
            answer = dict(
                type="propose_exploratory_action",
                action=action,
                evidence_refs=refs,
                expected_effect="scripted",
                rationale="scripted",
                justification=dict(reasoning="scripted", uncertainty="scripted", assumptions=[], limitations=[]),
            )
        return received(json.dumps(answer))

    def close(self):
        self.closed += 1


def setup(tmp_path, *, ceiling=-1.0):
    f = Files(tmp_path)
    level = level_job(SAMPLE_PEAK_DBFS, f.mix, FULL)
    definitions = (
        level,
        *band_spectrum_definitions(source_of(f.s1), time_range=FULL, analysis_spec=SPEC, alignment=ALIGNMENT),
        *band_spectrum_definitions(source_of(f.mix), time_range=FULL, analysis_spec=SPEC, alignment=ALIGNMENT),
    )
    criteria = ExploratoryFeedbackCriteria(
        CriteriaId("technical"),
        "1",
        (),
        (),
        (AbsoluteGuard(ConditionId("peak"), level.selector, ComparisonOperator.LE, MeasuredScalar(ceiling, "dBFS")),),
    )
    configuration = _configuration(
        scope=AnalysisScope((T1, T2), FULL),
        analysis_spec=AnalysisSpec(SPEC, tuple(dict.fromkeys(d.selector.metric for d in definitions))),
        render_spec=RenderSpec(f.s1.render_spec, RATE, 2),
        criteria=criteria,
        budget_limits=BudgetLimits(4, 3, 3, 3, 600.0),
    )
    request = _run_request(
        initial_state=f.state,
        configuration=configuration,
        processing_spec=replace(PROCESSING, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN),
        recipe=RECIPE,
        stem_bindings=(StemBinding(T1, f.s1.artifact_id), StemBinding(T2, f.s2.artifact_id)),
        mix_artifact_id=f.mix.artifact_id,
        measurements=(ConditionMeasurement(ConditionId("peak"), level),),
        analysis_definitions=definitions,
        alignment=ALIGNMENT,
        root_bindings=tuple(
            ArtifactRootBinding(a.artifact_id, f.keys[a.artifact_id.value]) for a in f.state.audio.artifacts
        ),
        output_root_key="outputs",
    )
    request = replace(
        request,
        policy=replace(request.policy, eq_permissions=(TrackEqPermission(T1, BOUNDS),)),
        renderer_capabilities=replace(request.renderer_capabilities, bell_eq=BOUNDS),
    )
    return f, request


def create(tmp, request, files, t):
    return OfflineAgentRuntime.create(
        request=request,
        roots=files.roots,
        directory=tmp / "run",
        provider_config=t.config,
        api_key="unit-secret-only",
        limits=ProcessingLimits(LIMIT, LIMIT),
        max_audit_record_bytes=2 << 20,
        clock=Clock(),
        identities=Tokens(prefix="offline"),
        provider_transport_factory=lambda cfg, key: t,
    )


@pytest.mark.parametrize("second", [("set_track_bell_eq", -2.0), ("set_track_gain", -1.0), ("set_track_bell_eq", 0.0)])
def test_audited_eq_loop_measures_renders_and_retains_then_reopens(tmp_path, second):
    f, r = setup(tmp_path)
    t = Transport([("set_track_bell_eq", 3.0), second, "no_change"])
    before = f.hashes()
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 2, report.final_run
        assert runtime.evidence.verify_run(report.trace) is None
        assert type(runtime.request.provider_binding) is OfflineAgentBinding
        assert decode(encode(runtime.request)) == runtime.request
        with pytest.raises(ValueError):
            runtime.start()
    assert len(t.calls) == 3 and t.closed == 1
    assert all(
        "unit-secret-only" not in p.read_text(encoding="utf-8", errors="ignore") for p in (tmp_path / "run").iterdir()
    )
    first = json.loads(json.loads(t.calls[0])["messages"][0]["content"])
    later = json.loads(json.loads(t.calls[1])["messages"][0]["content"])
    assert first["schema"][1] == "9" and len(first["observations"]) == 55
    assert later["history"] and first["observations"] != later["observations"]
    with OfflineAgentRuntime.reopen(tmp_path / "run") as reopened:
        assert reopened.classification == "finished"
        assert reopened.snapshot.accepted == report.authoritative
        with pytest.raises(ValueError):
            reopened.start()
    assert len(t.calls) == 3
    assert all(
        __import__("hashlib").sha256(__import__("pathlib").Path(p).read_bytes()).hexdigest() == h
        for p, h in before.items()
    )


@pytest.mark.parametrize("choice", ["no_change", "abstain", "invalid"])
def test_normal_stops_and_invalid_reply_do_not_render(tmp_path, choice):
    f, r = setup(tmp_path)
    t = Transport([choice])
    before = f.hashes()
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 0
    assert len(t.calls) == 1 and f.hashes() == before


def test_guard_rejection_restores_the_original_reference(tmp_path):
    f, r = setup(tmp_path, ceiling=-8.0)
    t = Transport([("set_track_bell_eq", 6.0)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    assert report.authoritative.sequence == 0
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED


def test_same_eq_proposal_ends_without_an_extra_render(tmp_path):
    f, r = setup(tmp_path)
    t = Transport([("set_track_bell_eq", 3.0), ("set_track_bell_eq", 3.0)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    assert report.final_run.usage.render_calls == 1 and len(t.calls) == 2


def test_create_only_and_missing_processing_rule_refuse_before_transport(tmp_path):
    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    with pytest.raises(ValueError):
        create(tmp_path, replace(r, processing_spec=replace(r.processing_spec, eq_rule=None)), f, t)
    assert not (tmp_path / "run").exists() and not t.calls
    with create(tmp_path, r, f, t):
        pass
    with pytest.raises((ValueError, FileExistsError)):
        create(tmp_path, r, f, t)
    assert t.closed == 0


def test_prepared_run_reopens_for_inspection_without_starting(tmp_path):
    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    with create(tmp_path, r, f, t):
        pass
    with OfflineAgentRuntime.reopen(tmp_path / "run") as reopened:
        assert reopened.classification == "not_started"
        with pytest.raises(ValueError):
            reopened.start()
    assert not t.calls and t.closed == 0


def test_prompt8_bound_run_is_refused_on_reopen_and_its_files_stay_unchanged(tmp_path, monkeypatch):
    """Compatibility (2026-12-08): a run frozen with the historical EQ prompt 8 (as in HT04) cannot be reopened through
    the prompt-9 builder; reopen refuses before any provider transport exists and alters no stored byte."""
    import hashlib

    import autonomous_mixing.adapters.decision_agent.prompt as prompt_module
    from autonomous_mixing.core.records.identifiers import VersionRef

    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    with monkeypatch.context() as patch:
        patch.setattr(prompt_module, "EQ_PROMPT", VersionRef("autonomous_mixing.claude_prompt", "8"))
        with create(tmp_path, r, f, t) as runtime:
            runtime.start()
            assert runtime.request.provider_binding.prompt.version == "8"
    run = tmp_path / "run"
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in run.iterdir() if p.is_file()}
    with pytest.raises(ValueError, match="differs from frozen run binding"):
        OfflineAgentRuntime.reopen(run)
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in run.iterdir() if p.is_file()} == before
    assert len(t.calls) == 1


def test_gain_only_comparison_keeps_same_interface(tmp_path):
    f, r = setup(tmp_path)
    r = replace(
        r,
        policy=replace(r.policy, eq_permissions=()),
        renderer_capabilities=replace(r.renderer_capabilities, bell_eq=None),
    )
    t = Transport([("set_track_gain", -1.0), "no_change"])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    assert report.authoritative.sequence == 1 and report.authoritative.state.equalization is None
    packet = json.loads(json.loads(t.calls[0])["messages"][0]["content"])
    assert packet["schema"][1] == "9" and packet["actions"]["set_track_bell_eq"] == []


def test_out_of_bounds_eq_is_not_rendered(tmp_path):
    f, r = setup(tmp_path)
    t = Transport([("set_track_bell_eq", 7.0), "no_change"])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    assert report.final_run.usage.render_calls == 0 and report.authoritative.sequence == 0
    assert len(t.calls) == 2


def test_one_decision_budget_never_calls_provider_twice(tmp_path):
    f, r = setup(tmp_path)
    r = replace(
        r,
        configuration=replace(
            r.configuration, budget_limits=replace(r.configuration.budget_limits, max_decision_calls=1)
        ),
    )
    t = Transport([("set_track_bell_eq", 3.0)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    assert report.authoritative.sequence == 1 and len(t.calls) == 1


def test_bad_audio_is_stopped_before_any_provider_send(tmp_path):
    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    with (f.dirs["inputs"] / "s1.wav").open("ab") as stream:
        stream.write(b"changed")
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    assert not t.calls and report.final_run.usage.render_calls == 0


@pytest.mark.parametrize("request_value", [None, object()])
def test_wrong_request_type_is_a_clear_configuration_error(tmp_path, request_value):
    f, _ = setup(tmp_path)
    t = Transport(["no_change"])
    with pytest.raises(ValueError):
        create(tmp_path, request_value, f, t)
    assert not (tmp_path / "run").exists()


def test_wrong_roots_type_is_a_clear_configuration_error(tmp_path):
    f, r = setup(tmp_path)
    f.roots = None
    t = Transport(["no_change"])
    with pytest.raises(ValueError):
        create(tmp_path, r, f, t)
    assert not (tmp_path / "run").exists()


@pytest.mark.parametrize("case", ["manifest", "missing_audit", "corrupt_audit"])
def test_reopen_refuses_changed_evidence_and_releases_run_store(tmp_path, case):
    import sqlite3

    from autonomous_mixing.adapters.journal.record_codec import dumps, loads
    from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal

    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    with create(tmp_path, r, f, t) as runtime:
        runtime.start()
    directory = tmp_path / "run"
    if case == "manifest":
        path = directory / "request.json"
        request = decode(loads(path.read_text(encoding="utf-8")))
        request = replace(
            request,
            configuration=replace(
                request.configuration, context=replace(request.configuration.context, version="changed")
            ),
        )
        path.write_text(dumps(encode(request)), encoding="utf-8")
    elif case == "missing_audit":
        (directory / "decisions.sqlite").rename(directory / "retained-audit.sqlite")
    else:
        with sqlite3.connect(directory / "decisions.sqlite") as db:
            db.execute("UPDATE phases SET fingerprint=?", ("0" * 64,))
    from autonomous_mixing.adapters.journal.decision_exchange import DecisionExchangeStoreError
    from autonomous_mixing.adapters.journal.sqlite_run import RunStoreError

    with pytest.raises((ValueError, DecisionExchangeStoreError, RunStoreError)):
        OfflineAgentRuntime.reopen(directory)
    journal = SqliteRunJournal.open(directory / "run.sqlite", run_id=r.run_id)
    try:
        assert journal.snapshot().value.run_id == r.run_id
    finally:
        journal.close()


def test_interrupted_provider_call_is_preserved_and_never_resent(tmp_path):
    class Interrupted(Transport):
        def send(self, body, **kw):
            self.calls.append(body)
            raise RuntimeError("scripted interrupted send")

    f, r = setup(tmp_path)
    t = Interrupted([])
    with create(tmp_path, r, f, t) as runtime:
        with pytest.raises(RuntimeError, match="interrupted send"):
            runtime.start()
    assert len(t.calls) == 1
    with pytest.raises(ValueError, match="evidence"):
        OfflineAgentRuntime.reopen(tmp_path / "run")
    assert len(t.calls) == 1


def test_reopen_changes_no_frozen_files(tmp_path):
    import hashlib

    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    with create(tmp_path, r, f, t) as runtime:
        runtime.start()
    directory = tmp_path / "run"

    def hashes():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()}

    before = hashes()
    with OfflineAgentRuntime.reopen(directory) as reopened:
        assert reopened.classification == "finished"
    assert hashes() == before


def test_binding_cannot_store_credentials_or_assert_a_diagnosis(tmp_path):
    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    with create(tmp_path, r, f, t) as runtime:
        binding = runtime.request.provider_binding
    with pytest.raises(ValueError, match="credentials"):
        replace(binding, runtime_settings='{"api_key":"wrong"}')
    with pytest.raises(ValueError, match="diagnosis"):
        replace(binding, diagnosis_policy=object())
