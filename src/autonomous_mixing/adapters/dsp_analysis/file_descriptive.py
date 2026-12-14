"""Verified-file MB1-A observations using existing records/port/atomic reader; no musical policy.

New identities only. Every scope is the actual requested sample selection; canonical temporal-definition
builder records exact selected/window/tail frame geometry as additional scalar observations. Summary jobs
use fixed short/long grids, never an activity-selected denominator. Persistence is an explicit pure helper,
not an implicit threshold in these observations.
"""

from autonomous_mixing.adapters.dsp_analysis.band_spectrum import THIRD_OCTAVE_BANDS
from autonomous_mixing.adapters.dsp_analysis.descriptive import (
    LONG_HOP,
    LONG_WINDOW,
    SHORT_HOP,
    SHORT_WINDOW,
    SPECTRAL_UNITS,
    TIME_UNITS,
    spectral_values,
    summarize,
    time_values,
    window_spans,
)
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import FileAudioAnalyzer, frame_bounds
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.observation import (
    AnalysisScope,
    FrequencyRange,
    MeasuredScalar,
    TimeRange,
)
from autonomous_mixing.core.records.verification import MetricSelector
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition, SourceRequirement

ANALYZER = VersionRef("autonomous_mixing.file_mb1_descriptive_analyzer", "1")


def metric(name):
    return VersionRef("mb1." + name, "1")


# ref -> (kind, key, unit, grid, summary); closed registry, no arbitrary expressions from input.
_SPECS = {metric(key): ("time", key, unit, None, None) for key, unit in TIME_UNITS.items()}
for _grid in ("periodogram", "welch"):
    for _key, _unit in SPECTRAL_UNITS.items():
        _SPECS[metric(_grid + "." + _key)] = ("spectral", _key, _unit, _grid, None)
for _grid in ("short", "long"):
    for _key, _unit in TIME_UNITS.items():
        for _summary in ("q10", "q50", "q90", "available_count", "unavailable_count"):
            _SPECS[metric(_grid + "." + _key + "." + _summary)] = (
                "time_summary",
                _key,
                "windows" if _summary.endswith("count") else _unit,
                _grid,
                _summary,
            )
    for _key in ("window_count", "tail_frames", "first_frame", "stop_frame", "selected_frames"):
        _SPECS[metric(_grid + "." + _key)] = (
            "geometry",
            _key,
            "windows" if _key == "window_count" else "frames",
            _grid,
            None,
        )
for _key, _unit in SPECTRAL_UNITS.items():
    for _summary in ("q10", "q50", "q90", "available_count", "unavailable_count"):
        _SPECS[metric("periodogram." + _key + "." + _summary)] = (
            "spectral_summary",
            _key,
            "windows" if _summary.endswith("count") else _unit,
            "long",
            _summary,
        )


def _reason(d):
    if d.analyzer != ANALYZER:
        return "wrong MB1 analyzer identity"
    spec = _SPECS.get(d.selector.metric)
    if spec is None:
        return "unsupported MB1 metric/version"
    kind, key, unit, grid, summary = spec
    if d.unit != unit:
        return "wrong MB1 metric unit"
    if len(d.sources) != 1:
        return "exactly one native source is required"
    source = d.sources[0]
    if set(source.source_track_ids) != set(d.selector.scope.track_ids):
        return "source contributors differ from tracks"
    frequency = d.selector.scope.frequency_range
    if kind.startswith("spectral"):
        if frequency is None or (frequency.low_hz, frequency.high_hz) not in THIRD_OCTAVE_BANDS:
            return "exact fixed MB1 spectral band required"
        if frequency.high_hz > source.sample_rate_hz / 2:
            return "scope exceeds source Nyquist frequency"
    elif frequency is not None:
        return "time-domain MB1 metrics require full-band scope"
    return None


def _definition(source, span, ref, spec, alignment, band):
    _, _, unit, _, _ = _SPECS[ref]
    return MeasurementDefinition(
        MetricSelector(
            ref, AnalysisScope(source.source_track_ids, span, None if band is None else FrequencyRange(*band))
        ),
        unit,
        spec,
        ANALYZER,
        alignment,
        (source,),
    )


