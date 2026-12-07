# Partial masking feedback — implementation brief for Claude

Date: 7 December 2026. Status: draft for review. Owner authorized writing this brief after the read-only design review. This document does not launch a run or authorize installation, dataset preparation, provider calls, MIDI or private reference access. Source baseline: d18e36d; check the actual tree before work. Other uncommitted documentation and the parallel thesis chapters belong to their authors.

## Purpose and scope

Expose useful partial experimental masking evidence when a few fixed-support cells leave the current measurement domain. Preserve the exact frozen denominator, all unknown cells and the legacy unavailable results. This is reporting, not a balance detector, perceptual validation, new target or extra action restriction. No general agent framework, extra agent, automatic reference target or prescribed gain amount.

The completed HT02 pair remains frozen and negative under recorded reference RMS: both final edits introduced about 1.5 dB error. Better availability does not make those decisions correct. The design is informed by that development case and needs later evaluation elsewhere. No retrospective replacement of its official observations, packets, decisions or scores.

Read first: the 7 December masking-feedback availability review, the partial diagnostic JSON under study evaluation/masking-availability-review-v001, ADR-057/058, and the source sections listed below. Do not read private references or case keys.

## P1 — measurements and persisted evidence first

Implement P1 first and leave it uncommitted for review. P2 is specified below to make the destination concrete, but do not mix it into P1.

### New identities, existing records

Add a separate report identity `p1.experimental.partial_completion@1` and this supplemental catalogue, using VersionRef/MeasuredScalar/Unavailable and existing Observation records:

| Metric name, all @1 | Unit | Meaning |
| --- | --- | --- |
| p1.experimental.partial.valid_support_cells | cells | v |
| p1.experimental.partial.unknown_support_cells | cells | u=N-v |
| p1.experimental.partial.known_robust_cells | cells | k among valid cells |
| p1.experimental.partial.maximum_possible_robust_cells | cells | k+u |
| p1.experimental.partial.robust_fraction_lower | fraction | k/N |
| p1.experimental.partial.robust_fraction_upper | fraction | (k+u)/N |

Use the existing p1.experimental.support_cells@1 for N. Do not duplicate its denominator under another meaning. Keep this catalogue separate from EXPERIMENTAL_DIAGNOSIS_METRICS, whose exact three entries and job record remain unchanged. Preserve all existing record fields/tags; no Situation, RunRequest, criteria, profile or provider-binding field is required for P1.

Suggested constant location: core/records/masking_measurement.py alongside the existing experimental vocabulary. A small adapter-local pure helper (for example adapters/dsp_analysis/partial_masking.py) owns the arithmetic. No DSP or provider dependency enters core records.

### Exact semantics

For the original ordered frozen cells U, N=len(U). Never select a candidate-specific replacement support or divide by the number currently valid.

Mirror the CURRENT validity semantics in directional_analysis._experimental_values:

- target-silent, target-low-energy, nonfinite source data, nonfinite/undefined margin, or invalid masker makes that cell unknown;
- invalid masker is `(masker_low_energy and not (masker_silent and quiet_floor)) or (masker_silent and not quiet_floor)`;
- preserve the existing exactly-silent-masker-at-quiet-floor exception; do not assume silence always means a zero exceedance;
- do not silently add quiet_elevation_insufficient as a new candidate-time predicate: baseline selection and current validity are deliberately different in the existing code;
- a valid cell is a known robust exceedance iff its margin is strictly greater than the existing margin_deadband_db; equality is non-exceedance.

Compute v, u, k and the six fields with the original N. Unknown is neither safe nor zero. Each completion of unknown binary classifications falls between k and k+u. These are combinatorial completions of an experimental statistic, not confidence, probability, physical/perceptual masking bounds or evidence of improved sound.

N=0: counts are zero, fractions Unavailable with an explicit no-support reason; never NaN/Infinity or 0/0. For N>0 and no valid cells: v=k=0, u=N, range [0,N]/[0,1], explicitly uninformative. N below the existing minimum can still have descriptive partial counts; that does not make legacy diagnosis eligible. Provenance/geometry/source-integrity failures retain existing unavailable/error handling rather than inventing a support count from untrusted input.

