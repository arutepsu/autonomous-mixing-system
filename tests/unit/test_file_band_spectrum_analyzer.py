"""E2e file wiring on synthetic WAVs only; no study audio, provider or MIDI."""

import hashlib
import json
from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf
from test_file_audio_analyzer import P1, RENDER_REF, SAMPLE_PEAK_DBFS, SAMPLE_RMS_DBFS, T1, T2, Clock, Spy, Tokens, make
from test_file_audio_analyzer import Files as BaseFiles
from test_file_audio_analyzer import job as level_job

import autonomous_mixing.adapters.dsp_analysis.file_analyzer as module
from autonomous_mixing.adapters.dsp_analysis.band_spectrum import (
    RANGE_UNIT,
    RELATIVE_UNIT,
    SHORT_INPUT,
    THIRD_OCTAVE_BANDS,
    third_octave_band_spectrum,
)
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import (
    BAND_ANALYZER,
    RELATIVE_BAND_LEVEL_DB,
    SPECTRAL_RANGE_LEVEL_DB,
    FileBandSpectrumAnalyzer,
)
from autonomous_mixing.adapters.journal.record_codec import encode
from autonomous_mixing.core.records.artifacts import ArtifactKind, AudioArtifact
from autonomous_mixing.core.records.identifiers import ArtifactId, Revision, VersionRef
from autonomous_mixing.core.records.observation import AnalysisScope, FrequencyRange, TimeRange, Unavailable
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, Success

RATE = 44100
FRAMES = 65536
FULL = TimeRange(0.0, FRAMES / RATE)
GRID = (THIRD_OCTAVE_BANDS[0][0], THIRD_OCTAVE_BANDS[-1][1])
LIMIT = 8 << 20


class Files(BaseFiles):
    def __init__(self, tmp, samples=None, rate=RATE):
        self.rate = rate
        self.dirs = {key: tmp / key for key in ("inputs", "outputs")}
        for p in self.dirs.values():
            p.mkdir()
        self.roots = {k: str(v) for k, v in self.dirs.items()}
        if samples is None:
            t = np.arange(FRAMES) / rate
            samples = np.column_stack(
                (
                    0.2 * np.sin(2 * np.pi * 1000 * t) + 0.1 * np.sin(2 * np.pi * 80 * t),
                    0.15 * np.sin(2 * np.pi * 1000 * t),
                )
            )
        self.s1 = self.write("inputs", "s1", (T1,), samples)
        self.s2 = self.write("inputs", "s2", (T2,), np.zeros_like(samples))
        self.mix = self.write("outputs", "mix", (T1, T2), samples, ArtifactKind.MIX)
        self.keys = {"s1": "inputs", "s2": "inputs", "mix": "outputs"}
        self.state = self.state_of((self.s1, self.s2, self.mix))

    def write(self, root, aid, tracks, samples, kind=ArtifactKind.STEM):
        path = self.dirs[root] / f"{aid}.wav"
        sf.write(path, np.asarray(samples, dtype=np.float64), self.rate, format="WAV", subtype="DOUBLE")
        return AudioArtifact(
            ArtifactId(aid),
            P1,
            Revision("r1"),
            tracks,
            kind,
            f"{aid}.wav",
            0.0,
            self.rate,
            2,
            len(samples),
            hashlib.sha256(path.read_bytes()).hexdigest(),
            RENDER_REF,
        )

    def request(self, definitions, **kwargs):
        kwargs.setdefault("scope", AnalysisScope((T1, T2), TimeRange(0.0, self.s1.frame_count / self.rate)))
        return super().request(definitions, **kwargs)


def job(artifact, band=None, span=FULL, **kw):
    metric = SPECTRAL_RANGE_LEVEL_DB if band is None else RELATIVE_BAND_LEVEL_DB
    edges = GRID if band is None else THIRD_OCTAVE_BANDS[band]
    fields = dict(
        unit=RANGE_UNIT if band is None else RELATIVE_UNIT,
        analyzer=BAND_ANALYZER,
        frequency_range=FrequencyRange(*edges),
    )
    fields.update(kw)
    return level_job(metric, artifact, span, **fields)


