"""What the experimental masking rule assessed, as public facts for the decision packet (ADR-048, Proposed).

The run's frozen ``ExperimentalMaskingDiagnosisPolicy`` is the only source of regions, tested cells and rule minimums;
nothing here measures, diagnoses or decides. The band mapping is supplied by the composing driver from the DSP adapter's
own tables (``dist10_long_band_fft_bins``): this module holds no band table. Excluded bands are *not assessed*; that is
not a detected fault.

Binding: a coverage row of this rule needs the configured policy, and a configured policy needs exactly one matching row
per job. A missing or mismatched policy is a ``ValueError`` while the packet is built, so before any provider call.

ADR-060 (Proposed): an explicitly selected run also carries ``partial_report``, the identity of P1's partial completion
report, reconstructed by the driver from the run's stored analysis definitions. ``partial_completion_report`` then
groups the CURRENT partial observations per frozen direction, copies their recorded values with their aliases and checks
their consistency; it recomputes nothing and never sends reasons. Without the option, partial observations are refused.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.decision_exchange import canonical_json, sha256_text
from autonomous_mixing.core.records.diagnosis import DiagnosisCoverage, DiagnosisReport, ProblemFamily
from autonomous_mixing.core.records.identifiers import DiagnosisCoverageId, VersionRef
from autonomous_mixing.core.records.masking_diagnosis import (
    EXPERIMENTAL_DIAGNOSIS_METHOD_NAME,
    EXPERIMENTAL_DIAGNOSIS_METRICS,
    EXPERIMENTAL_HYPOTHESIS_METHOD_NAME,
    ExperimentalMaskingDiagnosisJob,
    ExperimentalMaskingDiagnosisPolicy,
    ExperimentalMaskingHypothesisPolicy,
)
from autonomous_mixing.core.records.masking_measurement import P1_PARTIAL_COMPLETION_REPORT, P1_PARTIAL_METRICS
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable

LIMITATIONS = (
    "uncalibrated_rule",
    "model_threshold_exceedance_not_proven_audible_masking",
    "one_direction_of_one_track_pair",
    "no_combination_of_maskers",
    "phase_and_cancellation_not_modelled",
    "no_listening_level",
    "tested_cells_exclude_low_energy_cells",
)


@dataclass(frozen=True)
class MaskingCoverageContext:
    """The frozen policy and the model's band mapping (adapter-local configuration, not a core record).

    ``bands[b]`` lists ``(first_bin, last_bin, weight)`` for model band ``b``: FFT bins and the weight their energy has
    in the band, as the model maps them.
    """

    policy: ExperimentalMaskingDiagnosisPolicy
    bands: tuple[tuple[tuple[int, int, float], ...], ...]
    fft_size: int
    partial_report: VersionRef | None = None  # ADR-060: set only for an explicitly selected partial reporting run

    def __post_init__(self) -> None:
        if not isinstance(self.policy, ExperimentalMaskingDiagnosisPolicy):
            raise ValueError("coverage context needs the frozen experimental diagnosis policy")
        if self.partial_report is not None and self.partial_report != P1_PARTIAL_COMPLETION_REPORT:
            raise ValueError("coverage context partial report must be p1.experimental.partial_completion@1 or None")
        if type(self.fft_size) is not int or self.fft_size < 2 or self.fft_size % 2:
            raise ValueError("coverage context fft_size must be a positive even integer")
        if not isinstance(self.bands, tuple) or not self.bands:
            raise ValueError("coverage context bands must be a nonempty tuple")
        for ranges in self.bands:
            if not isinstance(ranges, tuple) or not ranges:
                raise ValueError("every model band needs its FFT bins")
            for item in ranges:
                if not isinstance(item, tuple) or len(item) != 3:
                    raise ValueError("a band range is (first_bin, last_bin, weight)")
                first, last, weight = item
                if type(first) is not int or type(last) is not int or not 0 <= first <= last <= self.fft_size // 2:
                    raise ValueError("a band range must lie within the FFT bins")
                if type(weight) is not float or not 0.0 < weight <= 1.0:
                    raise ValueError("a band weight must lie in (0, 1]")
        for job in self.policy.jobs:
            if max(job.support.geometry.region.bands) >= len(self.bands):
                raise ValueError("the policy assesses a band the mapping does not describe")


@dataclass(frozen=True)
class HypothesisCoverageContext(MaskingCoverageContext):
    """Explicit opt-in to informational hypotheses; the frozen source policy validates the same band mapping."""

    policy: ExperimentalMaskingHypothesisPolicy

    def __post_init__(self) -> None:
        if not isinstance(self.policy, ExperimentalMaskingHypothesisPolicy):
            raise ValueError("hypothesis coverage needs its frozen hypothesis policy")
        MaskingCoverageContext(self.policy.source_policy, self.bands, self.fft_size, self.partial_report)


def mapping_sha256(context: MaskingCoverageContext) -> str:
    """SHA-256 of the band mapping the packet states (``bands`` and ``fft_size``)."""
    return sha256_text(canonical_json({"bands": context.bands, "fft_size": context.fft_size}))


def _is_rule(row: DiagnosisCoverage) -> bool:
    return row.method is not None and row.method.name in (
        EXPERIMENTAL_DIAGNOSIS_METHOD_NAME,
        EXPERIMENTAL_HYPOTHESIS_METHOD_NAME,
    )


def matched_jobs(
    report: DiagnosisReport, context: MaskingCoverageContext | None
) -> dict[DiagnosisCoverageId, ExperimentalMaskingDiagnosisJob]:
    """The policy job of every row of the experimental rule; ``ValueError`` unless rows and jobs match one to one."""
    if not isinstance(context, HypothesisCoverageContext) and any(
        row.method is not None and row.method.name == EXPERIMENTAL_HYPOTHESIS_METHOD_NAME for row in report.coverage
    ):
        raise ValueError("the offline hypothesis prototype is not enabled in provider packets")
    if context is None:
        if any(_is_rule(row) for row in report.coverage):
            raise ValueError("masking coverage needs the run's frozen diagnosis policy; none is configured")
        return {}
    if not isinstance(context, MaskingCoverageContext):
        raise ValueError("coverage must be a MaskingCoverageContext")
    source = context.policy.source_policy if isinstance(context, HypothesisCoverageContext) else context.policy
    remaining = {job.measurements[0].selector.scope: job for job in source.jobs}
    if len(remaining) != len(source.jobs):
        raise ValueError("masking coverage is ambiguous: two policy jobs share one scope")
    matched = {}
    for row in report.coverage:
        if row.family is not ProblemFamily.MASKING:
            if _is_rule(row):
                raise ValueError("a masking rule cannot cover another problem family")
            if row.method is not None and isinstance(context, HypothesisCoverageContext):
                # nothing but the frozen policy's method is validated here, so nothing else may become an action basis
                raise ValueError("a hypothesis run's diagnosis may report only its own method")
            continue
        if row.method != context.policy.method or row.scope not in remaining:
            raise ValueError("masking coverage does not match exactly one job of the frozen diagnosis policy")
        matched[row.coverage_id] = remaining.pop(row.scope)
    if remaining:
        raise ValueError("a job of the frozen diagnosis policy has no masking coverage")
    return matched


def assessment(job: ExperimentalMaskingDiagnosisJob, context: MaskingCoverageContext, track_alias) -> dict:
    """The public facts of one job: bands, tested cells, windows, rule minimums and fixed limitation codes."""
    source = context.policy.source_policy if isinstance(context, HypothesisCoverageContext) else context.policy
    geometry, cells, screen = job.support.geometry, job.support.cells, source.screening
    region = geometry.region.bands

    def bins(band):
        return [list(item) for item in context.bands[band]]

    document = {
        "direction": {"masker": track_alias(geometry.pair.masker), "target": track_alias(geometry.pair.target)},
        "configured_bands": [
            {"band": band, "fft_bins": bins(band), "tested_cells": sum(1 for _, b in cells if b == band)}
            for band in region
        ],
        "not_assessed_bands": [
            {
                "band": band,
                "fft_bins": bins(band),
                "reason": "not_supported_by_method" if band == 0 else "outside_configured_region",
            }
            for band in range(len(context.bands))
            if band not in region
        ],
        "frequency_mapping": {
            "fft_size": context.fft_size,
            "sample_rate_hz": geometry.sample_rate_hz,
            "bin_spacing_hz": geometry.sample_rate_hz / context.fft_size,
        },
        "cells": {"tested": len(cells), "in_configured_bands": geometry.call_count * len(region)},
        "windows": {"with_a_tested_cell": len({call for call, _ in cells}), "complete_in_scope": geometry.call_count},
        "rule": {
            "calibration": "uncalibrated",
            "candidate_requires_all": {
                "minimum_tested_cells": screen.minimum_cells,
                "minimum_robust_fraction": screen.minimum_robust_fraction,
                "minimum_consecutive_windows": screen.minimum_consecutive_calls,
            },
            "cell_screens": {
                "energy_above_noise_db": screen.energy_above_noise_db,
                "quiet_elevation_db": screen.quiet_elevation_db,
                "margin_deadband_db": screen.margin_deadband_db,
            },
        },
        "limitations": list(LIMITATIONS),
    }

    if isinstance(context, HypothesisCoverageContext):
        rule = document["rule"]
        requires = rule.pop("candidate_requires_all")
        del requires["minimum_robust_fraction"]
        rule["hypothesis_requires_all"] = requires
        rule["informational_screened_fraction_cutoff"] = screen.minimum_robust_fraction
        rule["meaning"] = "provisional interaction hypothesis, not an action basis; not proven audible masking"
    return document


# --- ADR-060: partial completion report (packet @8) ----------------------------------------------------------------------

PARTIAL_REPORT_USE = (
    "Supplemental descriptive report. It does not diagnose a fault or grant permission, but may inform exploratory "
    "judgement under the existing controls."
)
PARTIAL_REPORT_MEANING = {
    "denominator": (
        "every count and both fractions use N, the frozen tested cells of the run's initial state given by "
        "frozen_cells; never a new denominator or the number of currently valid cells"
    ),
    "unknown": (
        "an unknown cell is outside the current measurement domain (silent or low-energy target, invalid masker or "
        "undefined margin); unknown is neither safe nor zero"
    ),
    "range": (
        "every completion of the unknown cells has a robust count from known_robust_cells to "
        "maximum_possible_robust_cells, and the fraction range divides both by N; it is not confidence, probability, "
        "audibility or proven audible masking"
    ),
    "relation_to_diagnosis": (
        "a separate supplemental measurement of the same uncalibrated experimental classification: diagnosis "
        "coverage, candidates and the exact robust count, run length and other aggregates are unchanged and may remain "
        "unavailable; the diagnosis rule's minimums, including its robust-fraction minimum, are not applied to this range"
    ),
    "classification": (
        "complete: no unknown cell; partial: some cells unknown; uninformative: every cell unknown; no_support: the "
        "frozen support has no cell"
    ),
    "use": PARTIAL_REPORT_USE,
    "not_a_target": (
        "neither a decrease, an increase nor availability establishes a desired balance, direction or correction size"
    ),
}
_SUPPORT_METRIC = EXPERIMENTAL_DIAGNOSIS_METRICS[0][0]  # p1.experimental.support_cells@1: N
_COUNT_KEYS = ("valid_cells", "unknown_cells", "known_robust_cells", "maximum_possible_robust_cells")
_FRACTION_KEYS = ("robust_fraction_lower", "robust_fraction_upper")
_PARTIAL_KEYS = dict(zip((m for m, _ in P1_PARTIAL_METRICS), (*_COUNT_KEYS, *_FRACTION_KEYS), strict=True))


def _count(observation) -> int:
    result = observation.result
    if (
        not isinstance(result, MeasuredScalar)
        or result.unit != "cells"
        or not result.value >= 0
        or result.value != int(result.value)
    ):
        raise ValueError(f"partial completion counts must be nonnegative integer cells ({observation.metric.name})")
    return int(result.value)


def partial_completion_report(observations, context, *, track_alias, observation_alias, scope_document) -> dict | None:
    """The packet-@8 section from the CURRENT observations, or None when the context selects no report.

    Values are copied from the recorded observations with their exact aliases; nothing is recomputed. ``ValueError``
    (before any provider call) unless every frozen direction has exactly one consistent observation per metric, with
    nonnegative integer counts, N equal to the frozen cell count and fractions equal to k/N and (k+u)/N.
    """
    partial = {metric for metric, _ in P1_PARTIAL_METRICS}
    present = [o for o in observations if o.metric in partial]
    if context is None or context.partial_report is None:
        if present:
            raise ValueError("partial completion observations need the run's explicit partial reporting option")
        return None
    source = context.policy.source_policy if isinstance(context, HypothesisCoverageContext) else context.policy
    directions, used = [], set()
    for job in source.jobs:
        declared = job.measurements[0]
        scope = declared.selector.scope

        def one(metric):
            found = [o for o in observations if o.metric == metric and o.scope == scope]
            if len(found) != 1:
                raise ValueError(
                    f"partial completion report needs exactly one current {metric.name} observation per frozen direction"
                )
            (observation,) = found
            if (observation.analyzer, observation.analysis_spec) != (declared.analyzer, declared.analysis_spec):
                raise ValueError("a partial completion observation has another analyzer or specification")
            return observation

        support = one(_SUPPORT_METRIC)
        rows = {metric: one(metric) for metric in _PARTIAL_KEYS}
        used.update(o.observation_id for o in rows.values())
        n = _count(support)
        v, u, k, maximum = (_count(rows[m]) for m, _ in P1_PARTIAL_METRICS[:4])
        if n != job.support.cell_count:
            raise ValueError("partial completion report: N differs from the frozen cell count of its direction")
        if v + u != n or k > v or maximum != k + u:
            raise ValueError("partial completion counts are inconsistent (v + u = N, k <= v, maximum = k + u)")
        lower, upper = (rows[m].result for m, _ in P1_PARTIAL_METRICS[4:])
        if n == 0:
            consistent = isinstance(lower, Unavailable) and isinstance(upper, Unavailable)
        else:
            consistent = all(
                isinstance(r, MeasuredScalar) and r.unit == "fraction" and r.value == expected
                for r, expected in ((lower, k / n), (upper, (k + u) / n))
            )
        if not consistent:
            raise ValueError("partial completion fractions differ from k/N and (k+u)/N")

        def entry(observation):
            alias = observation_alias(observation)
            result = observation.result
            if isinstance(result, MeasuredScalar):
                return {"value": result.value, "evidence": alias}
            return {"unavailable": True, "evidence": alias}

        document = {
            "direction": {"masker": track_alias(scope.track_ids[0]), "target": track_alias(scope.track_ids[1])},
            "scope": scope_document(scope),
            "classification": "no_support" if n == 0 else "uninformative" if v == 0 else "complete" if u == 0
            else "partial",
            "frozen_cells": entry(support),
        }  # fmt: skip
        document.update((_PARTIAL_KEYS[m], entry(o)) for m, o in rows.items())
        directions.append(document)
    if any(o.observation_id not in used for o in present):
        raise ValueError("a partial completion observation lies outside every frozen direction")
    directions.sort(key=lambda d: (d["direction"]["masker"], d["direction"]["target"], d["scope"]["time_range"]))
    return {
        "method": [context.partial_report.name, context.partial_report.version],
        "meaning": PARTIAL_REPORT_MEANING,
        "directions": directions,
    }
