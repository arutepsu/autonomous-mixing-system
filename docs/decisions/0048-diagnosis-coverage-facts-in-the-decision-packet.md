# ADR-048 — Diagnosis coverage facts in the decision packet (2026-11-30)

- **Status:** Proposed. Increment 1 implemented with tests written first, uncommitted for owner review. No provider call, MIDI device, live run or threshold change.
- **Source:** owner approval of 2026-11-30 with three clarifications: describe the actual model mapping without a second band table; bind the facts to the frozen diagnosis policy by configuring existing adapters and refuse a missing or mismatched policy before a provider call; keep coverage separate from diagnosis and label the minimums uncalibrated.
- **Relation:** extends [ADR-045](0045-decision-interface-v2-and-diagnosis-required-proposals.md) and [ADR-046](0046-objective-driven-proposals.md) (interface v3 to v4) without editing them.

## Context

The packet sent a masking coverage row with the status `assessed` and nothing about what was assessed. Coverage explanations are withheld, and the rule's limitations were sent only with a candidate. In HT01 trial 003 the rule tested 1931 cells in bands 1 to 9 of a configured region of bands 1 to 20; band 0 is never assessed. The agent could not tell this from an all-clear.

## Decision

1. **Facts.** Each row of the experimental masking rule carries an `assessment`: direction; configured bands with their FFT bins and tested cells; bands not assessed with a reason code; tested cells and windows; the rule's minimums and screens, labelled uncalibrated; and fixed limitation codes. Other rows carry `null`.
2. **Source of truth.** Regions, cells, windows and minimums come from the run's frozen `ExperimentalMaskingDiagnosisPolicy`. Nothing is measured again.
3. **Band description.** `dist10_long_band_fft_bins` (in `masking_preparation`, because the `bands` kernel may import no project module) derives each model band's `(first_bin, last_bin, weight)` ranges from the existing mapping tables. Band 0 is bins 0 to 3, bin 4 with weight 0.056, and bins 465 to 512. The packet gives the FFT size and bin spacing, never a frequency range per band: ranges are weighted, shared and not always contiguous, and a bin is a line of a spectral window. The glossary also states that thresholds include spreading between partitions, so masker energy in a band that is not assessed can affect configured bands.
4. **Configuration, not ports.** `DawAgentRuntime` builds one `MaskingCoverageContext` and gives it to the existing Claude adapter and evidence source. Core ports, `Situation` and stored record types are unchanged.
5. **Refusal.** Rows of the rule and policy jobs must match one to one by method and ordered scope. A missing or mismatched policy is a `ValueError` while the request is built, so the run stops with `runtime_contract_failed` before any provider call. The evidence source accepts only a context holding exactly the run binding's policy, and rebuilds the recorded request with it; the parser requires the same context.
6. **Not a diagnosis.** Excluded means not assessed: neither a detected fault nor an all-clear. A value close to a minimum is not partial evidence. Coverage is not a proposal basis and adds no citable alias. Candidates, `decision_options`, admission and the response schema are unchanged.
7. **Versions.** Packet and prompt are `@4`; the response schema stays `@3`. Runs recorded under v1 to v3 stay readable and cannot be continued by this code.

## Consequences

- The agent can judge how limited an assessment was. How a model uses this is unknown and needs separately authorized calls: it may abstain more, or still misuse a value close to a minimum.
- A provider-bound run without the policy context, or with a diagnosis that does not match it, cannot reach the provider.
- The rule itself is unchanged. The low-band gap is disclosed, not closed.

## Evidence

`tests/unit/test_decision_coverage.py` on synthetic fixtures and labelled provider doubles. A projection of trial 003's recorded situation, from a copy, gave a 24.5 kB request (20.1 kB in v3; limit 262 kB), differed only in `schema`, `semantics` and `diagnosis`, and had the same response schema. It also showed that bands 10 to 20 had been listed as assessed with zero tested cells; the field was renamed `configured_bands` and the glossary states that such a band was not assessed. R5A provenance fixtures that run the real rule against a frozen policy failed under the new refusal until they configured the context as the runtime does. Five source mutations in a throwaway copy each made a test fail.

## Open questions

- Whether the provider accepts the larger packet, and how models respond to it.
- Energy shares inside and outside the assessed region (Increment 2) are not implemented or approved. Earlier shares reported in planning used all windows and the model's unweighted energies; the owner has not recomputed them independently.
