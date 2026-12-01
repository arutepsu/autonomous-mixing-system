"""What the experimental masking rule assessed, as public facts for the decision packet (ADR-048, Proposed).

The run's frozen ``ExperimentalMaskingDiagnosisPolicy`` is the only source of regions, tested cells and rule minimums;
nothing here measures, diagnoses or decides. The band mapping is supplied by the composing driver from the DSP adapter's
own tables (``dist10_long_band_fft_bins``): this module holds no band table. Excluded bands are *not assessed*; that is
not a detected fault.

Binding: a coverage row of this rule needs the configured policy, and a configured policy needs exactly one matching row
per job. A missing or mismatched policy is a ``ValueError`` while the packet is built, so before any provider call.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.decision_exchange import canonical_json, sha256_text
from autonomous_mixing.core.records.diagnosis import DiagnosisCoverage, DiagnosisReport, ProblemFamily
from autonomous_mixing.core.records.identifiers import DiagnosisCoverageId
from autonomous_mixing.core.records.masking_diagnosis import (
    EXPERIMENTAL_DIAGNOSIS_METHOD_NAME,
    EXPERIMENTAL_HYPOTHESIS_METHOD_NAME,
    ExperimentalMaskingDiagnosisJob,
    ExperimentalMaskingDiagnosisPolicy,
    ExperimentalMaskingHypothesisPolicy,
)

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

    def __post_init__(self) -> None:
        if not isinstance(self.policy, ExperimentalMaskingDiagnosisPolicy):
            raise ValueError("coverage context needs the frozen experimental diagnosis policy")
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
        MaskingCoverageContext(self.policy.source_policy, self.bands, self.fft_size)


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
