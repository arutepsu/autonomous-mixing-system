# Targeted research-gap findings: P1 support and HT04 verification

14 December 2026. Owner-directed analysis of existing development evidence. No new DSP run, model call, held-out reference, audio generation or threshold tuning. The approved WP0â€“WP5 mapping is recorded in the existing context implementation note; this report covers the research questions added by the next owner decision.

## 1. P1: what the 198 rows actually show

Sources: `p1-current-policy-pilot-results.md`, `p1-minimum-qualification-proposal.md`, `p1-independent-reference-results.md`, `p1-small-numerical-controls-results.md`, `ht01-p1-descriptive-measurements.md`, ADR-059/060 and the existing method/front-end contracts. Existing numerical artifacts: `C:/uni/Bachelor-Thesis/test/p1-policy-pilot/` and `p1-small-numerical-controls/`. No independent C/Python capture was rerun.

The frozen candidate requires both source band energies at least 40 dB above its diagnostic noise reference, quiet elevation at least 0.02 dB, robust margin strictly greater than 0.02 dB, at least 100 initial cells, at least 25% robust cells and four consecutive calls. These remain experimental engineering choices, not calibrated audibility or musical thresholds.

The additional read-only calculation verifies all 338 numerical-file pins, reproduces every saved support cell and exclusion count and matches all 198 saved outside-regime counts. It writes only a new `p1-policy-pilot/predicate-analysis-20261214-v001/` folder. This is arithmetic on stored grids, not another signal experiment. Tables preserve all bands, cases, directions and source hashes.

| Quantity | Recomputed value |
|---|---:|
| Distinct initial support rows | 94 |
| Geometric cells across initial rows | 18,800 |
| Retained initial cells | 2,564 |
| Union of excluded cells | 16,236 (86.36%) |
| Initial support sizes | 28 Ã— 0; 2 Ã— 2; 64 Ã— 40 |
| Initial rows reaching 100 | 0 |
| Case-direction rows | 198 |
| Case rows inheriting empty support | 124 |

The 198 rows are not 198 independently prepared supports. Variants inherit nominal support. The original 6,912-sample inputs last about 0.157 s and provide only ten eligible calls Ã— 20 bands = 200 geometric cells per direction. Screening may retain very few bands even with no silence. A minimum of 100 then demands half this short control's entire geometric grid.

### Predicate exclusions and dependencies

Counts below overlap. They must not be added as independent exclusions.

| Predicate | Excluded cells | Excluded by this predicate alone |
|---|---:|---:|
| Masker window exactly silent | 80 | 0 |
| Target window exactly silent | 80 | 0 |
| Masker band energy below diagnostic regime | 15,377 | 842 |
| Target band energy below diagnostic regime | 15,377 | 807 |
| Insufficient model elevation over quiet | 260 | 4 |

There are 14,247 cells failing exactly the two energy predicates and nothing else. Additional combinations are retained in the JSON as five-bit predicate patterns and pairwise intersections. The two energy predicates intersect in 14,522 cells. All 160 silence exclusions are already covered by an energy exclusion; silence is not the independent principal bottleneck. Only four cells fail quiet elevation alone. The union of the two energy exclusions is 16,232 cells; adding all other predicates excludes just four further cells.

As explanatory arithmetic only, ignoring both energy predicates while retaining silence and quiet-elevation predicates would leave 18,460 cells; all 94 initial rows would then exceed the unchanged 100-cell floor. This is **not** an approved alternative policy, an invitation to drop the screens or qualified evidence. It isolates the screening mechanism responsible for the loss.

### Direction, frequency and case distribution

Every existing control uses its original full supported region, model bands 1–20. The CSV resolves each original model band separately (not the third-octave grid); no new region/window search was performed. The JSON retains each baseline/case, category, direction and exact source hashes.

- Aâ†’B: 47 initial rows, 1,280 retained cells. Bâ†’A: 47 rows, 1,284 cells.
- Bands 4â€“7 contain 2,560 retained initial cells; bands 9â€“10 contain the remaining four. Other supported bands retain none.
- Boundary-search rows: 68 case-direction rows, 64 with 40 cells and four empty. They contribute 2,560 known current cells, including 1,104 robust cells.
- Internal sensitivity/zero controls: 130 case-direction rows, 120 empty and ten with two cells. They contribute 20 known cells, all robust under this numerical rule.
- Across the inherited frozen supports of all 198 rows: 2,580 known cells, zero unknown/outside-regime cells and 1,124 known robust cells. Counts reuse dependent nominal/support evidence and are not an effective sample size.

