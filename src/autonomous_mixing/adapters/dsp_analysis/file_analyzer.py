"""File-backed ``AudioAnalyzer`` for full-band sample-peak and RMS levels (file-audio-analyzer design).

``FileAudioAnalyzer.analyze`` measures the jobs an ``AnalysisRequest`` names on the verified WAV files of
the request state's current audio members. Call sequence:

1. Batch validation, with no filesystem access: the request type (``ValueError`` otherwise), then the
   support of every job (``UNSUPPORTED``: another analyzer identity, metric, unit, a frequency-restricted
   scope, more or fewer than one source, or a source whose contributor set differs from the selector's
   tracks), then for every job the exact source subject among the current members, its coverage of the
   requested time range and a configured root (``INVALID_INPUT``: no or several matching artifacts, a
   source that does not cover the interval, or an unconfigured root key). Nothing partial is returned.
2. One ``RunClock`` reading supplies the batch's UTC creation time (start of the batch, not a persistence
   time). An invalid reading is a wiring error and raises ``ValueError``.
3. Each distinct selected artifact is resolved and verified once per call, in first-occurrence order of
   the jobs, through ``adapters.audio_io`` (bounded single capture, SHA-256, WAV format, declared metadata,
   finite samples); its jobs use exactly those samples, which are released before the next artifact.
   Expected resolution and integrity errors return ``UNAVAILABLE`` naming the code and artifact; there is
   no retry and no partial success. This states that the batch could not be completed, not a zero level.
4. Fresh ``ObservationId`` values are drawn from ``IdentitySource`` in job order; blank or already issued
   tokens (tracked per instance across calls) raise ``ValueError`` without regeneration.
5. Observations are returned in job order with the exact requested scope, the selected original artifact
   ID, the implemented metric/unit/analyzer identities and the request's specification, and are checked
   with ``validate_analysis_response`` before returning.

Time selection keeps exactly the source frames ``i`` whose declared project time
``timeline_start_seconds + i / sample_rate_hz`` lies in the start-inclusive, end-exclusive scope range,
located by lower-bound searches over that monotonic float expression; no rounding of requested times and
no tolerance. This maps the interval onto discrete samples; it does not establish physical alignment.

Unexpected ``OSError``, ``MemoryError``, numerical programming errors and clock or identity contract
errors propagate unchanged. Read limits bound each file, not total memory or wall-clock time. All state is
per instance and non-durable; the analyzer is meant for serial use and makes no concurrency claim. The
references below identify these algorithms; they are not scientifically justified thresholds.
"""

import bisect
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from autonomous_mixing.adapters.audio_io.integrity import IntegrityError, check_resolved_wav_integrity
from autonomous_mixing.adapters.audio_io.limits import AudioReadLimits
from autonomous_mixing.adapters.audio_io.locations import LocationResolutionError, resolve_artifact_location
from autonomous_mixing.adapters.dsp_analysis.band_spectrum import (
    RANGE_UNIT,
    RELATIVE_UNIT,
    SHORT_INPUT,
    THIRD_OCTAVE_BANDS,
    BandSpectrum,
    third_octave_band_spectrum,
)
from autonomous_mixing.adapters.dsp_analysis.levels import (
    DBFS,
    LevelResult,
    sample_peak_dbfs,
    sample_rms_dbfs,
)
from autonomous_mixing.core.ports.analysis import validate_analysis_response
from autonomous_mixing.core.ports.coordinator_runtime import IdentitySource, RunClock
from autonomous_mixing.core.records.analysis import AnalysisRequest, AnalysisResponse
from autonomous_mixing.core.records.artifacts import AudioArtifact
from autonomous_mixing.core.records.coordinator_runtime import ClockReading
from autonomous_mixing.core.records.identifiers import ArtifactId, ObservationId, VersionRef
from autonomous_mixing.core.records.invariants import require_instance, require_text
from autonomous_mixing.core.records.observation import (
    AnalysisScope,
    FrequencyRange,
    Observation,
    TimeRange,
    Unavailable,
)
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, PortResult, Success
from autonomous_mixing.core.records.verification import MetricSelector
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition, SourceRequirement

ANALYZER = VersionRef("autonomous_mixing.file_level_analyzer", "1")
SAMPLE_PEAK_DBFS = VersionRef("audio.sample_peak_dbfs", "1")
SAMPLE_RMS_DBFS = VersionRef("audio.sample_rms_dbfs", "1")
_KERNELS = {SAMPLE_PEAK_DBFS: sample_peak_dbfs, SAMPLE_RMS_DBFS: sample_rms_dbfs}


