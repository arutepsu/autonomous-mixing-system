# Masking-feedback availability: design review

Date: 7 December 2026. Status: recommendation for review, not an approved replacement method or implementation. Read-only inspection of current source and frozen HT02 evidence; diagnostic arithmetic only. No production/source/test change, new provider/MIDI/audio operation or threshold adjustment.

## Finding

This is not a gain-permission failure. The completed feedback run had another attempt and decision available. Its legacy aggregate masking observations became unavailable because the analyzer requires every frozen-support cell to remain inside its declared energy domain. At baseline preparation, cells pass a screen including masker/target energy >=40 dB over the fixed PCM16 band-noise reference and the existing quiet-elevation predicates. Later _experimental_values treats any invalid masker cell, target silence/low energy or nonfinite evidence as making aggregate results unavailable. It keeps the original support count. The behavior matches code and is deliberate, not a lost render or packet bug.

After the real -1.4995 dB Bass cut, 92 of 3,685 fixed cells crossed the masker energy floor. All 92 are non-silent; target-low-energy/nonfinite counts are zero. The same support digest and cell list were retained. Thus 97.50% of cells remain classifiable under the existing predicates, but exact aggregate robust count/run are unavailable. A hard all-or-nothing aggregate loses useful partial information. Threshold numbers being operational and uncalibrated does not justify silently changing them after this outcome.

## Options

| Option | Benefit | Cost or limitation |
| --- | --- | --- |
| Retain aggregate unavailable, add valid/unknown counts only | Smallest explanatory improvement; no changed statistic | Explains why feedback failed but supplies no aggregate range |
| Partial-evidence count range on the original denominator — recommended prototype | Preserves known cell information and exposes uncertainty without dropping cells or adding a minimum-coverage cutoff | A new explicitly partial statistic, not the old exact aggregate or an audible-masking confidence interval |
| Report k / currently-valid cells | Easy to compute | Denominator changes with the intervention; can create misleading before/after fraction comparisons; not recommended as a replacement |
| Preselect cells with energy reserve for the full permitted cut | Keeps one fixed support more resistant to expected gain changes | Reduces initial coverage, changes support/rule meaning, and relies on transformation assumptions; not a native guarantee |
| Lower the energy floor or bypass the screen | Makes this example available | Changes domain assumptions to accommodate this result; not justified here |

## Recommended partial reporting

Keep the original ordered support U and N=|U| fixed for the trajectory. Classify each cell under the existing, explicitly specified validity predicates as known exceedance, known non-exceedance or unknown. Unknown does not mean safe, absent masking or zero. Do not select a new denominator after seeing the candidate.

For k known robust exceedances and u unknown cells, report k, u, valid_count, N and the completion range [k, k+u], or [k/N, (k+u)/N] in fraction units. Every binary assignment to the unknown cells lies in this combinatorial range. It is not a probability, confidence interval, perceptual bound or calibrated error guarantee. The interval describes completions of an experimental classification; it does not assert that out-of-domain cells are scientifically valid to classify.

On the stored HT02 evidence, N=3,685, valid=3,593, unknown=92 and k=639: range 639–731, or 17.34%–19.84%. The initial exact value was 735/3,685=19.95%. All 735 initial exceedances also lie in the later valid subset. These are post-run development diagnostics under a proposed reporting interpretation; the official recorded candidate aggregate remains unavailable. Do not replace its stored outcome or promote a new diagnosis from these bounds.

The range would show a decline in this experimental statistic even though the same cut introduced roughly 1.5 dB of reference-level error. This reinforces that lowering a masker-related proxy does not establish a correct balance or improved sound. Availability reporting alone will not solve the unnecessary initial intervention in this unchanged case.

For a first prototype, leave the old longest-run observation unavailable where appropriate; do not manufacture an exact persistence value. A separately specified lower/upper run-length calculation can follow if needed. No new coverage-percentage threshold is required to emit the partial report: a wide range honestly communicates weak information. If no cells can be classified, [0,N] is uninformative, not evidence to act. Geometry/provenance/source errors still follow existing unavailable handling rather than inventing a partial dataset.

## Keep diagnosis and execution semantics separate

Keep the legacy exact aggregates and screened rule unchanged under their old method identity, including unavailable results. The partial observations are additional, explicitly labelled experimental evidence for the existing exploratory judgement route; they do not supply a diagnosed problem, approve an objective or trigger an automatic action. Do not compare the lower/upper range to the old 25% cutoff and silently turn it into a new detector. No new admission, gain, budget, recovery, explanation-rejection or model-obligation rule. No instruction to cut farther, reach 3 dB or always use available writes.

Coverage limitations remain: band 0 is excluded from tested cells, band mapping is weighted/noncontiguous, masking is one-directional/uncalibrated, and no balance norm or perceptual validation is added. Preserve no_change, abstention and an admitted exact no-op as normal choices.

A future implementation brief must map this into real observations, prepared-plan/metric registries, evidence reconstruction and packet projection. Do not parse free-text unavailable reasons as data or quietly inject current evidence through a frozen static context. Any new method/report/packet identity must be explicit, and old runs stay replayable under their original contract. This review does not claim that the new output fits the current three-metric diagnosis-job contract without changes. Reuse existing Observation machinery if appropriate; do not build a general agent framework or change Situation solely for convenience.

## Why the energy-reserve alternative is not the first choice

Under ideal gain-only energy scaling, the stored baseline would retain 3,596 cells with >=1.5 dB reserve and 3,386 with >=3 dB reserve above the current floor. The native -1.4995 dB export actually retained 3,593. Even this small discrepancy shows why the gain-scaling preview must not be presented as a guarantee for native processing/quantization. A stricter preselected support also changes the screened fraction's meaning despite leaving its numeric cutoff unchanged. It would need a new method and independent evaluation, not a hidden default adjustment.

## Checks and boundaries of evidence

Diagnostic code used stored finite margins and validity flags on the exact frozen cell sequence; no audio reanalysis or support search. For the proposed count formula, exhaustive synthetic checks covered 1,092 ternary cell patterns and 5,460 binary completions for lengths 1–6. This checks arithmetic only, not the energy criterion, masking model, perceptual relevance, model behavior or integration.

Before implementation, specify cell validity and exact fields, including silent-masker exception, nonfinite handling, no valid cells and no geometric support. Tests should pin identical support/denominator, exact fully-valid reduction, conservative completion bounds, explicit unknown counts, unchanged legacy aggregates/diagnosis, current-state provenance, response replay and no new automatic action. Synthetic tests must include both gain directions and no-change cases. Freeze the proposed design before testing fresh cases; HT02 remains development material and must not validate the change designed from it.

## Recommended next increment

Approve the partial-reporting principle, then write one small implementation brief with concrete record/metric/packet changes and tests. Start offline and preserve this completed negative pair. Do not rerun it to replace its result, add more controls as a substitute for decision evaluation, or claim that availability reporting creates a balance detector. No implementation or live operation is authorized by this review.

Sources: masking_preparation.py (_screen_cells, experimental_cell_flags, _at_least_db_above), directional_analysis.py (_experimental_values), masking_measurement.py (ExperimentalMaskingPolicy), and evaluation/masking-availability-review-v001/diagnostics.json with the two frozen evidence hashes.
