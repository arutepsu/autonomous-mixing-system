# ADR-059 — Partial masking completion report (P1 measurements and evidence)

Date: 7 December 2026. Status: Proposed. P1 is implemented and its focused checks pass. The work is uncommitted and awaits review. There was no provider call, MIDI, rendering, installation, study-audio preparation or live trial.

## Context

Under the current validity rule, a single invalid frozen experimental support cell makes every legacy experimental aggregate unavailable. That includes the robust-exceedance count used by diagnosis. The HT02 post-run review found this case: 92 of 3,685 cells left the energy screen after a cut, so the decision component saw no masking comparison at all, although 3,593 cells were still classifiable. The availability review (`docs/superpowers/plans/2026-12-07-masking-feedback-availability-review.md`) recommended an explicitly new partial-reporting measurement. The legacy exact aggregates and diagnosis stay unchanged. The implementation brief (`2026-12-07-partial-masking-feedback-implementation-brief.md`) and the reviewed P1 plan (`2026-12-07-partial-masking-p1-implementation-plan.md`, decisions D1–D6 approved) specify it.

## Decision

1. **New identities.** `core.records.masking_measurement` gains constants only:
   - the report identity `P1_PARTIAL_COMPLETION_REPORT = p1.experimental.partial_completion@1`;
   - `P1_PARTIAL_METRICS`, six `p1.experimental.partial.*@1` metrics: valid, unknown, known-robust and maximum-possible-robust support cells (unit `cells`), plus `robust_fraction_lower` and `robust_fraction_upper` (unit `fraction`).

   N stays `p1.experimental.support_cells@1`. The catalogue is separate from `EXPERIMENTAL_METRICS` and from the three-entry `EXPERIMENTAL_DIAGNOSIS_METRICS`. No record type or field is added.
2. **Semantics.** The adapter-local pure helper `adapters.dsp_analysis.partial_masking` classifies each cell of the ORIGINAL ordered frozen support as robust, not robust or unknown.
   - A cell is unknown under the current validity rule of `_experimental_values`: target silent or below the energy screen, an invalid masker (keeping the exactly-silent-masker-at-quiet-floor exception), nonfinite source data, or an undefined margin.
   - `quiet_elevation_insufficient` is deliberately not used.
   - A valid cell is robust iff its margin is strictly greater than the existing deadband.
   - Fractions divide by N, never by the valid count. When N = 0 the counts are zero and the fractions are `Unavailable`.
   - The legacy minimum cell count is not applied.
   - The values are combinatorial completions of an experimental classification, not confidence, probability, audibility or a balance target.
3. **Analyzer.** `DirectionalMaskingAnalyzer` accepts the six metrics only when they are requested explicitly and only with an experimental policy. It computes them from the same clips, flags, margins and frozen cells as the legacy experimental values. It does not parse `Unavailable` reasons and does not re-read audio. Legacy dispatch, values and unavailable reasons are unchanged. The analyzer identity stays `p1_directional_analyzer@1`; the new metric and report identities name the added algorithm.
4. **Evidence schema 5, chosen per evidence group.**
   - A content-addressed group backing at least one partial observation is written as the full schema-3 payload (PCM) or schema-4 payload (float64 profile), with `schema_version` 5 and a `partial` block.
   - The block holds the report identity, support and policy digests, N, `cell_class` aligned with `experimental.cells`, overlapping per-predicate unknown counts (`unknown_predicates_overlapping`, descriptive only), the four counts and both fractions (`null` when N = 0).
   - Groups without partial metrics keep versions 1–4 and their bytes. `AnalysisEvidenceReference` accepts version `"5"`. That one-value change in `core.records.analysis` was not in the brief's file list but is necessary.
5. **Verification.** For schema 5 only, `verify_evidence` recomputes the following from the stored masker threshold, masker and target energy, nonzero-sample counts, the pinned noise reference and the pinned quiet floor:
   - the current flags at the frozen cells;
   - the full margin grid;
   - the classification and the block.

   It compares them with the stored flags, `margin_db`, `partial` block and every partial observation's value and unit.
   - It refuses a partial observation backed by evidence below version 5, a `partial` block in evidence below version 5, and version-5 evidence without a block or without an experimental policy.
   - The float64 rule becomes "version 4 or 5".
   - This verifies internal consistency, not authenticity. A coordinated rewrite of the stored arrays, flags, block and observations is not detectable, and neither is an edit that crosses no threshold. No waveform is reanalysed. Legacy verification is not extended.

## Consequences

- Legacy-only requests produce byte-identical evidence, observations and record encodings. These are pinned against the pre-change tree for schema 3 (PCM experimental), schema 4 (float64 experimental) and schema 1 (raw).
- Diagnosis is unchanged: extra observations with the new identities neither satisfy nor disambiguate its three bindings.
- R5A replay (`drivers/decision_evidence.py`) inherits schema-5 verification without edits.
- Nothing wires the metrics into a run file, runtime, packet or prompt. P2 (run-file schema 6, packet @8) needs its own review and its own record.
- No action restriction, threshold, guard, calibration or support change is added. Existing thresholds remain uncalibrated engineering configuration.
- Better availability does not validate any decision: the HT02 cut still increased recorded-reference level error.

## Alternatives considered

The availability review compared four alternatives:
- counts-only disclosure;
- a denominator that changes per candidate;
- energy-reserve support selection;
- energy-floor relaxation.

All four were rejected or deferred for P1. A private helper inside `directional_analysis.py` was rejected (D1): the exhaustive arithmetic test should not depend on analyzer imports. Choosing schema 5 per request (D2) would have changed files that back no partial observation.