The zero unknown count applies **only to retained frozen cells**. Excluded geometric cells are not thereby known, safe or non-masking. The partial-completion interpretation is an explanatory reconstruction of the later ADR-059 classification, not a rewrite of the historical metrics or an assertion that that pilot emitted partial observations.

Every row is blocked by the support-sufficiency floor. The principal reason the support is small is the energy-domain screen on narrow, very short controls. Lowering the 100-cell floor would not establish validity: 120 internal-sensitivity rows have no retained cells at all, and the dense boundary rows have no nominal perturbation comparison by construction. No retained sensitivity events therefore does not demonstrate a generally stable useful domain.

### What is numerical, and what is still scientific

Numerical conclusions: exact predicate counts/dependencies; geometry; stored margins; frozen-support membership; invariance on retained cells; reproduction under the declared rounding and reference implementation. The original fixture maximum (0.005552 dB) was extended by the already completed independent selected-control capture to 0.006586305084 dB on 4,000 supported selected cells, with no C/Python sign disagreement. Both implementations reproduce the approximately 19 dB weak-band input sensitivity. These independent comparisons are complete and were not repeated here; neither maximum is a universal bound or a selected deadband.

Not established: which overlapping signal energy is audible, which cells predict an unwanted interaction, whether a given change is musically preferable, a useful domain for native stereo music, or calibrated support/deadband/decision thresholds. HT01's existing 47,380-cell raw grids show substantial target silence and quiet-floor dominance; a raw median/positive fraction is not a runtime mixing score.

## 2. Smallest remaining provider-free investigation

No additional experiment is needed to explain the 198-row failure: the stored evidence is sufficient. It is insufficient to establish a practically useful qualified musical domain.

Proposed next **development-only** check, specified before execution and not executed here:

- Input: one prospectively selected, already public, non-reference development pair with supported P1 ingress. Selection by existing neutral order and technical eligibility, never by the reference result. Keep its full clip and declared frequency region; no favorable-window search.
- H1: the unchanged screen yields at least its existing 100 cells on this longer real input in a stated direction. Failure is a valid result, not a reason to loosen the screen.
- H2: retained support and robust labels remain stable under the already defined deterministic Â±0.5-count pre-rounding controls, with both directions and source perturbations recorded. Existing perturbation/quantization procedures are reused, not replaced by a new DSP algorithm.
- Variables: source perturbed, perturbation sign and direction; one original nominal, fixed settings, fixed initial cells. Do not select thresholds after observing results.
- Engineering acceptance: source hashes and full predictor histories verified; all predicates, joint exclusions, fixed-support availability and margin/robust changes reported; no hidden reference, provider or music-quality verdict. Use the existing frozen numerical allowances only within their declared experimental status.
- Interpretation: sufficient support with stability on this one input is a bounded empirical domain result, not qualified audible masking. A claim of perceptual masking still needs an independently justified method/assessment.

If the existing public development pair does not support the ingress contract, report that exact limitation before choosing whether a justified stereo method is needed. Do not silently fold native stereo to mono, repeat a short tone to force 100 cells, or manufacture a positive case.

## 3. HT04: why verification retained the edits

Read all 30 frozen `runs/*/request.json` files and the existing results. All 30 use `ExploratoryFeedbackCriteria` with **zero targets, zero improvements and one numeric guard: full-mix sample peak â‰¤ âˆ’1 dBFS**. Structural/integrity, allowed-track, bounded-parameter, state-preservation and fresh-render checks supplement that guard. They establish technical retention, not spectral repair.

The frozen outcome is preserved: 22/24 injected runs finish farther from the reference; all six unchanged controls introduce reference distance. There are 59 candidate renders, 79 proposals, no explicit model no-change/abstention, and all 30 final states retain technically accepted edits. Fourteen repeat-setting terminations are not 14 deliberate model abstentions. No recovery was needed because no configured guard rejected a candidate.