@dataclass(frozen=True)
class _Job:
    """One validated job: its definition and the exact current member it measures (adapter-local)."""

    definition: MeasurementDefinition
    artifact: AudioArtifact
    root_key: str


class _BatchRejected(Exception):
    """Internal signal carrying the typed failure of batch validation; never leaves ``analyze``."""

    def __init__(self, failure: PortFailure) -> None:
        super().__init__(failure.message)
        self.failure = failure


def _reject(code: PortFailureCode, message: str) -> _BatchRejected:
    return _BatchRejected(PortFailure(code, message, retryable=False))


def _label(definition: MeasurementDefinition) -> str:
    metric, scope = definition.selector.metric, definition.selector.scope
    tracks = ", ".join(str(t) for t in scope.track_ids)
    span = f"[{scope.time_range.start_seconds}, {scope.time_range.end_seconds}) s"
    return f"job {metric.name}@{metric.version} over tracks {tracks}, {span}"


def _unsupported_reason(definition: MeasurementDefinition) -> str | None:
    selector = definition.selector
    if definition.analyzer != ANALYZER:
        return f"analyzer {definition.analyzer.name}@{definition.analyzer.version} is not implemented here"
    if selector.metric not in _KERNELS:
        return "metric is not implemented by this analyzer"
    if definition.unit != DBFS:
        return f"unit {definition.unit!r} is not supported (only {DBFS!r})"
    if selector.scope.frequency_range is not None:
        return "frequency-restricted scopes are not supported by the full-band methods"
    if len(definition.sources) != 1:
        return f"exactly one source is supported, got {len(definition.sources)}"
    if set(definition.sources[0].source_track_ids) != set(selector.scope.track_ids):
        return "the source's contributors must equal the selector's tracks (no subset of a combined source)"
    return None


def _matches(artifact: AudioArtifact, source: SourceRequirement) -> bool:
    return (
        artifact.kind is source.kind
        and artifact.source_track_ids == source.source_track_ids
        and artifact.render_spec == source.render_spec
        and artifact.sample_rate_hz == source.sample_rate_hz
        and artifact.channel_count == source.channel_count
        and artifact.timeline_start_seconds == source.timeline_start_seconds
        and artifact.frame_count == source.frame_count
    )


def frame_bounds(artifact: AudioArtifact, time_range: TimeRange) -> tuple[int, int]:
    """Frame slice ``[first, stop)`` of the frames whose declared project time lies in ``time_range``.

    Frame ``i`` has time ``timeline_start_seconds + i / sample_rate_hz``, a non-decreasing float expression
    of ``i``; both bounds are lower-bound searches over it (first frame at or after start, first frame at or
    after end). ``first == stop`` means no sample lies in the interval.
    """
    start, rate = artifact.timeline_start_seconds, artifact.sample_rate_hz

    def time_of(i: int) -> float:
        return start + i / rate

    frames = range(artifact.frame_count)
    first = bisect.bisect_left(frames, time_range.start_seconds, key=time_of)
    stop = bisect.bisect_left(frames, time_range.end_seconds, key=time_of)
    return first, stop


