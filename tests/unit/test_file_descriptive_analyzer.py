"""File/port/runtime integration of MB1-A, temporary numerical WAVs only."""

import socket
from dataclasses import replace

import numpy as np
import pytest
from test_file_audio_analyzer import ALIGNMENT, SPEC, Clock, Tokens, source_of
from test_file_band_spectrum_analyzer import FULL, LIMIT, Files

from autonomous_mixing.adapters.dsp_analysis.file_descriptive import (
    ANALYZER,
    FileDescriptiveAnalyzer,
    descriptive_definitions,
    metric,
)
from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.core.records.observation import AnalysisSpec, MeasuredScalar
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, Success


def analyzer(f):
    return FileDescriptiveAnalyzer(
        f.roots, max_file_bytes=LIMIT, max_decoded_bytes=LIMIT, clock=Clock(), identities=Tokens(prefix="mb1")
    )


def definitions(f, temporal=False):
    return descriptive_definitions(
        source_of(f.s1), time_range=FULL, analysis_spec=SPEC, alignment=ALIGNMENT, temporal=temporal
    )


def test_verified_file_observations_roundtrip_and_are_fresh(tmp_path):
    f = Files(tmp_path)
    a = analyzer(f)
    ds = definitions(f)
    result = a.analyze(f.request(ds))
    assert isinstance(result, Success), result
    assert decode(encode(result.value)) == result.value
    assert all(o.analyzer == ANALYZER and o.artifact_ids == (f.s1.artifact_id,) for o in result.value.observations)
    again = a.analyze(f.request(ds))
    assert [o.result for o in again.value.observations] == [o.result for o in result.value.observations]
    assert {o.observation_id for o in again.value.observations}.isdisjoint(
        o.observation_id for o in result.value.observations
    )


def test_temporal_definitions_emit_tail_counts_and_summary_quantiles(tmp_path):
    f = Files(tmp_path)
    ds = definitions(f, True)
    selected = tuple(
        d
        for d in ds
        if d.selector.metric
        in (
            metric("short.rms_dbfs.q50"),
            metric("short.window_count"),
            metric("short.tail_frames"),
            metric("periodogram.contrast_db"),
            metric("rms_dbfs"),
        )
    )
    result = analyzer(f).analyze(f.request(selected))
    assert isinstance(result, Success), result
    vals = {o.metric: o.result for o in result.value.observations if o.scope.time_range == FULL}
    assert vals[metric("short.window_count")].value == 125
    assert vals[metric("short.tail_frames")].value == 0
    assert isinstance(vals[metric("short.rms_dbfs.q50")], MeasuredScalar)
    assert any(o.metric == metric("periodogram.contrast_db") for o in result.value.observations)


def test_wrong_unit_and_modified_file_fail_closed(tmp_path):
    f = Files(tmp_path)
    d = replace(definitions(f)[0], unit="wrong")
    a = analyzer(f)
    result = a.analyze(f.request((d,)))
    assert isinstance(result, PortFailure) and result.code == PortFailureCode.UNSUPPORTED
    assert a._clock.reads == 0
    path = f.dirs["inputs"] / "s1.wav"
    data = path.read_bytes()
    path.write_bytes(data + b"corrupted")
    result = a.analyze(f.request(definitions(f)))
    assert isinstance(result, PortFailure)


@pytest.mark.parametrize("operation", [("set_track_gain", -1.0), ("set_track_bell_eq", -2.0)])
def test_real_gain_eq_loop_measures_new_observations_and_reopens(tmp_path, monkeypatch, operation):
    from test_offline_agent_runtime import Transport, create, setup

    from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime

    def blocked(*a, **k):
        raise AssertionError("no network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    f, r = setup(tmp_path)
    extra = tuple(
        d
        for d in definitions(f)
        if d.selector.metric
        in (metric("crest_db"), metric("lr_correlation"), metric("mono_power_ratio"), metric("welch.mono_band_ratio"))
    )
    ds = (*r.analysis_definitions, *extra)
    r = replace(
        r,
        analysis_definitions=ds,
        configuration=replace(
            r.configuration, analysis_spec=AnalysisSpec(SPEC, tuple(dict.fromkeys(d.selector.metric for d in ds)))
        ),
    )
    t = Transport([operation, "no_change"])
    before = f.hashes()
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 1
        assert runtime.evidence.verify_run(report.trace) is None
    assert len(t.calls) == 2
    import json

    packets = [json.loads(json.loads(body)["messages"][0]["content"]) for body in t.calls]
    for packet in packets:
        assert any(o["metric"][0] == "mb1.crest_db" and o["current"] for o in packet["observations"])
    import hashlib
    from pathlib import Path

    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest for path, digest in before.items())
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.classification == "finished"


