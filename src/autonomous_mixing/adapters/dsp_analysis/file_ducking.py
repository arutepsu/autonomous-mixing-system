"""Verified-file, descriptive measurements for a frozen ducking pair."""

import hashlib

import numpy as np

from autonomous_mixing.adapters.dsp_analysis.ducking import control_gate, control_weight, measure_ducking
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import (
    FileAudioAnalyzer,
    IntegrityError,
    LocationResolutionError,
)
from autonomous_mixing.core.ports.analysis import validate_analysis_response
from autonomous_mixing.core.records.analysis import AnalysisResponse
from autonomous_mixing.core.records.artifacts import ArtifactKind
from autonomous_mixing.core.records.ducking import ProcessingControlEvidence
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar, Observation, TimeRange
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, Success
from autonomous_mixing.core.records.verification import MetricSelector
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition, SourceRequirement

ANALYZER = VersionRef("autonomous_mixing.file_ducking_analyzer", "1")
ACTIVATION = VersionRef("ducking.control_activation_fraction", "1")
OPEN_BAND = VersionRef("ducking.target_gate_open_band_rms", "1")
CLOSED_BAND = VersionRef("ducking.target_gate_closed_band_rms", "1")


def _source(artifact):
    return SourceRequirement(
        artifact.kind, artifact.source_track_ids, artifact.render_spec, artifact.sample_rate_hz,
        artifact.channel_count, artifact.timeline_start_seconds, artifact.frame_count,
    )  # fmt: skip


CURRENT_PAIR_ANALYZER = VersionRef("autonomous_mixing.file_current_pair_analyzer", "1")
CURRENT_ACTIVATION = VersionRef("pair.current_control_activation_fraction", "1")
CURRENT_OPEN_BAND = VersionRef("pair.current_target_gate_open_band_rms", "1")
CURRENT_CLOSED_BAND = VersionRef("pair.current_target_gate_closed_band_rms", "1")


def definitions_for(target, control, *, specification, alignment):
    return _definitions_for(
        target,
        control,
        specification=specification,
        alignment=alignment,
        analyzer=ANALYZER,
        metrics=(ACTIVATION, OPEN_BAND, CLOSED_BAND),
    )


PROCESSING_ANALYZER = VersionRef("autonomous_mixing.file_processing_control_analyzer", "1")
PROCESSING_ACTIVATION = VersionRef("processing.control_gate_activation_fraction", "1")
PROCESSING_OPEN_BAND = VersionRef("processing.target_gate_open_band_rms", "1")
PROCESSING_CLOSED_BAND = VersionRef("processing.target_gate_closed_band_rms", "1")
PROCESSING_ENVELOPE = VersionRef("processing.control_envelope_mean", "1")


def processing_control_definitions_for(target, control, *, specification, alignment):
    return _definitions_for(
        target,
        control,
        specification=specification,
        alignment=alignment,
        analyzer=PROCESSING_ANALYZER,
        metrics=(PROCESSING_ACTIVATION, PROCESSING_OPEN_BAND, PROCESSING_CLOSED_BAND, PROCESSING_ENVELOPE),
    )


def current_pair_definitions_for(target, control, *, specification, alignment):
    """Current audio on both tracks; not a claim about the renderer's fixed-control envelope."""
    return _definitions_for(
        target,
        control,
        specification=specification,
        alignment=alignment,
        analyzer=CURRENT_PAIR_ANALYZER,
        metrics=(CURRENT_ACTIVATION, CURRENT_OPEN_BAND, CURRENT_CLOSED_BAND),
    )


def _definitions_for(target, control, *, specification, alignment, analyzer, metrics):
    """Declare one pair and its full aligned clip for all three measurements."""
    geometry = (target.sample_rate_hz, target.timeline_start_seconds, target.frame_count)
    if (
        control.kind is not ArtifactKind.STEM
        or target.kind is not ArtifactKind.STEM
        or geometry != (control.sample_rate_hz, control.timeline_start_seconds, control.frame_count)
    ):
        raise ValueError("ducking analysis needs two aligned stems")
    scope = AnalysisScope(
        (*target.source_track_ids, *control.source_track_ids),
        TimeRange(target.timeline_start_seconds, target.timeline_end_seconds),
    )
    return tuple(
        MeasurementDefinition(
            MetricSelector(metric, scope), unit, specification, analyzer, alignment, (_source(target), _source(control))
        )  # fmt: skip
        for metric, unit in zip(
            metrics, ("ratio", "dBFS", "dBFS") if len(metrics) == 3 else ("ratio", "dBFS", "dBFS", "ratio"), strict=True
        )
    )