When u=0, the count range collapses to the exact count wherever the old aggregate is defined. The supplemental report never manufactures an exact longest run. Leave the existing run metric and diagnosis unchanged; persistence bounds are outside this increment.

### Analyzer and evidence integration

Register the new metrics in a SEPARATE supplemental mapping in directional_analysis.py and its unit/plan/dispatch checks. A direct AnalysisRequest must explicitly request them. Add definitions sharing the exact current ordered source requirements, pair, time interval, prepared support and analysis specification. Existing AnalysisRouter can route these to the same analyzer identity; do not add another engine.

Compute the partial values from the same clips, bands, margins and frozen cells already analyzed. Do not re-read/re-render audio or derive them by parsing an Unavailable.reason string. Keep the legacy result dictionary and unavailable branch unchanged in meaning.

Only requests selecting supplemental metrics produce the new partial evidence block and evidence schema 5. Existing schema-1–4 payloads and legacy-only requests keep their old layout/semantics; do not mutate saved evidence. Preserve the existing profile/channel-mapping and float64-ingress metadata in schema 5. The block names report method @1, original support/policy digests, exact cells, validity/unknown information and scalar results or sufficient derivation inputs. The prepared-plan digest identifies support/policy, while the NEW metric/report identities identify the additional algorithm; the old plan digest alone must not be presented as its identity.

Extend DirectionalMaskingAnalyzer.verify_evidence for the new version/metrics. Recompute the supplemental counts and ranges from persisted raw arrays/flags, bound to the exact manifest/current sources, and compare them to the new observations. At minimum validate complete flag geometry, cell mapping and the defined current-validity calculation; do not trust a serialized count range merely because its fields are present. Preserve old verifier behavior for old evidence. Existing legacy verification binds files, manifests, sources and observation identities; do not claim it independently recomputes every old scalar. This task does not expand into a general legacy-audit refactor.

No new runtime refusal about musical rationale or minimum coverage. Data/measurement consistency checks are the existing trust boundary of producing correct observations, not a new policy for what the model may choose.

### P1 file responsibility

Primary files: core/records/masking_measurement.py (constants only); new adapter-local partial helper; adapters/dsp_analysis/directional_analysis.py (catalogue/analysis/evidence version and verification); new focused unit tests; necessary architecture inventory updates with explanations. Keep core/records/masking_diagnosis.py and core/diagnosis/masking.py behavior unchanged. If a necessary file is missing from this list, explain the narrow dependency instead of broad cleanup.

Do not change source-mirror files, old study artifacts, device/protocol code or thesis chapters 05–08. Do not format the entire project. You are not alone in the tree; preserve others' edits.

### P1 tests first

Use synthetic bands/cells/audio and temporary stores, never real study audio in unit tests.

1. Fully valid support; mixed known/unknown; one unknown; all unknown; N=0; N below legacy minimum; exact deadband equality; quiet-floor silent-masker exception; silent target; low-energy target/masker; nonfinite/undefined margin; gapped call/band geometry.
2. Conservation v+u=N, 0<=k<=v, upper count k+u, fractions using ORIGINAL N. Exhaustively enumerate small ternary patterns and binary completions independently of the helper. This checks arithmetic, not perceptual validity.
3. All-valid new values agree with old count where defined. A mixed case keeps old robust/run Unavailable while partial metrics remain descriptive. Extra observations do not make a legacy candidate appear or alter its evidence selection.
4. Direct real-analyzer requests over synthetic WAVs with finite outputs and persisted schema-5 evidence; both cut and boost transformations, including an eligibility transition. No assumed universal gain-to-metric monotonicity.
5. Reopen persisted evidence; changed counts, denominator, unit, flags, cells, support/source hashes or method are caught for the relevant reason. Source/geometry failures are not disguised as partial numerical success. No provider/MIDI construction.
6. Before edits, capture representative legacy observation/evidence bytes and old record encodings with deterministic fixture IDs/time. They remain unchanged for legacy-only requests. Update inventories only for deliberate new names.

