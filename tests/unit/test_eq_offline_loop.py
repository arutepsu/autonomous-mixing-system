"""E2c: real WAV rendering, level analysis, integrity and coordinator on synthetic signals only."""

from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf
from masking_support import ALIGNMENT, Tokens
from test_coordinator import Clock, Decider, Diagnosis, Identities, no_change
from test_eq_execution import BOUNDS
from test_eq_loop import eq
from test_file_run_renderer import LIMITS, PROCESSING, RECIPE
from test_offline_gain_closed_loop import LIMIT, RATE, RENDER, SPAN, N, NumericalProject
from test_run_recording_contracts import T1, T2, _configuration, _run_request

from autonomous_mixing.adapters.dsp_analysis.file_analyzer import ANALYZER, SAMPLE_PEAK_DBFS, FileAudioAnalyzer
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.journal.run_memory import InMemoryRunJournal
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal
from autonomous_mixing.adapters.rendering.dsp import apply_absolute_gain, apply_bell_eq
from autonomous_mixing.adapters.rendering.run_renderer import FileRunRenderer
from autonomous_mixing.adapters.rendering.state_integrity import FileStateIntegrityInspector
from autonomous_mixing.core.loop.coordinator import run
from autonomous_mixing.core.records.acceptance import AcceptedReference
from autonomous_mixing.core.records.actions import ExecutionIssue, ExecutionStatus
from autonomous_mixing.core.records.admission import StemBinding
from autonomous_mixing.core.records.budgets import BudgetLimits
from autonomous_mixing.core.records.equalization import TrackEqPermission
from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId, VersionRef
from autonomous_mixing.core.records.mix import EqRule
from autonomous_mixing.core.records.observation import AnalysisScope, AnalysisSpec, MeasuredScalar
from autonomous_mixing.core.records.rendering import RenderFailure
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.verification import (
    AbsoluteGuard,
    ComparisonOperator,
    ExploratoryFeedbackCriteria,
    MetricSelector,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition, SourceRequirement


def execute(root, decisions, *, ceiling=-1.0, fail_second=False, durable=False):
    p = NumericalProject(root)
    scope = AnalysisScope((T1, T2), SPAN)
    spec = VersionRef("eq.engineering.levels", "1")
    selector = MetricSelector(SAMPLE_PEAK_DBFS, scope)
    criteria = ExploratoryFeedbackCriteria(
        CriteriaId("eq-technical"),
        "1",
        (),
        (),
        (AbsoluteGuard(ConditionId("peak"), selector, ComparisonOperator.LE, MeasuredScalar(ceiling, "dBFS")),),
    )
    source = SourceRequirement(p.mix.kind, p.mix.source_track_ids, p.mix.render_spec, RATE, 1, 0.0, N)
    definition = MeasurementDefinition(selector, "dBFS", spec, ANALYZER, ALIGNMENT.method, (source,))
    config = _configuration(
        scope=scope,
        render_spec=RENDER,
        criteria=criteria,
        analysis_spec=AnalysisSpec(spec, (SAMPLE_PEAK_DBFS,)),
        budget_limits=BudgetLimits(4, 3, 3, 3, 60.0),
    )
    r = _run_request(
        initial_state=p.state,
        configuration=config,
        processing_spec=replace(PROCESSING, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN),
        recipe=RECIPE,
        stem_bindings=(StemBinding(T1, p.s1.artifact_id), StemBinding(T2, p.s2.artifact_id)),
        mix_artifact_id=p.mix.artifact_id,
        measurements=(ConditionMeasurement(ConditionId("peak"), definition),),
        analysis_definitions=(definition,),
        alignment=ALIGNMENT.method,
        root_bindings=p.bindings(p.state),
        output_root_key="renders",
    )
    r = replace(
        r,
        policy=replace(r.policy, eq_permissions=(TrackEqPermission(T1, BOUNDS), TrackEqPermission(T2, BOUNDS))),
        renderer_capabilities=replace(r.renderer_capabilities, bell_eq=BOUNDS),
    )
    analyzer = FileAudioAnalyzer(
        p.roots, max_file_bytes=LIMIT, max_decoded_bytes=LIMIT, clock=Clock(), identities=Tokens("eq-levels")
    )
    native = FileRunRenderer(p.roots, limits=LIMITS)

    class Renderer:
        calls = 0

        def process(self, request):
            self.calls += 1
            if fail_second and self.calls == 2:
                return RenderFailure(
                    ExecutionStatus.FAILED, ExecutionIssue("scripted_failure", "synthetic second-render failure")
                )
            return native.process(request)

    decider = Decider(*decisions)
    hashes = p.source_hashes()
    journal = (
        SqliteRunJournal.create(root / "eq-run.sqlite", r.run_id, AcceptedReference(p.state, 0))
        if durable
        else InMemoryRunJournal(r.run_id, AcceptedReference(p.state, 0))
    )
    report = run(
        r,
        analyzer=analyzer,
        diagnosis_source=Diagnosis(),
        decision_maker=decider,
        renderer=Renderer(),
        integrity_inspector=FileStateIntegrityInspector(p.roots, max_file_bytes=LIMIT, max_decoded_bytes=LIMIT),
        journal=journal,
        clock=Clock(),
        identities=Identities(),
    )
    if durable:
        snapshot = journal.snapshot()
        journal.close()
        reopened = SqliteRunJournal.open(root / "eq-run.sqlite")
        try:
            assert reopened.snapshot() == snapshot
        finally:
            reopened.close()
    assert p.source_hashes() == hashes
    assert decode(loads(dumps(encode(report)))) == report
    return p, report, decider


@pytest.mark.parametrize("ending", ["replace", "gain", "clear"])
def test_real_audio_chain_remains_a_single_slot_after_feedback(tmp_path, ending):
    from test_exploratory_core import explore

    second = {"replace": eq(-2.0, 500.0, 2.0), "gain": explore(-1.0), "clear": eq(0.0)}[ending]
    p, report, decider = execute(tmp_path, (eq(3.0), second, no_change))
    assert report.authoritative.sequence == 2, report.final_run
    selected = report.authoritative.state
    stem = next(a for a in selected.audio.artifacts if a.source_track_ids == (T1,))
    actual, _ = sf.read(p.dirs["renders"] / stem.location, always_2d=True, dtype="float64")
    original, _ = sf.read(p.dirs["fixed"] / p.in_t1.location, always_2d=True, dtype="float64")
    slot = None if selected.equalization is None else selected.equalization.tracks[0].setting
    expected = (
        original
        if slot is None
        else apply_bell_eq(
            original, centre_frequency_hz=slot.centre_frequency_hz, gain_db=slot.gain_db, q=slot.q, sample_rate_hz=RATE
        )
    )
    gain = next(g.gain_db for g in selected.processing.track_gains if g.track_id == T1)
    np.testing.assert_array_equal(actual, apply_absolute_gain(expected, gain))
    assert decider.situations[1].observations != decider.situations[2].observations


@pytest.mark.parametrize("mode", ["guard", "render"])
def test_real_candidate_rejection_or_render_failure_retains_first_eq(tmp_path, mode):
    p, report, decider = execute(
        tmp_path, (eq(1.0), eq(6.0)), ceiling=-9.0 if mode == "guard" else -1.0, fail_second=mode == "render"
    )
    assert report.authoritative.sequence == 1, report.final_run
    assert report.authoritative.state.equalization.tracks[0].setting.gain_db == 1.0
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED


def test_eq_trace_survives_closing_and_reopening_the_real_store(tmp_path):
    p, report, decider = execute(tmp_path, (eq(3.0), eq(-2.0, 500.0, 2.0), no_change), durable=True)
    assert report.authoritative.sequence == 2
    assert report.authoritative.state.equalization.tracks[0].setting.gain_db == -2.0


def test_editing_another_track_preserves_first_tracks_eq_audio_and_state(tmp_path):
    # Both tracks explicitly permitted; the second render reuses the first track's already rendered stem.
    p, report, decider = execute(tmp_path, (eq(3.0), eq(-2.0, 500.0, 2.0, track=T2), no_change))
    assert report.authoritative.sequence == 2, report.final_run
    assert {t.track_id for t in report.authoritative.state.equalization.tracks} == {T1, T2}
    first = decider.situations[1].state
    before = next(a for a in first.audio.artifacts if a.source_track_ids == (T1,))
    final = next(a for a in report.authoritative.state.audio.artifacts if a.source_track_ids == (T1,))
    assert final == before