This is not a contradiction in the verifier: the experiment had no criterion requiring reduced spectral fault, restored reference distance, preserved colour or avoidance of an unnecessary edit. The private reference-distance endpoint was research-only and could not trigger runtime rollback. A change can remain below âˆ’1 dBFS while changing timbre or balance substantially. Reference departure is not proof of perceptual degradation.

### Minimal reference-independent verification proposal

For a problem-specific correction run, predeclare: (1) public symptom and scope; (2) qualified/explicitly experimental metric applicability; (3) target region and minimum meaningful improvement calibrated on separate development examples; (4) preservation guards on relevant target/non-target/mix properties; (5) fixed measurement support and availability rules. Reanalyse after each edit. Unknown applicability or unavailable required evidence cannot become success; reject/restore or abstain as configured. If no target is configured, keep the outcome `technically_retained_exploration`, never `problem_solved`.

Do not derive the target from the final case's reference, use a flat spectrum as the musical optimum, or pick a threshold that retrospectively rejects precisely HT04's bad outcomes. This proposal prevents unsupported success claims and allows calibrated harmful-change checks; it cannot guarantee perceptual improvement. Unnecessary-edit detection must be assessed on unchanged controls independently, not inferred from a controller's rationale.

## 4. Smallest P2 and P3 cases, and actual readiness

### P2

Existing contracts: `2026-12-11-p2-resonance-case-contract.md`, complaint inventory and HT04 complaint review. No reviewed case documents a complete local unwanted-resonance complaint, target track and region. Bass/Pluck permission and a model-selected peak are not diagnoses. The existing contract selects the first neutral HT04 candidate prospectively, not the case with the largest known injection or best outcome.

Smallest defensible route: a **bounded broad spectral-buildup task** on that existing public development material, once an independently declared public unwanted region and preservation goal exist. Reuse band energy/contrast/persistence descriptions and the single bell. Establish a separate development target and guards before an action. Do not describe third-octave contrast as narrow-resonance estimation. Alternative: explicitly labelled technical known-EQ task; the evaluator keeps the injection parameters and inverse correction private. The reference-derived known-filter study remains technical evidence, not autonomous resonance discovery.

No ready active musical P2 case is established by the current complaint records. The next step is a small case contract, not a general detector or another dataset.

### P3

Existing A6/A7 contracts and MB1 code already define native-channel correlation, orthonormal M/S, mono power loss and bandwise ratios. No inspected record establishes a specific unwanted polarity/mono-loss event on an existing public development case. No P3 corrective action exists yet.

Smallest candidate is a **specific documented mono-compatibility fault**, with one declared stem/channel relationship and an independently defined preservation goal. First use existing native stereo measurements to establish its public symptom. A bounded polarity operation is only appropriate if a concrete polarity reversal is supported; an arbitrary width reduction is not an acceptable substitute. If existing material has no documented such problem, keep case status pending and state the missing evidence. Do not create a new injected dataset or assume negative correlation means an error.

P2/P3 case-definition work can proceed independently of P1 qualification. Their targets, appropriate action and guard criteria remain research decisions; no thresholds/tools are implemented in this investigation.

## 5. Placement in the existing thesis

| Chapter | Required update |
|---|---|
| 1 â€” Introduction | Latest proposal/RQ and retained P1/P2/P3/FL scope; plural title does not mean multiple agents |
| 2 â€” Background | Numerical reproduction versus audibility; existing method limitations, no repeated general survey |
| 3 â€” Requirements/design | Approved WP mapping, optional context, controller-owned diagnosis and public/evaluator boundary |
| 4 â€” Architecture | Same coordinator/ports; typed context, assessment provenance and fixed processing-control tap |
| 5 â€” Implementation | Actual WP capabilities/identities and supported versus native/offline operations |
| 6 â€” Methodology | Predicate accounting, independent calibration, composition-level splits and reference-free runtime targets |
| 7 â€” Results | Preserve zero qualified pilot cases, negative HT04 result and completed technical RMS comparison; add predicate table |
| 8 â€” Discussion | Why safe retention did not imply target improvement; scope/domain limits and missing P2/P3 evidence |
| 9 â€” Conclusion | Separate software verification, numerical reproduction, technical controllability and musical effectiveness |

This report identifies the changes; it does not overwrite concurrent manuscript edits. No general musical-improvement claim is introduced.