def analyzer(files, **kw):
    fields = dict(max_file_bytes=LIMIT, max_decoded_bytes=LIMIT, clock=Clock(), identities=Tokens())
    fields.update(kw)
    return FileBandSpectrumAnalyzer(files.roots, **fields)


def jobs(artifact, span=FULL):
    return (job(artifact, span=span), *(job(artifact, b, span) for b in range(26)))


def test_legacy_observation_encoding_pin(tmp_path):
    f = BaseFiles(tmp_path)
    result = make(f.roots).analyze(f.request((level_job(SAMPLE_PEAK_DBFS, f.s1), level_job(SAMPLE_RMS_DBFS, f.mix))))
    payload = json.dumps(encode(result.value), sort_keys=True, separators=(",", ":"))
    assert (
        hashlib.sha256(payload.encode()).hexdigest()
        == "4d63039e26abf63f71e0255300522f5e3b4bebf3a2e0dd747eb68148e29f2496"
    )


def test_all_27_values_and_metadata_match_kernel(tmp_path):
    f = Files(tmp_path)
    defs = jobs(f.s1)
    result = analyzer(f).analyze(f.request(defs))
    assert isinstance(result, Success), result
    samples, rate = sf.read(f.dirs["inputs"] / "s1.wav", dtype="float64", always_2d=True)
    expected = third_octave_band_spectrum(samples, rate)
    assert tuple(o.result for o in result.value.observations) == (expected.range_level, *expected.relative_levels)
    for observation, definition in zip(result.value.observations, defs, strict=True):
        assert observation.metric == definition.selector.metric and observation.scope == definition.selector.scope
        assert observation.artifact_ids == (f.s1.artifact_id,) and observation.analyzer == BAND_ANALYZER
        assert observation.analysis_spec == definition.analysis_spec


def test_one_read_per_artifact_and_one_spectrum_per_window(tmp_path, monkeypatch):
    f = Files(tmp_path)
    read = Spy(module.check_resolved_wav_integrity)
    kernel = Spy(module.third_octave_band_spectrum)
    monkeypatch.setattr(module, "check_resolved_wav_integrity", read)
    monkeypatch.setattr(module, "third_octave_band_spectrum", kernel)
    span = TimeRange(0.1, 1.3)
    defs = (*jobs(f.s1), *jobs(f.mix), job(f.s1, 0, span), job(f.s1, 1, span))
    result = analyzer(f).analyze(f.request(defs))
    assert isinstance(result, Success)
    assert len(read.calls) == 2 and len(kernel.calls) == 3
    assert [o.scope for o in result.value.observations] == [d.selector.scope for d in defs]


@pytest.mark.parametrize("span", [TimeRange(0.1, 1.3), TimeRange(0.100001, 1.300001)])
def test_exact_time_slice_matches_frame_selection(tmp_path, span):
    f = Files(tmp_path)
    samples, rate = sf.read(f.dirs["inputs"] / "s1.wav", dtype="float64", always_2d=True)
    first, stop = module.frame_bounds(f.s1, span)
    expected = third_octave_band_spectrum(samples[first:stop], rate)
    result = analyzer(f).analyze(f.request(jobs(f.s1, span)))
    assert tuple(o.result for o in result.value.observations) == (expected.range_level, *expected.relative_levels)


@pytest.mark.parametrize(
    "change",
    [
        {"analyzer": VersionRef("wrong", "1")},
        {"unit": "dBFS"},
        {"frequency_range": None},
        {"frequency_range": FrequencyRange(40.0, 100.0)},
    ],
)
def test_unsupported_jobs_fail_before_clock_or_io(tmp_path, monkeypatch, change):
    f = Files(tmp_path)
    clock = Clock()

    def forbidden(*a, **kw):
        raise AssertionError("must not read")

    monkeypatch.setattr(module, "resolve_artifact_location", forbidden)
    d = job(f.s1, **change)
    result = analyzer(f, clock=clock).analyze(f.request((d,)))
    assert isinstance(result, PortFailure) and result.code == PortFailureCode.UNSUPPORTED
    assert clock.reads == 0


