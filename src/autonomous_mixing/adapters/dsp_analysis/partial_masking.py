"""Partial completion of the experimental fixed-support classification (ADR-059, Proposed; P1 partial reporting).

Pure arithmetic over per-cell predicates and margins that ``directional_analysis`` already computed on the ORIGINAL
ordered frozen cells U (N = len(U)); no I/O, records or DSP kernel. Each cell is ``robust``, ``not_robust`` or
``unknown``. Unknown mirrors the current validity rule of ``directional_analysis._experimental_values``:

- target exactly silent, or target below the energy screen;
- invalid masker: ``(masker_low_energy and not (masker_silent and quiet_floor)) or (masker_silent and not
  quiet_floor)``, keeping the exactly-silent-masker-at-quiet-floor exception;
- nonfinite source data or an undefined/nonfinite margin.

``quiet_elevation_insufficient`` is deliberately not used: baseline selection and current validity differ in the
existing code. A valid cell is robust iff its margin is strictly greater than the deadband. The legacy minimum cell
count is not applied; partial counts stay descriptive below it.

Every binary completion of the unknown cells has a robust count in ``[known_robust, known_robust + unknown]``;
fractions divide by N, never by the valid count. These are combinatorial completions of an experimental statistic,
not confidence, probability, perceptual masking bounds or evidence of a better balance. N = 0 has no fraction.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

CELL_CLASSES = ("robust", "not_robust", "unknown")
UNKNOWN_PREDICATES = ("target_silent", "target_low_energy", "invalid_masker", "nonfinite")
_REQUIRED_FLAGS = ("masker_silent", "target_silent", "masker_low_energy", "target_low_energy", "quiet_floor",
                   "nonfinite")  # fmt: skip


@dataclass(frozen=True)
class PartialCompletion:
    """Adapter-local classification of one direction's frozen cells (counts are exact integers)."""

    cell_classes: tuple[str, ...]
    unknown_predicates: tuple[tuple[str, int], ...]  # overlapping per-predicate counts, descriptive only

    @property
    def cell_count(self) -> int:
        return len(self.cell_classes)

    @property
    def unknown(self) -> int:
        return self.cell_classes.count("unknown")

    @property
    def valid(self) -> int:
        return self.cell_count - self.unknown

    @property
    def known_robust(self) -> int:
        return self.cell_classes.count("robust")

    @property
    def maximum_possible_robust(self) -> int:
        return self.known_robust + self.unknown

    @property
    def fraction_lower(self) -> float | None:
        return self.known_robust / self.cell_count if self.cell_count else None

    @property
    def fraction_upper(self) -> float | None:
        return self.maximum_possible_robust / self.cell_count if self.cell_count else None


def classify_partial(flags: Mapping[str, np.ndarray], margins: np.ndarray, deadband: float) -> PartialCompletion:
    """Classify each frozen cell; malformed inputs are wiring errors (``ValueError``)."""
    margins = np.asarray(margins)
    if margins.ndim != 1 or margins.dtype != np.float64:
        raise ValueError("margins must be a one-dimensional float64 array over the frozen cells")
    if type(deadband) not in (int, float) or not math.isfinite(deadband):
        raise ValueError("deadband must be a finite real number")
    arrays = {}
    for key in _REQUIRED_FLAGS:
        if key not in flags:
            raise ValueError(f"missing cell flag {key!r}")
        value = np.asarray(flags[key])
        if value.dtype != np.bool_ or value.shape != margins.shape:
            raise ValueError(f"cell flag {key!r} must be a boolean array aligned with the margins")
        arrays[key] = value
    exact_quiet_masker = arrays["masker_silent"] & arrays["quiet_floor"]
    predicates = {
        "target_silent": arrays["target_silent"],
        "target_low_energy": arrays["target_low_energy"],
        "invalid_masker": (arrays["masker_low_energy"] & ~exact_quiet_masker)
        | (arrays["masker_silent"] & ~arrays["quiet_floor"]),
        "nonfinite": arrays["nonfinite"] | ~np.isfinite(margins),
    }
    unknown = np.zeros(margins.shape, dtype=bool)
    for value in predicates.values():
        unknown |= value
    with np.errstate(invalid="ignore"):
        robust = ~unknown & (margins > deadband)
    classes = tuple("unknown" if u else "robust" if r else "not_robust" for u, r in zip(unknown, robust, strict=True))
    return PartialCompletion(classes, tuple((k, int(np.count_nonzero(predicates[k]))) for k in UNKNOWN_PREDICATES))