Show expected failing regressions before implementation and explain controls that already passed. Run affected suites plus architecture for P1. Use a few targeted deliberate faults for denominator, unknown-as-zero and evidence-recompute behavior; do not turn mutation testing into another subsystem. Return the diff, exact test result and any deviation for review, uncommitted.

## P2 — explicit owned-run activation and packet projection

After P1 review, wire the measurements into the existing owned runtime. No live call is part of P2.

### Explicit selection and durable meaning

Proposed run-file schema 6 inherits the schema-5 envelope and exact ExploratoryFeedbackCriteria, and requires one explicit key:

`masking_reporting: "partial_completion_v1"`

Schemas 1–5 preserve their exact meanings and refuse this new key. Tool config/profile/journal schemas and CLI options do not change. Both existing diagnosis modes can use the same supplemental observations; they do not change screened/hypothesis semantics. If supporting one mode exposes a genuine extra dependency, report it before silently restricting the contract.

A small driver-only setting/default and an optional library create keyword pass the selection into assembly. Add the six exact supplemental MeasurementDefinitions per configured frozen pair as analysis definitions, NOT diagnosis-job measurements and NOT criteria/targets. The existing factory already copies supplied diagnostic definitions into AnalysisSpec and RunRequest.analysis_definitions; use that path while leaving each ExperimentalMaskingDiagnosisJob at its original three entries.

The complete supplemental definition set is frozen in the existing RunRequest. Reopen derives the report selection from those definitions bound to the recorded plan/sources/units, not from a mutable run file. Do not add a provider-binding subtype, runtime-settings field or generic feature registry simply to store the same selection twice. Partial/mismatched definitions are configuration/evidence errors, not an invitation to default silently. An older request without the new family stays legacy. Resume must work after the source run file is removed or changed, as current owned runs do.

### Packet and public meaning

Use packet @8 ONLY for explicitly selected supplemental reporting. Preserve packet @6 for ordinary legacy runs and @7 for legacy bounded-feedback runs, including their complete request-byte pins. Prompt stays @7 and response schema @4. No response field or response option changes; dynamic evidence aliases include the actually supplied new observations.

A small adapter-local coverage-context option may carry `p1.experimental.partial_completion@1`, reconstructed at create/reopen from the stored definition set. This configures projection; it is not new mutable core state. Existing band-mapping hashes must still mean the band mapping, not be repurposed as reporting-mode hashes. Rebuild and parser binding use the same context.

In packet @8, group the current supplemental observations per exact ordered pair, interval and frozen support in a labelled partial-evidence section, with method identity and exact observation aliases. Include N, valid, unknown, known robust, maximum possible and fraction range from the recorded observations, never a new denominator or statistics recomputed from free-text limitations. Names, units, identities and current state must match; no stale/historical or cross-pair substitution.

Labels distinguish complete classification (u=0), partial classification, uninformative all-unknown, and unavailable provenance/no-support as appropriate, without changing the CORE diagnosis coverage status. A partially informative measurement does not make an incomplete diagnosis assessed. Explain that the old exact aggregate may remain unavailable, unknown is not safe, the range is not confidence/audibility, and neither decrease nor availability establishes a desired balance or correction. No new coverage cutoff or forced no-change/proposal behavior.

Do not apply the legacy 25% diagnosis cutoff to this range as a new rule. Existing diagnosis candidates, objective route, exploratory judgement, admission, budgets, no-op, verification and recovery stay unchanged. These observations can inform the already available exploratory judgement route; they are not a new automatic action basis or a guarantee of correct judgement.

### P2 files and tests

Expected files: drivers/daw_runtime.py, daw_commands.py, agent_runtime.py, decision_evidence.py; decision_agent/coverage.py, request.py, response.py; focused integration/configuration tests and architecture inventories. Prompt SYSTEM text, device/protocol/profiles and recovery are out of scope. Use existing runtime composition/evidence replay, not an additional wrapper agent.

Tests first: schema selection before external construction; default/old schemas and exact old request bytes; complete/new definition assembly with unchanged three-metric policy; packet8 counts/aliases/wording; changed-state fresh flags after real synthetic exports; old aggregate unavailable plus useful partial report; screened and hypothesis modes; no-op/no-change/abstention unchanged; guard rejection/recovery unchanged; durable close/reopen and evidence replay; tampered/incomplete/stale/cross-pair supplemental records; no provider/MIDI dispatch on invalid preparation. Scripted decisions demonstrate contract behavior only. Do not test that the model must cut, boost or reach a particular amount.

