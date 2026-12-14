# ADR-075: Public musical context and shared offline tool selection

Date: 14 December 2026. Status: Proposed; implemented, pending independent review.

## Context

The context-sensitive tool-choice design of 13 December requires musical intent to affect the decision without silently changing authority. Separate gain/EQ and dynamics interfaces prevent the model from choosing between those tools in one run. A deterministic musical comparator also needs the same measured/rendered/verified path rather than a second processing system.

## Decision

- Extend the existing offline composition. A stored processing specification declaring both bell EQ and ducking selects `MixedInterfaceContext`. The new interface uses packet 13, `claude_mixing_prompt@1` and `decision_mixing_response@1`. Existing single-family interfaces keep their identities and text.
- Offer only authorized gain, absolute single-slot bell EQ and absolute fixed-profile ducking operations, plus no-change and abstention. One decision selects one operation. Existing admission, guards, budgets, rendering and retention apply.
- Retain public roles and preference text through feedback. Hide assertion source identifiers/timestamps and technical track/profile names. Musical priority does not create hard protection, prescribe a direction or imply a genre-specific numerical optimum. Caller-supplied public text must itself respect the study's information boundary.
- Preserve the fixed input used to render the ducking envelope. When the control track is editable, separately version current-pair descriptive measurements. `pair.current_*@1` refers to current target/control artifacts, not necessarily the envelope applied from the fixed control. Do not silently relabel D1 metrics.
- Add `ContextRuleDecisionMaker` as another implementation of the existing decision port. It matches explicit public preference text, roles and exact metric/time/frequency/unit scope. Missing context/evidence, conflicting active actions or unavailable authority cause abstention. An inactive policy returns no-change only with respect to its configured triggers.
- Rules require explicit thresholds, amounts and a calibration note. Gain amounts are steps converted to an absolute gain; bell gains and ducking depths are absolute slot settings. No default musical policy, range midpoint or inferred reference target is installed. Experimental masking observations are not qualified rule triggers.
- Bind canonical policy contents and the rule-engine version into the controller fingerprint. Store the request, policy, settings and normal coordinator trace. Inspection reproduces saved decisions without provider calls, rendering, resume or fresh acoustic verification.
- Share `build_offline_components` between model and rule compositions: the existing analysis router, renderer and state-integrity inspector. Introduce no new coordinator, core record or codec relaxation. The new baseline adapter imports only records, ports and standard-library code.

## Consequences

The software can run contextual decisions with all three controls and can execute a configured deterministic comparator in the same harness. The configuration interface is a typed library API; there is no new CLI or native FL EQ/ducking implementation. A scientifically justified, frozen musical rule policy is still required before claiming a musical baseline. Scripted numerical checks establish software behavior, not model sensitivity, audibility or musical improvement. Existing frozen experiment files remain untouched.


## Owner-approved WP0–WP5 addendum — 14 December 2026

The owner approved the bounded context/processing-provenance/assessment/public-intake increment, amended to permit multiple assessments and explicit assessment-to-action links. Implementation and schemas are recorded in the existing `2026-12-14-context-and-rule-controller-implementation.md`, including the authoritative plural-title nine-slide proposal hash. The existing coordinator/ports and all three problem families remain. Controller interpretations stay controller-owned; shared admission and reference-independent runtime verification do not prescribe a common musical correction. The contextual extension uses new packet/prompt/schema identities; no frozen experiment is migrated. The primary musical comparator candidate is contextual rules; no additional static baseline is introduced. Application-level reference separation is explicit and does not claim OS isolation.