def descriptive_definitions(source, *, time_range, analysis_spec, alignment, temporal=False, max_jobs=20000):
    """Explicit complete new job family. No reads, current-state guess, threshold or source discovery.

    ``temporal=False`` emits full-scope time + Welch descriptions. True additionally emits all complete
    short/long native time windows, periodogram windows, their quantiles/counts and fixed geometry.
    Frame-grid timestamps must remain invertible through the existing frame-selection convention.
    """
    require_instance(source, SourceRequirement, "source")
    require_instance(time_range, TimeRange, "time range")
    if type(temporal) is not bool:
        raise ValueError("temporal selection must be boolean")
    if type(max_jobs) is not int or max_jobs < 1:
        raise ValueError("job budget must be a positive integer")
    start = source.timeline_start_seconds
    try:
        end = start + source.frame_count / source.sample_rate_hz
    except OverflowError as error:
        raise ValueError("source frame geometry is not representable") from error
    import math

    if not math.isfinite(end):
        raise ValueError("source frame geometry is not representable")
    if time_range.start_seconds < start or time_range.end_seconds > end:
        raise ValueError("scope exceeds source")
    first, stop = frame_bounds(source, time_range)
    frames = stop - first
    upper_jobs = len(TIME_UNITS) + len(SPECTRAL_UNITS) * len(THIRD_OCTAVE_BANDS)
    if temporal:
        short_count = max(0, (frames - SHORT_WINDOW) // SHORT_HOP + 1)
        long_count = max(0, (frames - LONG_WINDOW) // LONG_HOP + 1)
        upper_jobs += 2 * (len(TIME_UNITS) * 5 + 5) + (short_count + long_count) * len(TIME_UNITS)
        upper_jobs += (long_count + 5) * len(SPECTRAL_UNITS) * len(THIRD_OCTAVE_BANDS)
    if upper_jobs > max_jobs:
        raise ValueError("MB1 definition expansion exceeds the explicit job budget")
    entries = []

    def add(ref, span=time_range, band=None):
        entries.append(_definition(source, span, ref, analysis_spec, alignment, band))

    for key in TIME_UNITS:
        add(metric(key))
    # Complete Welch grid: unsupported full grids fail before file/clock access, never reduced silently.
    for key in SPECTRAL_UNITS:
        for band in THIRD_OCTAVE_BANDS:
            add(metric("welch." + key), band=band)
    if temporal:
        for name, window, hop in (("short", SHORT_WINDOW, SHORT_HOP), ("long", LONG_WINDOW, LONG_HOP)):
            for ref, spec in _SPECS.items():
                if spec[0] in ("geometry", "time_summary") and spec[3] == name:
                    add(ref)
            for a, b in window_spans(stop - first, window, hop):
                span = TimeRange(
                    start + (first + a) / source.sample_rate_hz, start + (first + b) / source.sample_rate_hz
                )
                if frame_bounds(source, span) != (first + a, first + b):
                    raise ValueError("temporal frame geometry is not representable by project timestamps")
                for key in TIME_UNITS:
                    add(metric(key), span)
                if name == "long":
                    for key in SPECTRAL_UNITS:
                        for band in THIRD_OCTAVE_BANDS:
                            add(metric("periodogram." + key), span, band)
        for ref, spec in _SPECS.items():
            if spec[0] == "spectral_summary":
                for band in THIRD_OCTAVE_BANDS:
                    add(ref, band=band)
    # Full clip may equal one of the window scopes: same metric/scope must occur only once.
    return tuple(dict.fromkeys(entries))


def summary_definitions(source, *, time_range, analysis_spec, alignment, max_jobs=20000):
    """Direct V1: full-scope time/Welch values plus fixed-grid summaries and geometry.

    No temporal definitions or window spans are built, even transiently. The exact output count is
    checked before allocating any MeasurementDefinition. This bounds definition expansion only:
    actual analysis still reads the source and computes all complete windows under existing file
    limits. It is not a constant-memory/CPU guarantee and does not choose a musical threshold.
    Existing V0/V3 construction, identities, metric meanings and ordering stay unchanged.
    """
    import math

    require_instance(source, SourceRequirement, "source")
    require_instance(time_range, TimeRange, "time range")
    require_instance(analysis_spec, VersionRef, "analysis spec")
    require_instance(alignment, VersionRef, "alignment")
    if type(max_jobs) is not int or max_jobs < 1:
        raise ValueError("job budget must be a positive integer")
    try:
        end = source.timeline_start_seconds + source.frame_count / source.sample_rate_hz
    except OverflowError as error:
        raise ValueError("source frame geometry is not representable") from error
    if not math.isfinite(end):
        raise ValueError("source frame geometry is not representable")
    if time_range.start_seconds < source.timeline_start_seconds or time_range.end_seconds > end:
        raise ValueError("scope exceeds source")
    # Count the closed registry, not the clip's windows. No partial grids or result-dependent selection.
    expected = len(TIME_UNITS) + len(SPECTRAL_UNITS) * len(THIRD_OCTAVE_BANDS)
    expected += sum(1 for spec in _SPECS.values() if spec[0] in ("geometry", "time_summary"))
    expected += sum(len(THIRD_OCTAVE_BANDS) for spec in _SPECS.values() if spec[0] == "spectral_summary")
    if expected > max_jobs:
        raise ValueError("MB1 summary definition expansion exceeds the explicit job budget")
    entries = []

    def add(ref, band=None):
        entries.append(_definition(source, time_range, ref, analysis_spec, alignment, band))

    for key in TIME_UNITS:
        add(metric(key))
    for key in SPECTRAL_UNITS:
        for band in THIRD_OCTAVE_BANDS:
            add(metric("welch." + key), band)
    for grid in ("short", "long"):
        for ref, spec in _SPECS.items():
            if spec[0] in ("geometry", "time_summary") and spec[3] == grid:
                add(ref)
    for ref, spec in _SPECS.items():
        if spec[0] == "spectral_summary":
            for band in THIRD_OCTAVE_BANDS:
                add(ref, band)
    return tuple(entries)


def _summary(values, name):
    s = summarize(values)
    if name == "available_count":
        return MeasuredScalar(float(s.available), "windows")
    if name == "unavailable_count":
        return MeasuredScalar(float(s.unavailable), "windows")
    return s.quantiles[("q10", "q50", "q90").index(name)]


class FileDescriptiveAnalyzer(FileAudioAnalyzer):
    """Same verified atomic read/clock/IDs as the existing level analyzer; local per-call caches only."""

    _analyzer = ANALYZER
    _unsupported_reason = staticmethod(_reason)

    def _measure_jobs(self, jobs, indices, samples):
        time_cache = {}
        spectral_cache = {}
        summary_cache = {}

        def time(a, b):
            key = (a, b)
            if key not in time_cache:
                time_cache[key] = time_values(samples[a:b])
            return time_cache[key]

        def spectrum(a, b, periodogram, rate):
            key = (a, b, periodogram, rate)
            if key not in spectral_cache:
                spectral_cache[key] = spectral_values(samples[a:b], rate, periodogram=periodogram)
            return spectral_cache[key]

        results = {}
        for index in indices:
            job = jobs[index]
            d = job.definition
            kind, key, unit, grid, summary = _SPECS[d.selector.metric]
            first, stop = frame_bounds(job.artifact, d.selector.scope.time_range)
            rate = job.artifact.sample_rate_hz
            band = d.selector.scope.frequency_range
            bi = None if band is None else THIRD_OCTAVE_BANDS.index((band.low_hz, band.high_hz))
            window, hop = (SHORT_WINDOW, SHORT_HOP) if grid == "short" else (LONG_WINDOW, LONG_HOP)
            if kind == "time":
                value = time(first, stop)[key]
            elif kind == "spectral":
                value = spectrum(first, stop, grid == "periodogram", rate)[key][bi]
            elif kind == "geometry":
                spans = window_spans(stop - first, window, hop)
                number = {
                    "window_count": len(spans),
                    "tail_frames": stop - first - (spans[-1][1] if spans else 0),
                    "first_frame": first,
                    "stop_frame": stop,
                    "selected_frames": stop - first,
                }[key]
                value = MeasuredScalar(float(number), unit)
            else:
                sk = (first, stop, kind, key, grid, bi)
                if sk not in summary_cache:
                    spans = window_spans(stop - first, window, hop)
                    summary_cache[sk] = tuple(
                        time(first + a, first + b)[key]
                        if kind == "time_summary"
                        else spectrum(first + a, first + b, True, rate)[key][bi]
                        for a, b in spans
                    )
                value = _summary(summary_cache[sk], summary)
            results[index] = value
        return results
