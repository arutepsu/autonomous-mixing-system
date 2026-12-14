# ADR-076: Explicit problem-specific verification on the existing offline loop

Date: 14 December 2026. Status: **Accepted by the Project Owner on 14 December 2026**, following final independent acceptance with non-blocking limitations; F01, F02 and F03 are closed.

## Original v1 decision (superseded where specified by the correction addendum below)

Use the existing coordinator, admission, renderer, analysis router, verifier, history, budgets, acceptance and restoration. Do not create a second autonomous loop or a new numerical scoring engine.

- Add `ProblemFeedbackCriteria`, a distinct subclass of `AcceptanceCriteria` with the same required fields. It requires targets, positive minimum-improvement conditions and at least one declared guard. The criteria ID/version and exact `ConditionMeasurement` definitions bind the public task. This record supplies no family-specific detector, method applicability, calibration or musical parameter.
- Add `ProposeVerificationAction`, carrying an action, expected effect, nonempty distinct target-condition IDs and justification. It addresses a declared task rather than fabricated diagnosis candidates or legacy gain-only objective approvals. Shared validation requires the exact available current target observation, correct units, citations and a target scope including the action track. It does not infer a gain/EQ/ducking direction from a measurement.
- Select packet 15, `claude_problem_prompt@1`, `decision_problem_response@1` only for the new stored criteria type. Offer authorized gain, single-slot bell and, if already explicitly declared, one fixed-control ducking pair. No-change and abstention remain valid. Required controller assessments keep the WP3 meanings; their presence does not qualify a detector. The parser accepts `propose_verification_action` with `verification_targets`, never silently accepts a legacy exploratory proposal in this mode.
- Reuse the existing verifier unmodified. An accepted partial improvement may iterate. Satisfied targets stop after confirmed acceptance. By existing semantics, target satisfaction may permit retention despite a failing minimum delta; report these separately. A failed candidate is restored to the last accepted state and stops without automatic retry. Required unavailable evidence remains inconclusive. An exact admitted no-op stops without rendering.
- Fixed-control measurements can be explicitly bound to new-mode verification criteria. The old dynamics/mixed exploration routes continue to prohibit such measurement bindings. Profile and source identity, gate/envelope evidence and fresh observations remain unchanged; no threshold is added.
- Both controllers use the same criteria, capabilities and shared components. Configured rules choose their existing operation, reference matching public targets and cite their current evidence. This does not install a musical rule preset.
- `drivers.offline_runtime.verification_report_of(request, snapshot)` projects the recorded checks for either controller and recomputes their scalar assessment from stored operands for consistency. `OfflineAgentRuntime.verification_report` exposes the same view. It reports execution, actual retention, target status, minimum improvement, declared guards/preservation, residual target evidence and unavailable evidence separately. Failed executions without candidate assessments are read from their feedback. No waveform is reanalysed by this reporting function; it is not authenticity verification or a second retention decision.

## Compatibility and ownership

Old criteria, record fields/defaults, codec omission allowlist and old provider identities remain unchanged. Two new record tags are registered by the existing codec. The `Decision.outcome` union and the exact architecture inventories are explicitly extended. Historical byte pins remain unchanged. No native DAW problem-feedback execution is admitted; this increment is an offline library composition, not a new CLI or native EQ/ducking controller.

The accepted baseline's 1,011 files were copied and independently rehashed before editing overlapping files. The full baseline remains under the task receipts `outputs/problem-specific-verification-v001/accepted-baseline/`. No prior study source, result, Engine-2 snapshot or accepted checkpoint is rewritten.

## Scientific limits

The new type means an explicit task is configured, not that its thresholds or detector are scientifically valid. Callers must justify and freeze criteria on development material and use the accepted public-runtime intake for proposal-aligned evaluation. The receipt boundary remains application-enforced and cannot establish the semantic origin of arbitrary numbers. No private/reference input is read by the verifier. Existing historical reference-target studies are not migrated into this mode.