def test_one_verified_read_and_one_kernel_per_exact_scope(tmp_path, monkeypatch):
    from test_file_audio_analyzer import Spy

    import autonomous_mixing.adapters.dsp_analysis.file_analyzer as reader
    import autonomous_mixing.adapters.dsp_analysis.file_descriptive as new

    f = Files(tmp_path)
    rd = Spy(reader.check_resolved_wav_integrity)
    kernel = Spy(new.time_values)
    monkeypatch.setattr(reader, "check_resolved_wav_integrity", rd)
    monkeypatch.setattr(new, "time_values", kernel)
    ds = tuple(
        d for d in definitions(f) if d.selector.metric in (metric("rms_dbfs"), metric("crest_db"), metric("silent"))
    )
    result = analyzer(f).analyze(f.request(ds))
    assert isinstance(result, Success)
    assert len(rd.calls) == 1 and len(kernel.calls) == 1


def test_subsample_empty_selection_and_short_source_report_no_fabricated_values(tmp_path):
    from autonomous_mixing.core.records.observation import TimeRange, Unavailable

    f = Files(tmp_path)
    ds = descriptive_definitions(
        source_of(f.s1),
        time_range=TimeRange(0.000001, 0.000002),
        analysis_spec=SPEC,
        alignment=ALIGNMENT,
        temporal=True,
    )
    selected = tuple(
        d
        for d in ds
        if d.selector.metric
        in (metric("rms_dbfs"), metric("short.window_count"), metric("short.tail_frames"), metric("short.rms_dbfs.q50"))
    )
    result = analyzer(f).analyze(f.request(selected))
    assert isinstance(result, Success)
    for o in result.value.observations:
        if o.metric in (metric("short.window_count"), metric("short.tail_frames")):
            assert o.result.value == 0
        else:
            assert isinstance(o.result, Unavailable)


def test_temporal_source_offset_and_frame_tail_are_not_rounded_away(tmp_path):
    from autonomous_mixing.core.records.observation import TimeRange

    f = Files(tmp_path, samples=np.ones((32769, 2)) * 0.1)
    span = TimeRange(0.0, 32769 / 44100)
    ds = descriptive_definitions(
        source_of(f.s1), time_range=span, analysis_spec=SPEC, alignment=ALIGNMENT, temporal=True
    )
    selected = tuple(d for d in ds if d.selector.metric in (metric("long.window_count"), metric("long.tail_frames")))
    result = analyzer(f).analyze(f.request(selected))
    assert isinstance(result, Success)
    assert {o.metric.name: o.result.value for o in result.value.observations} == {
        "mb1.long.window_count": 1.0,
        "mb1.long.tail_frames": 1.0,
    }


@pytest.mark.parametrize(
    "bad",
    [
        {"unit": "wrong"},
        {
            "analyzer": __import__("autonomous_mixing.core.records.identifiers", fromlist=["VersionRef"]).VersionRef(
                "unknown", "1"
            )
        },
    ],
)
def test_bad_definition_is_refused_before_any_file_read(tmp_path, monkeypatch, bad):
    import autonomous_mixing.adapters.dsp_analysis.file_analyzer as reader

    f = Files(tmp_path)

    def blocked(*args, **kwargs):
        raise AssertionError("no file read on bad definition")

    monkeypatch.setattr(reader, "resolve_artifact_location", blocked)
    a = analyzer(f)
    result = a.analyze(f.request((replace(definitions(f)[0], **bad),)))
    assert isinstance(result, PortFailure) and result.code == PortFailureCode.UNSUPPORTED
    assert a._clock.reads == 0


def test_builder_rejects_unrepresentable_frame_geometry_and_nonboolean_mode():
    import tempfile
    from pathlib import Path

    from test_file_audio_analyzer import Files as SmallFiles

    from autonomous_mixing.core.records.observation import TimeRange

    with tempfile.TemporaryDirectory() as folder:
        f = SmallFiles(Path(folder))
        with pytest.raises(ValueError):
            descriptive_definitions(
                source_of(f.s1), time_range=TimeRange(0.0, 1.0), analysis_spec=SPEC, alignment=ALIGNMENT, temporal=1
            )


def test_builder_has_explicit_job_budget_before_allocating_temporal_outputs(tmp_path):
    f = Files(tmp_path)
    with pytest.raises(ValueError, match="job budget"):
        descriptive_definitions(
            source_of(f.s1), time_range=FULL, analysis_spec=SPEC, alignment=ALIGNMENT, temporal=True, max_jobs=10
        )


def test_nonzero_timeline_start_keeps_exact_selected_frame_geometry(tmp_path):
    from autonomous_mixing.adapters.dsp_analysis.file_analyzer import frame_bounds
    from autonomous_mixing.core.records.observation import TimeRange

    f = Files(tmp_path)
    source = replace(source_of(f.s1), timeline_start_seconds=2.0)
    span = TimeRange(2.0 + 101 / 44100, 2.0 + 40000 / 44100)
    first, stop = frame_bounds(source, span)
    ds = descriptive_definitions(source, time_range=span, analysis_spec=SPEC, alignment=ALIGNMENT, temporal=True)
    short = [d for d in ds if d.selector.metric == metric("crest_db") and d.selector.scope.time_range != span]
    expected = {(first + i, first + i + 2048) for i in range(0, stop - first - 2048 + 1, 512)}
    # The same metric also has long-window entries; select by exact frame count.
    actual = {frame_bounds(source, d.selector.scope.time_range) for d in short}
    assert {v for v in actual if v[1] - v[0] == 2048} == expected
    assert first == 101 and stop == 40000
