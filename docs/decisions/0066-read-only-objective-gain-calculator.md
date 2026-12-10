# ADR-066: Read-only objective gain calculator

Date: 10 December 2026. Status: Proposed; C1 implemented for review, uncommitted.

## Decision

Add calculate_objective_gain and project_objective_gain in core/loop/objective_calculation.py, with immutable result records in core/records/objective_calculation.py. Identity: objective.linear_rms_gain@1. Only the loop layer composes capability and verification stages; no architecture boundary is widened. These are pure library functions, without a runtime call site, provider exposure, action construction or state mutation.

C1 supports exactly one approved inclusive LE/GE full-window, full-band single-stem audio.sample_rms_dbfs@1 objective in declared offline float64, dB-amplitude, preserve-level gain processing. Native states, EQ state/permissions/capability/rules, unsupported objectives/windows/processing and multiple approvals produce an explicit unsupported report. Missing measurements, controls or representable arithmetic produce an explicit unavailable report. Contradictions raise ValueError or ObjectiveEvidenceContradiction.

## Binding and arithmetic

Validate the approval against its configured target, bind assessment state/criteria and all observations by exact value (observation ordering is immaterial), and reproduce the recorded result through assess_verification. Use match_evidence to retrieve the declared source, settings, geometry and unit. Recompute the entire capability view from state/context/scope/policy/renderer rather than trusting its identity alone. Retained older-production artifact members are legitimate. These checks do not authenticate files or reanalyse audio.

A currently satisfied inequality returns target_met with no offered gain. Otherwise, compute absolute gain g_current + (target_RMS - current_RMS), without rounding, margin, arbitrary minimum, clamping or answer repair. Absolute zero can be a reset. An unrepresentable result, a central value outside actual control bounds, a raw floating-point target miss, or a supported absolute-guard conflict yields no offered gain. This does not claim that every other candidate is infeasible.

The projector evaluates an explicitly supplied finite absolute gain using current_RMS + (candidate - g_current), preserving out-of-bounds or failing candidates as diagnostic data. It projects only the selected target and same-definition RMS absolute guards and improvements relative to the current pre-new-attempt state. Unrelated/combined metrics and DeltaGuard conditions remain not_projected, with no fake zero or pass. No aggregate future acceptance verdict is produced.

Existing ATTEMPT verification can accept a reached target with passing guards despite an available failed improvement. C1 reports that failed improvement and does not invent a stricter rejection rule. A separate real-verifier synthetic test pins this behavior. Predicted conditions are never measured verification results or permission to act.

## Records and compatibility

New frozen records validate finite values, immutable collections and status/field combinations. Computed reports also check their gain/prediction/bounds arithmetic and central-offer identity. New tags are discovered by the existing codec; no codec behavior, omission entry, old record field, prompt, packet, response schema, parser, gate, renderer, budget or recovery rule changes. Nine pre-edit byte pins cover representative gain/objective records, request, provider body and packet. New records round-trip without rewriting historical records. Whole-source-pinned external experiment scripts deliberately stop on changed source and require their historical checkout.

## Validation and limitations

Tests were written before implementation, with a retained missing-module collection failure and pre-edit compatibility pins. Synthetic tests cover arithmetic and zero resets, met targets, evidence binding, unavailable/unsupported boundaries, raw projected checks, failed improvement semantics, finite overflow, constructor invariants, codec round-trips and unchanged legacy bytes. Three additional inconsistent-report regressions failed before their constructor checks were added. Architecture inventories add only the new module, imports and public names.

Seven faults in temporary copies test omitted current gain, wrong observation, zero-as-keep, clamping, ignored absolute guard, trusted recorded result and failed-improvement rejection. The first trusted-result probe survived because its original regression was rejected elsewhere; an exact-result-recomputation regression closes that gap. Shared source/test hashes stay unchanged by probes. Final suite evidence and outcomes are recorded in the implementation plan and evaluation/objective-calculator-c1-review-v001.

This is numerical objective arithmetic, not target selection, musical diagnosis, a balance detector, perceptual evidence, general feasibility search, executed controller or demonstrated improvement in model reasoning. No study audio/private data, provider credential/call, MIDI, FL Studio, installation or commit is needed. C2 must separately design frozen opt-in selection, the supported owned runtime, packet/replay compatibility and prospective evaluation. The final musical-versus-technical task/claim choice remains pending owner/supervisor agreement.