A passed configured guard is evidence only about that guard. No unmeasured characteristic is claimed preserved. A satisfied task is not proven perceptual correction. P1 applicability/support and P2/P3 case calibration remain read-only pending their scientific contracts. No new P1 qualification, narrow-resonance estimator, P3 action, DSP algorithm, musical threshold, arrangement or model experiment is introduced.

## Evidence

Focused synthetic regression and compatibility evidence is retained in `outputs/problem-specific-verification-v001` in the task workspace. Test counts and remaining limitations are recorded in the associated implementation note after the final affected run. No full-suite repeat is part of this increment.


## Targeted correction addendum — 14 December 2026

Status: **Accepted on 14 December 2026** following the final independent targeted review and formal Project Owner decision. WP0–WP5 is not reopened.

### Versioned target contract

New runs use `BoundProblemFeedbackCriteria`, a distinct stored subclass of `ProblemFeedbackCriteria`, and immutable `TargetProgressBinding` records. Exactly one binding is required for every target. Every progress condition belongs to exactly one target and must match its exact selector, unit and threshold direction. Missing, duplicate, foreign, ambiguous or unused progress references are refused at construction, before execution. This increment supports monotonic scalar targets, not arbitrary cross-metric progress claims.

Each binding explicitly references existing preservation guards. Multi-target contracts require at least one protection guard for every target. These references add no tolerance: every configured guard is mandatory, including guards for non-selected targets. Protection means exactly the declared guard values, not an inferred promise that every previously satisfied target remains satisfied. A contract requiring continued satisfaction must declare an appropriate guard; the runtime does not invent that policy.

`TargetedVerificationAssessment` preserves the admitted proposal's exact nonempty selected target IDs for every attempted candidate. The existing verifier computes the existing scalar checks without altered numerical formulas. For each selected target, retention requires sufficient associated progress OR newly attained satisfaction relative to the previous accepted state. Merely remaining at a previously satisfied target is insufficient. Every selected target has its own obligation; unrelated progress cannot substitute. Unselected progress minima are not action obligations, but all required evidence and all guards remain mandatory. Global target status still describes the complete frozen task and governs completion.

Initial assessment has no proposed action and retains existing initial-state semantics. Rollback-and-stop, budgets, no-change and admitted exact no-op behavior are preserved. ATTEMPT and INITIAL delta guards can operate together on the same measurement; an initial-state violation rejects the candidate even when its individual step passes.

The new interface is packet 16, `claude_problem_prompt@2`, `decision_problem_response@2`. The packet publishes the frozen target/progress/protection associations; both controllers use them through the same admission and verification path. The earlier packet-15 problem contract is not silently reinterpreted. Old `ProblemFeedbackCriteria` and ordinary `VerificationAssessment` records remain decodable with their original fields and global scalar semantics. Current problem-interface construction requires the bound contract; historical v1 problem interfaces need their preserved source for reconstruction/replay. Historical exploratory identities and bytes remain unchanged. No codec allowlist is widened; the three new record types use distinct registry tags.

### Report membership and retention

`verification_report_of` checks the frozen request, exact criteria and measurement definitions, unique assessment/result/attempt/acceptance references, recorded analysis evidence and chronology, actual initial/previous/candidate states, recorded proposal and selected targets, complete attempt validation, and acceptance-chain membership/head. Candidate derivation reuses the existing transition function. It rejects cross-wired or incomplete associations instead of presenting them as verified retention.

An inconclusive verification can legitimately end with recorded action feedback rather than a `CorrectionAttempt`. That path is bound to the recorded render intent, execution receipt, candidate derivation, exact decision and feedback result; it is not reported as retained. Failed/uncertain execution without a candidate assessment remains an execution-only report. Initial success, no-change, abstention and budget termination remain valid.

These are internal scalar and cross-record consistency checks. They do not authenticate a database, reanalyse a waveform or establish musical/perceptual success. No autonomous discovery, P1 domain change, P2/P3 algorithm or native FL tool is added.

### Verification

Focused regression and compatibility commands, original-defect reproduction, complete outputs, source/test hashes and recovery inventory are retained in `outputs/problem-verification-corrections-v001` outside the repository. No full-suite repeat, provider call, FL/MIDI action, installation, private-evaluator access or commit is part of this package.