Pin packet8 examples before any later call; old experiments remain source-pinned and unmodified. Keep data labels/references out of requests. A future study uses new run files/IDs; do not relabel or replay the finished HT02 pair as a new success.

## Documentation and completion

Use a new Proposed ADR (next free number; do not overwrite ADR-058), index it, append the research log and this brief's outcome/deviations. Record that P1/P2 are engineering reporting changes, not scientific calibration. Do not claim a live provider accepted packet8 until a separately authorized call actually does.

After P2 is complete and targeted checks pass, run one clean isolated full suite with named failures retained, plus lint/format/diff checks. Do not routinely repeat the full suite for documentation-only follow-ups. No commit/push/install/live run unless requested. Current instruction for a Claude handoff is P1 ONLY, then review; this brief itself authorizes no implementation.

## Context already established

The read-only HT02 diagnostic has valid=3,593, unknown=92, k=639 on N=3,685, range 639–731. It is a useful diagnostic check outside unit fixtures, not a required outcome to tune production toward. The original aggregate remains Unavailable. Both model edits worsened recorded-reference RMS; partial reporting does not change that result or prove a better balance detector. The energy-reserve support alternative is not adopted, and no new step size/guard/threshold is introduced.

## P1 outcome and deviations — 7 December 2026

P1 is implemented and uncommitted for review, following the reviewed plan `2026-12-07-partial-masking-p1-implementation-plan.md` (D1–D6 approved) and recorded in ADR-059 (Proposed). P2 is not started.

**Deviations from this brief:**
1. `core/records/analysis.py` accepts evidence version "5". This is necessary for any schema-5 reference and was not in the P1 file list.
2. The experimental vocabulary actually lives in the adapter and in `masking_diagnosis.py`, not in `masking_measurement.py`. The new constants were still placed in `masking_measurement.py` so that P2 needs no edge between adapters.
3. The float64 verifier rule is now "version 4 or 5".
4. "Eligibility transition" is tested as a validity transition. Changes to call eligibility or sample geometry stay failures.
5. The evidence block names its overlapping predicate counts `unknown_predicates_overlapping`.
6. Verification recomputes flags, margins and the block from the stored arrays and the pinned noise/quiet references. That is internal consistency, not authenticity; no waveform is reanalysed.

**Results.** Final focused checks: 603 passed; consumer modules: 953 passed. Failing-first results, faults and compatibility pins are recorded in the research log entry of the same date.


## P2 outcome and deviations — 7 December 2026

P2 is implemented and uncommitted for review, following the reviewed P2 plan and recorded in ADR-060 (Proposed).

**Deviations from this brief and the plan:**
1. `decision_evidence.py` and `response.py` needed no change: the evidence source and parser already re-project with the coverage context, and the existing alias enumeration covers the report's aliases.
2. Legacy request compatibility is pinned structurally, not by exact bytes, because the create request carries root-dependent digests. The pin does not cover content hidden behind a digest.
3. `daw status` shows mismatched stored definitions as `{"mode": "unavailable", "problem": ...}` instead of raising; reopen still refuses them. (Superseded after review: the mode was first `null`, labelled "masking reporting None".)
4. The full-suite records are in `.superpowers/sdd/partial-masking-p2-review-v001/` (untracked), not `evaluation/`.
5. Superseded after review: `drivers/cli.py` help now names schemas 1 to 6; it previously said 1 to 4.

**Results.** New P2 tests 57 passed, 1 skipped (a shape the core RunRequest refuses); deliberate faults (a)–(e) caught; full suite 8695 passed, 5 skipped, source hashes unchanged. Details are in the research log entry of the same date. No live provider has accepted packet @8.

**Review follow-up (7 December 2026).** `create` now refuses a request whose stored partial definitions imply a selection other than the explicit option (factory-added definitions without `masking_reporting`), before any provider or MIDI transport. Regressions were added for that case, the `unavailable` label and the CLI help. See the research log entry of the same date.