class FileDuckingAnalyzer(FileAudioAnalyzer):
    analyzer_identity = ANALYZER
    metric_identities = (ACTIVATION, OPEN_BAND, CLOSED_BAND)
    fixed_control_required = True
    processing_control_required = False

    def __init__(self, roots, *, permission, alignment, control_root_key=None, **settings):
        super().__init__(roots, **settings)
        self.permission = permission
        self.alignment = alignment
        self.control_root_key = control_root_key

    def analyze(self, request):
        pair = self.permission
        state = request.state
        try:
            target, control = (
                next(a for a in state.audio.artifacts if a.kind is ArtifactKind.STEM and a.source_track_ids == (track,))
                for track in (pair.target_track_id, pair.control_track_id)
            )
            fixed = next(g.input_artifact for g in state.processing.track_gains if g.track_id == pair.control_track_id)
            if self.fixed_control_required and fixed != control:  # D1 never edits the fixed control.
                raise ValueError("current ducking control does not match the fixed input")
            expected = _definitions_for(
                target,
                control,
                specification=request.specification.ref,
                alignment=self.alignment,
                analyzer=self.analyzer_identity,
                metrics=self.metric_identities,
            )
            if not set(request.definitions) <= set(expected):
                raise ValueError("ducking jobs differ from the frozen pair, geometry or measurement definitions")
            keys = {b.artifact_id: b.root_key for b in request.root_bindings}
            target_samples = self._read(target, keys[target.artifact_id])
            dependency = None
            if self.processing_control_required:
                if self.control_root_key is None:
                    raise ValueError("processing-control analyzer requires an explicitly bound input root")
                control_samples = self._read(fixed, self.control_root_key)
                gate = control_gate(control_samples, target.sample_rate_hz, pair.profile)
                weight = control_weight(control_samples, target.sample_rate_hz, pair.profile)
                dependency = ProcessingControlEvidence(
                    fixed,
                    state.revision,
                    pair.profile,
                    hashlib.sha256(gate.tobytes()).hexdigest(),
                    hashlib.sha256(weight.astype("<f8").tobytes()).hexdigest(),
                )
            else:
                control_samples = self._read(control, keys[control.artifact_id])
            measured = measure_ducking(control_samples, target_samples, target.sample_rate_hz, pair.profile)
        except (LocationResolutionError, IntegrityError, ValueError, StopIteration, KeyError) as error:
            return PortFailure(PortFailureCode.UNAVAILABLE, f"ducking analysis could not verify inputs: {error}",
                               retryable=False)  # fmt: skip
        values = {
            self.metric_identities[0]: MeasuredScalar(measured.activation_fraction, "ratio"),
            self.metric_identities[1]: measured.gate_open_band_rms,
            self.metric_identities[2]: measured.gate_closed_band_rms,
        }
        if self.processing_control_required:
            values[self.metric_identities[3]] = MeasuredScalar(float(np.mean(weight)), "ratio")
        now = self._clock.read().utc
        response = AnalysisResponse(tuple(
            Observation(self._fresh_id(), job.selector.metric, (target.artifact_id, control.artifact_id),
                        job.selector.scope, values[job.selector.metric], request.specification.ref, self.analyzer_identity, now, processing_control=dependency)
            for job in request.definitions
        ))  # fmt: skip
        validate_analysis_response(request, response)
        return Success(response)


class FileCurrentPairAnalyzer(FileDuckingAnalyzer):
    """Describe the current pair even after control edits; render control is still fixed separately."""

    analyzer_identity = CURRENT_PAIR_ANALYZER
    metric_identities = (CURRENT_ACTIVATION, CURRENT_OPEN_BAND, CURRENT_CLOSED_BAND)
    fixed_control_required = False


class FileProcessingControlAnalyzer(FileDuckingAnalyzer):
    """Current-pair subjects plus an explicitly bound fixed processing dependency; not post-fader control."""

    analyzer_identity = PROCESSING_ANALYZER
    metric_identities = (PROCESSING_ACTIVATION, PROCESSING_OPEN_BAND, PROCESSING_CLOSED_BAND, PROCESSING_ENVELOPE)
    fixed_control_required = False
    processing_control_required = True
