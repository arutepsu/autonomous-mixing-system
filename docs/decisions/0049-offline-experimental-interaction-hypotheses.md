# ADR-049 — Offline experimental interaction hypotheses (2026-11-30)

Status: Proposed; implementation uncommitted for review.

## Decision

Provide an explicit offline experimental policy wrapping the existing frozen masking diagnosis policy. Keep the default screened rule unchanged. After the same binding, scalar consistency, minimum-support and persistence checks, the prototype may emit a provisional interaction hypothesis without requiring the screened rule's robust-fraction cutoff. The original cutoff is reported informationally, not lowered or replaced.

Use a distinct method identity bound to the prepared digest. The policy record stores and validates this identity, so a stored policy is refused, never reinterpreted, by another rule version or plan. Coverage rows and candidates state that they are provisional, not a fault diagnosis and not proven audible masking. Reuse the existing descriptive measurements; add no confidence score, severity, gain direction or claim that a track is wrong. Hypotheses may occur on balanced material and may be rejected. The low-frequency coverage gap remains unresolved.

## Boundaries

Existing stored record fields, default policy, thresholds, admission, verification and recovery are unchanged. A new wrapper record is additive. There is no CLI selector, provider integration or live action in this increment.

**Provider integration is blocked.** Production run bindings reject this wrapper. A provider-bound run stops with `runtime_contract_failed` on its report, and every public request builder and the recorded-response parser refuse a report carrying its method, before any audit record or provider call.

**Custom coordinator wiring is not blocked.** The coordinator accepts any diagnosis source when a run has no provider binding, and the decision gate does not know the method: hypotheses carry `insufficient_evidence=False` (their explicit support and persistence predicates hold), so a proposal citing one can reach `ReadyForAdmission` and, subject to the unchanged admission and verification rules, be executed. No shipped driver or CLI command wires this. "Offline only" is therefore a configuration boundary here, not a capability restriction in the core. A test records this behavior; it is not a permission. Any such wiring needs a separate decision.

## Evidence and interpretation

`tests/unit/test_masking_hypothesis_prototype.py` covers opt-in dispatch, the default reports' literal wording, invalid and unavailable evidence, binding, stored method identity, identity reuse, serialization and the production barriers through their public entry points. A saved-record replay of three neutral HT02 development cases reproduces each original report exactly. The prototype emits one hypothesis in each case, including the balanced control. This demonstrates broader screening, not fault discrimination or perceptual improvement. Cases are related variants of one composition, not independent held-out songs. Provenance of the dataset-side comparisons: `hypothesis-prototype-v001` recorded hashes of four source files and its runner only, not of its inputs or outputs, and its runner did not check them. `hypothesis-prototype-v002` was regenerated with the stored method and corrected wording; its manifest records input, output, v001, runner and complete package-source hashes and the base commit, and inputs, v001 and sources were rehashed after the run. Both give the same method, status, evidence references and counts per case. v001 is kept unchanged; its policy files lack the stored method and no longer decode. The hashes identify files and do not authenticate the original exports.

## Next review

Review the meaning of these hypotheses and agent-facing rejection/no-change options before any provider integration. Evaluate balanced controls and both fault directions without tuning settings to these cases. No live run is authorized by this ADR.