class FileAudioAnalyzer:
    """Implements ``AudioAnalyzer`` with full-band sample-peak and RMS levels over configured roots.

    ``roots`` maps logical root keys to physical root paths and is copied at construction; nothing touches
    the filesystem until ``analyze``. ``max_file_bytes`` and ``max_decoded_bytes`` bound each file, exactly
    as in the shared WAV reader; they are caller-supplied resource bounds, not scientific thresholds.
    """

    _analyzer = ANALYZER
    _unsupported_reason = staticmethod(_unsupported_reason)

    def _measure_jobs(self, jobs, indices, samples):
        return {index: _measure(jobs[index], samples) for index in indices}

    def __init__(
        self,
        roots: Mapping[str, str],
        *,
        max_file_bytes: int,
        max_decoded_bytes: int,
        clock: RunClock,
        identities: IdentitySource,
    ) -> None:
        if not isinstance(roots, Mapping):
            raise ValueError(f"roots must be a Mapping, got {type(roots).__name__}")
        snapshot = dict(roots.items())
        for key, path in snapshot.items():
            require_text(key, "root key")
            require_text(path, f"root path for {key!r}")
        self._roots: dict[str, str] = snapshot
        self._limits = AudioReadLimits(max_file_bytes, max_decoded_bytes)
        if not callable(getattr(clock, "read", None)):
            raise ValueError("clock must provide read()")
        if not callable(getattr(identities, "next_token", None)):
            raise ValueError("identities must provide next_token()")
        self._clock = clock
        self._identities = identities
        self._issued: set[ObservationId] = set()

    def analyze(self, request: AnalysisRequest) -> PortResult[AnalysisResponse]:
        require_instance(request, AnalysisRequest, "request")
        try:
            jobs = self._plan(request)
        except _BatchRejected as rejected:
            return rejected.failure
        reading = self._clock.read()
        if not isinstance(reading, ClockReading):
            raise ValueError(f"clock returned {type(reading).__name__}, not a ClockReading")
        results: dict[int, LevelResult] = {}
        by_artifact: dict[ArtifactId, list[int]] = {}
        for index, job in enumerate(jobs):
            by_artifact.setdefault(job.artifact.artifact_id, []).append(index)
        for indices in by_artifact.values():
            artifact, root_key = jobs[indices[0]].artifact, jobs[indices[0]].root_key
            try:
                samples = self._read(artifact, root_key)
            except (LocationResolutionError, IntegrityError) as error:
                return PortFailure(
                    PortFailureCode.UNAVAILABLE,
                    f"{error.code.value}: artifact {artifact.artifact_id} under root {root_key!r} could not be "
                    f"read and verified: {error}",
                    retryable=False,
                )
            results.update(self._measure_jobs(jobs, indices, samples))
            del samples
        observations = tuple(
            Observation(
                self._fresh_id(),
                job.definition.selector.metric,
                (job.artifact.artifact_id,),
                job.definition.selector.scope,
                results[index],
                request.specification.ref,
                self._analyzer,
                reading.utc,
            )
            for index, job in enumerate(jobs)
        )
        response = AnalysisResponse(observations)
        validate_analysis_response(request, response)
        return Success(response)

    def _plan(self, request: AnalysisRequest) -> tuple[_Job, ...]:
        for definition in request.definitions:
            reason = self._unsupported_reason(definition)
            if reason is not None:
                raise _reject(PortFailureCode.UNSUPPORTED, f"{_label(definition)}: {reason}")
        root_keys = {binding.artifact_id: binding.root_key for binding in request.root_bindings}
        members = request.state.audio.artifacts
        jobs = []
        for definition in request.definitions:
            (source,) = definition.sources
            matching = [artifact for artifact in members if _matches(artifact, source)]
            if len(matching) != 1:
                found = "no" if not matching else f"{len(matching)} ambiguous"
                raise _reject(
                    PortFailureCode.INVALID_INPUT,
                    f"{_label(definition)}: {found} current artifacts match the declared source subject",
                )
            (artifact,) = matching
            span = definition.selector.scope.time_range
            if artifact.timeline_start_seconds > span.start_seconds or artifact.timeline_end_seconds < span.end_seconds:
                raise _reject(
                    PortFailureCode.INVALID_INPUT,
                    f"{_label(definition)}: artifact {artifact.artifact_id} does not cover the requested time range",
                )
            root_key = root_keys[artifact.artifact_id]
            if root_key not in self._roots:
                raise _reject(
                    PortFailureCode.INVALID_INPUT,
                    f"{_label(definition)}: root key {root_key!r} of artifact {artifact.artifact_id} is not configured",
                )
            jobs.append(_Job(definition, artifact, root_key))
        return tuple(jobs)

    def _read(self, artifact: AudioArtifact, root_key: str) -> np.ndarray:
        location = resolve_artifact_location(artifact, root=self._roots[root_key])
        checked = check_resolved_wav_integrity(
            location, max_file_bytes=self._limits.max_file_bytes, max_decoded_bytes=self._limits.max_decoded_bytes
        )
        return checked.samples

    def _fresh_id(self) -> ObservationId:
        token = self._identities.next_token()
        if not isinstance(token, str):
            raise ValueError(f"identity source returned {type(token).__name__}, not a string token")
        observation_id = ObservationId(token)
        if observation_id in self._issued:
            raise ValueError(f"identity source reused token {token!r}")
        self._issued.add(observation_id)
        return observation_id


def _measure(job: _Job, samples: np.ndarray) -> LevelResult:
    """Apply the job's kernel to its selected frames; an empty selection is reported by the kernel."""
    first, stop = frame_bounds(job.artifact, job.definition.selector.scope.time_range)
    return _KERNELS[job.definition.selector.metric](samples[first:stop])