@pytest.mark.parametrize("case", ["short", "silence", "nyquist", "empty"])
def test_unavailable_values_are_not_replaced_with_numbers(tmp_path, case):
    samples = np.zeros((FRAMES, 2)) if case == "silence" else np.ones((100 if case == "short" else FRAMES, 2)) * 0.1
    rate = 22050 if case == "nyquist" else RATE
    f = Files(tmp_path, samples, rate)
    span = TimeRange(0.000001, 0.000002) if case == "empty" else TimeRange(0.0, len(samples) / rate)
    result = analyzer(f).analyze(f.request((job(f.s1, 0, span),) if case == "nyquist" else jobs(f.s1, span)))
    assert isinstance(result, Success)
    assert all(isinstance(o.result, Unavailable) for o in result.value.observations)
    if case in ("short", "empty"):
        assert all(o.result.reason == SHORT_INPUT for o in result.value.observations)


def test_integrity_failure_returns_no_partial_batch(tmp_path):
    f = Files(tmp_path)
    with (f.dirs["outputs"] / "mix.wav").open("ab") as stream:
        stream.write(b"changed")
    tokens = Tokens()
    result = analyzer(f, identities=tokens).analyze(f.request((*jobs(f.s1), *jobs(f.mix))))
    assert isinstance(result, PortFailure) and result.code == PortFailureCode.UNAVAILABLE
    assert tokens.count == 0


def test_fresh_ids_are_never_reused_across_calls(tmp_path):
    f = Files(tmp_path)
    a = analyzer(f, identities=Tokens(["same", "same"]))
    req = f.request((job(f.s1),))
    assert isinstance(a.analyze(req), Success)
    with pytest.raises(ValueError, match="reused"):
        a.analyze(req)


def test_invalid_clock_is_a_wiring_error(tmp_path):
    f = Files(tmp_path)
    with pytest.raises(ValueError, match="ClockReading"):
        analyzer(f, clock=Clock(object())).analyze(f.request((job(f.s1),)))


def test_whole_clip_gain_changes_range_but_not_shape(tmp_path):
    # Broadband power avoids conditioning the assertion on numerical leakage near zero.
    f = Files(tmp_path, np.random.default_rng(42).normal(0.0, 0.1, (FRAMES, 2)))
    samples, _ = sf.read(f.dirs["inputs"] / "s1.wav", dtype="float64", always_2d=True)
    g = f.write("inputs", "g", (T1,), samples * 10 ** (-3 / 20))
    state = replace(f.state, audio=replace(f.state.audio, artifacts=(g, f.s2, f.mix)))
    req = f.request(jobs(g), state=state, keys={"g": "inputs", "s2": "inputs", "mix": "outputs"})
    baseline = analyzer(f).analyze(f.request(jobs(f.s1))).value.observations
    changed = analyzer(f).analyze(req).value.observations
    assert changed[0].result.value - baseline[0].result.value == pytest.approx(-3.0, abs=1e-9)
    assert [o.result.value for o in changed[1:]] == pytest.approx([o.result.value for o in baseline[1:]], abs=1e-9)


def test_scope_above_nyquist_is_refused_before_clock_or_read(tmp_path, monkeypatch):
    f = Files(tmp_path, rate=22050)
    clock = Clock()

    def forbidden(*a, **kw):
        raise AssertionError("must not read")

    monkeypatch.setattr(module, "resolve_artifact_location", forbidden)
    result = analyzer(f, clock=clock).analyze(f.request(jobs(f.s1, TimeRange(0.0, FRAMES / 22050))))
    assert isinstance(result, PortFailure) and result.code == PortFailureCode.UNSUPPORTED
    assert "Nyquist" in result.message and clock.reads == 0


@pytest.mark.parametrize("kind", ["multiple", "contributors"])
def test_source_shape_is_rejected_before_io(tmp_path, monkeypatch, kind):
    from test_file_audio_analyzer import source_of

    f = Files(tmp_path)
    clock = Clock()
    d = job(f.mix, tracks=(T1,)) if kind == "contributors" else job(f.mix, sources=(source_of(f.s1), source_of(f.s2)))

    def forbidden(*a, **kw):
        raise AssertionError("must not read")

    monkeypatch.setattr(module, "resolve_artifact_location", forbidden)
    result = analyzer(f, clock=clock).analyze(f.request((d,)))
    assert isinstance(result, PortFailure) and result.code == PortFailureCode.UNSUPPORTED
    assert clock.reads == 0


def test_grid_definition_helper_and_real_router_keep_job_order(tmp_path):
    from test_file_audio_analyzer import ALIGNMENT, ANALYZER, SPEC, source_of

    from autonomous_mixing.adapters.dsp_analysis.analysis_router import AnalysisRouter
    from autonomous_mixing.adapters.dsp_analysis.file_analyzer import band_spectrum_definitions

    f = Files(tmp_path)
    generated = band_spectrum_definitions(source_of(f.s1), time_range=FULL, analysis_spec=SPEC, alignment=ALIGNMENT)
    assert generated == jobs(f.s1)
    defs = (generated[1], level_job(SAMPLE_RMS_DBFS, f.s1, FULL), generated[0], *generated[2:])
    routes = AnalysisRouter(
        {
            ANALYZER: make(f.roots, identities=Tokens(prefix="level"), max_file_bytes=LIMIT, max_decoded_bytes=LIMIT),
            BAND_ANALYZER: analyzer(f, identities=Tokens(prefix="band")),
        }
    )
    result = routes.analyze(f.request(defs))
    assert isinstance(result, Success), result
    assert [o.metric for o in result.value.observations] == [d.selector.metric for d in defs]
    assert [o.analyzer for o in result.value.observations] == [d.analyzer for d in defs]


def test_unknown_metric_is_refused_before_clock_or_io(tmp_path):
    f = Files(tmp_path)
    clock = Clock()
    d = job(f.s1)
    d = replace(d, selector=replace(d.selector, metric=VersionRef("unsupported.spectral", "1")))
    result = analyzer(f, clock=clock).analyze(f.request((d,)))
    assert isinstance(result, PortFailure) and result.code == PortFailureCode.UNSUPPORTED
    assert clock.reads == 0


def test_a_new_file_after_bell_filter_is_measured_fresh(tmp_path):
    from autonomous_mixing.adapters.rendering.dsp import apply_bell_eq

    f = Files(tmp_path, np.random.default_rng(42).normal(0.0, 0.1, (FRAMES, 2)))
    a = analyzer(f)
    initial = a.analyze(f.request(jobs(f.s1))).value.observations
    samples, _ = sf.read(f.dirs["inputs"] / "s1.wav", dtype="float64", always_2d=True)
    filtered = apply_bell_eq(samples, centre_frequency_hz=1000.0, gain_db=6.0, q=1.0, sample_rate_hz=RATE)
    changed = f.write("inputs", "filtered", (T1,), filtered)
    state = replace(f.state, audio=replace(f.state.audio, artifacts=(changed, f.s2, f.mix)))
    response = a.analyze(
        f.request(jobs(changed), state=state, keys={"filtered": "inputs", "s2": "inputs", "mix": "outputs"})
    )
    assert isinstance(response, Success)
    current = response.value.observations
    expected = third_octave_band_spectrum(filtered, RATE)
    assert tuple(o.result for o in current) == (expected.range_level, *expected.relative_levels)
    band = next(i for i, (low, high) in enumerate(THIRD_OCTAVE_BANDS) if low <= 1000.0 < high)
    assert current[band + 1].result.value > initial[band + 1].result.value
    assert {o.observation_id for o in initial}.isdisjoint(o.observation_id for o in current)


def test_frozen_definitions_and_results_roundtrip_then_remeasure(tmp_path):
    from autonomous_mixing.adapters.journal.record_codec import decode

    f = Files(tmp_path)
    request = f.request(jobs(f.s1))
    restored = decode(encode(request))
    assert restored == request
    first = analyzer(f).analyze(request)
    second = analyzer(f, identities=Tokens(prefix="new-process")).analyze(restored)
    assert decode(encode(first.value)) == first.value
    assert [o.result for o in first.value.observations] == [o.result for o in second.value.observations]
    assert {o.observation_id for o in first.value.observations}.isdisjoint(
        o.observation_id for o in second.value.observations
    )