# E2e: separate descriptive measurement identity; the level analyzer retains its metric contract.
BAND_ANALYZER = VersionRef("autonomous_mixing.file_band_spectrum_analyzer", "1")
SPECTRAL_RANGE_LEVEL_DB = VersionRef("spectral_range_level_db", "1")
RELATIVE_BAND_LEVEL_DB = VersionRef("relative_band_level_db", "1")
SPECTRAL_GRID = (THIRD_OCTAVE_BANDS[0][0], THIRD_OCTAVE_BANDS[-1][1])


def band_spectrum_definitions(
    source: SourceRequirement, *, time_range: TimeRange, analysis_spec: VersionRef, alignment: VersionRef
) -> tuple[MeasurementDefinition, ...]:
    """The complete fixed 27-job grid for one exact source/window, without reading files or selecting tracks."""
    require_instance(source, SourceRequirement, "source")
    entries = (
        (SPECTRAL_RANGE_LEVEL_DB, SPECTRAL_GRID, RANGE_UNIT),
        *((RELATIVE_BAND_LEVEL_DB, band, RELATIVE_UNIT) for band in THIRD_OCTAVE_BANDS),
    )
    return tuple(
        MeasurementDefinition(
            MetricSelector(metric, AnalysisScope(source.source_track_ids, time_range, FrequencyRange(*edges))),
            unit,
            analysis_spec,
            BAND_ANALYZER,
            alignment,
            (source,),
        )
        for metric, edges, unit in entries
    )


def _band_unsupported_reason(definition: MeasurementDefinition) -> str | None:
    if definition.analyzer != BAND_ANALYZER:
        return "analyzer identity is not implemented by the band-spectrum analyzer"
    metric = definition.selector.metric
    if metric not in (SPECTRAL_RANGE_LEVEL_DB, RELATIVE_BAND_LEVEL_DB):
        return "metric is not implemented by the band-spectrum analyzer"
    unit = RANGE_UNIT if metric == SPECTRAL_RANGE_LEVEL_DB else RELATIVE_UNIT
    if definition.unit != unit:
        return f"unit must be {unit!r} for this spectral metric"
    frequency = definition.selector.scope.frequency_range
    if frequency is None:
        return "spectral metrics require the exact declared frequency range"
    edges = (frequency.low_hz, frequency.high_hz)
    if (metric == SPECTRAL_RANGE_LEVEL_DB and edges != SPECTRAL_GRID) or (
        metric == RELATIVE_BAND_LEVEL_DB and edges not in THIRD_OCTAVE_BANDS
    ):
        return "frequency range is not the fixed spectral grid or one of its exact bands"
    if len(definition.sources) != 1:
        return "exactly one source is supported"
    if frequency.high_hz > definition.sources[0].sample_rate_hz / 2:
        return "requested frequency scope exceeds the source Nyquist frequency"
    if set(definition.sources[0].source_track_ids) != set(definition.selector.scope.track_ids):
        return "source contributors must equal selector tracks"
    return None


class FileBandSpectrumAnalyzer(FileAudioAnalyzer):
    """Verified-file descriptive Welch observations; no diagnosis, activity gate or perceptual threshold.

    Shares batch validation, single verified read per artifact, exact frame selection, clock/identity handling and
    atomic return behavior with FileAudioAnalyzer. Calculates the complete spectrum once per artifact/window in a
    call, then selects requested values. No cache crosses calls, states or files. The full fixed-grid denominator
    is used even for a request that selects only a subset of bands. Unavailable reasons stay in local observations.
    """

    _analyzer = BAND_ANALYZER
    _unsupported_reason = staticmethod(_band_unsupported_reason)

    def _measure_jobs(self, jobs, indices, samples):
        spectra = {}
        values = {}
        for index in indices:
            job = jobs[index]
            first, stop = frame_bounds(job.artifact, job.definition.selector.scope.time_range)
            key = (first, stop)
            if key not in spectra:
                spectra[key] = (
                    BandSpectrum(Unavailable(SHORT_INPUT), tuple(Unavailable(SHORT_INPUT) for _ in THIRD_OCTAVE_BANDS))
                    if first == stop
                    else third_octave_band_spectrum(samples[first:stop], job.artifact.sample_rate_hz)
                )
            spectrum = spectra[key]
            if job.definition.selector.metric == SPECTRAL_RANGE_LEVEL_DB:
                values[index] = spectrum.range_level
            else:
                band = job.definition.selector.scope.frequency_range
                values[index] = spectrum.relative_levels[THIRD_OCTAVE_BANDS.index((band.low_hz, band.high_hz))]
        return values
