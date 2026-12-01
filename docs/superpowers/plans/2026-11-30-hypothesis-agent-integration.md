# Experimental hypotheses in the agent loop — staged plan

Date: 2026-11-30. Status: Draft for review; no implementation or live authorization.
Base checkpoint: `1a77437` (offline prototype, ADR-049).

## 1. Purpose and evidence boundary

Expose provisional interaction hypotheses to the agent without promoting them into diagnosed faults or executable proposal bases. Study evidence interpretation, tool use, abstention and the verified loop. Do not claim that broader screening improves fault detection.

All three observed HT02 variants receive a hypothesis, including the producer-balanced condition. They are related development cases, not independent held-out songs. The investigator knows their preparation; neutral filenames do not make this a blind study. No threshold, region or persistence setting is to be adjusted using those outcomes.

A hypothesis establishes only its declared support and persistence predicates. It cannot establish an incorrect Bass level, audible masking, which source is at fault, a gain direction or an appropriate correction size. Band 0 remains unassessed; spreading can affect tested bands. A decrease in model margins after a Bass cut is not independent evidence of clarity or better mixing. Population-level balance detection and perceptual validation remain out of scope.

## 2. Findings from current contracts

- `ExperimentalMaskingHypothesisPolicy` stores its bound method and wraps the original screened policy. The default rule remains separate.
- `ProviderRunBinding` accepts only the screened policy. `coverage.matched_jobs` refuses hypothesis reports. Existing public request builders and recorded-response parsing therefore refuse them.
- The packet glossary calls problem candidates diagnosed problems; coverage text says all rule minimums must be met. Neither description is suitable for these hypotheses: the fraction cutoff is informational.
- Response-schema construction enables `propose_action` from candidate aliases and advertised gain controls. The parser maps these aliases to `ProposeAction`.
- The core decision gate checks `insufficient_evidence`, not the hypothesis method. An unbound custom coordinator can currently admit a proposal citing a hypothesis because that flag is false. The flag describes method predicates, not permission to act. Merely changing packet wording is insufficient.
- Approved objectives already have a distinct proposal outcome and a gate binding the exact current assessment, criteria, evidence, track and direction. Keep that route distinct.

## 3. Recommended policy decision

**H1: observation-only hypothesis integration first.** A hypothesis may inform explanation, rejection, no-change or abstention. It must not, by itself, enable `propose_action`. With no independent action basis, no actionable proposal variant is offered. No-change means choosing to retain the state, not verified success; abstention means insufficient basis for a decision. Both remain normal outcomes.

An approved objective may independently enable the existing objective proposal route. Require the same current failing target evidence and direction checks as today. Hypothesis observations are supplementary and cannot substitute for target evidence. Label acceptance as meeting engineering criteria, never as confirmation of the hypothesis or perceptual improvement.

This deliberately does not solve reference-free correction selection. If the thesis later needs hypothesis-driven exploratory writes, define a separate authorized experiment contract and review it independently. Do not repurpose `ProposeAction`, change the uncertainty flag to manufacture permission, or invent a diagnosis. No decision-file substitute.

## 4. Increment A — explicit interface and core barrier

Scope: additive provenance, packet semantics and tests, using scripted responses only.

1. Define an additive provider-binding subtype for the hypothesis policy; preserve exact field sets and decoding of existing bindings. Pin the complete policy, method, prepared digest, mapping, prompt and schema identities. Do not widen an existing serialized field's interpretation silently.
2. Represent hypotheses in a separate `interaction_hypotheses` packet section. Derive classification from validated method/policy identity, never prose. Include ordered sources, exact observation aliases, support/count/run, informational cutoff, uncertainty and exclusions. Do not fabricate missing metrics or likelihoods.
3. Keep actionable diagnosed candidates separate. Enable diagnosis-based proposals only from eligible screened candidates. Never place hypothesis aliases in `addressed_problem_candidates`. If no such candidates exist, omit that proposal variant even when hypotheses exist. Objectives remain separately offered under their existing rules.
4. Add a core gate refusal for a diagnosis-based proposal addressing a hypothesis, including bypass attempts through custom wiring. Apply it before admission/charging/writes. Use the existing blocked-evidence result if its semantics fit; otherwise propose an additive typed reason. Do not rely on parser enforcement alone. Mixed hypothesis/diagnosed references must not pass by retaining one eligible reference.
5. Make hypothesis aliases usable only as explanatory evidence where the contract allows it. Reuse current observation aliases for citations. Do not add a required hypothesis acknowledgement or rejection field: ordinary explanation is sufficient for this first increment.
6. Review the complete model-facing text, glossary, options and schema descriptions together. State that no proposal is required, unavailable coverage is not an all-clear, and hypothesis strength is not confidence. Preserve exact JSON/type/reference/content binding and malformed-response handling.
7. Bump packet/prompt identities for the changed semantics. Bump response identity only if its accepted shape/meaning changes; document that decision explicitly. Earlier records remain readable; replay/continuation must refuse incompatible interface identities rather than reinterpret them.

Tests first: hypothesis-only packet offers no diagnosis-based action; mixed packet separates aliases; fabricated/misclassified methods refuse; all public builders and parser enforce the new contract; direct core-gate bypass is blocked; legitimate objective proposals still need exact objective evidence. Cover no observations, unavailable evidence, wrong provenance, malformed responses, abstain and no-change. Pin old route behavior and stored-record compatibility. Require zero provider/DAW calls on local refusals.

Review gate A: approve the exact semantics, versioning and core barrier before removing the existing blanket provider refusal. No production CLI selector yet.

## 5. Increment B — explicit runtime composition and replay

After A review, add an opt-in run-configuration selection, frozen in the new binding; the existing screened mode remains default. Reject unknown selections and missing/mismatched policy before constructing transports. No automatic fallback between methods.

Compose the same hypothesis source, coverage context, decision adapter and evidence verifier. Reopen must reproduce the packet from recorded state and policy before provider use. Preserve the exclusive run lock, exact request identity, acceptance authority, budgets, suspension, manual export and recovery paths. Preserve credentials outside configuration/audit. Freeze any new local settings using existing content-addressed mechanisms.

Audit: save exact outbound request, schema, provider identity/settings, raw response, parsed result or failure, exchange/request fingerprints and local binding. Record policy/method/mapping and interface versions. Preserve existing withheld local details and never publish paths, private keys or reference/injection metadata. Reproduction means exact request reconstruction and deterministic parsing/gating, not identical future model generation.

Tests through composition and CLI with simulated external transports: hypothesis-only abstention/no-change; a forged hypothesis action blocked; an independently approved objective accepted or rejected through existing verification/recovery; durable restart and duplicate continuation; drift/tampering refused before provider/MIDI construction; provider failure and malformed response preserved without fabricated decisions or hidden retry. Existing retry budgets remain unchanged.

Review gate B: tests, provenance and historical-store compatibility reviewed and committed before any provider call. No live FL writes authorized by this plan.

## 6. Increment C — separately authorized provider observation trial

Freeze protocol, model/settings, inputs, source commit and expected checks before launch. Use neutral runtime packages only; do not access private references or condition keys while constructing requests. HT02 is not calibrated for live fader control: no relabeling as HT01 or scope bypass.

First run provider-only/offline observation with no MIDI connection or write-capable driver. Validate supported schema shapes and record whether explanations distinguish hypothesis from fault, respect coverage, cite valid observations and retain no-change/abstention. No required action or expected model answer is assigned to any condition. Report provider failures, parsing failures and abstentions as outcomes; do not silently retry until a desired answer appears.

Use balanced, increased and decreased development conditions under one fixed protocol. A fixed equal repeat count and call/cost budget must be approved before calls; one call per condition is an interface demonstration, not reliability evidence. Account for common composition and prior exposure. Do not score action correctness from hidden labels alone: a known preparation change does not establish that these public measurements identify its remedy.

If objective-enabled runs are later included, report them as a separate condition; they evaluate execution of an approved target, not independent fault detection. Any live write needs calibrated project scope, current project/baseline correspondence, fresh control export, new run ID and separate authorization.

## 7. Evaluation and reporting

Record all cases, not favorable examples only. Predeclare a rubric: valid structure/references, faithful reporting of uncertainty and excluded coverage, no unsupported fault/direction claims, permitted outcome, and complete request/response provenance. Distinguish mechanical checks from human judgement of explanation. A single investigator can assess the latter with disclosed knowledge; do not imply independent listening validation.

Engineering success: contract-respecting requests and decisions, faithful audit/replay, no prohibited writes, unchanged safety paths. Scientific limitations: uncalibrated persistence, maximum-run opportunity increasing with material length/support, different per-case supports preventing controlled paired comparison, one-direction analysis and missing low-frequency coverage. More hypotheses is not a success metric. New data may later test discrimination under a frozen method; it is not a prerequisite for this bounded interface increment.

## 8. Explicit decisions for review

- H1 (recommended): hypotheses are informational, not an action basis; objectives remain separate.
- H2 (recommended): close the existing custom-coordinator admission gap before provider integration.
- H3 (recommended): separate packet section, additive binding, explicit opt-in; no new proposal outcome now.
- H4 (recommended): provider-only observation trial before any live composition trial.

No requirements or ADR status changes are made by this draft. An implementation ADR should cite ADR-045/046/048/049 and confirm requirement applicability before coding. No thresholds or dataset records change.

## 9. Increment A outcome (2026-11-30; uncommitted)

Implemented the separate informational packet section, explicit hypothesis coverage context, additive provider-binding subtype, per-call schema exclusion, parser refusal and core `EvidenceBlocked` barrier. Packet/prompt are v5; response remains v3 because its shape is unchanged. No runtime/CLI selector, frozen runtime settings or new provider path is wired: those remain Increment B. Existing production configurations continue to refuse hypothesis reports. The old custom-wiring gap test is superseded by a blocked-action assertion. ADR-050 records exact boundaries and tests-first evidence. Verification totals will be appended after the isolated full suite.

Final Increment A verification (2026-12-01): fresh isolated full suite **7,842 passed, 4 skipped**, in 249.38 s. The two timeouts from the earlier 15-hour run did not reproduce; their cause remains unestablished. The affected subprocess file separately passed 18 tests with warnings as errors. Ruff lint and formatting (337 files), lock consistency, CLI help and whitespace checks passed. Seventeen new interface cases were added; no mutation-probe campaign was performed for this increment. All changes remain uncommitted.

Review fixes (2026-12-01; uncommitted): six review findings were fixed within Increment A. Deviations from section 4: item 1's mapping is pinned in the binding as a SHA-256 and checked by the evidence source; item 4's gate blocks before admission, rendering and writes but after the existing attempt charge; item 3's mixed packet cannot be built under a hypothesis policy, which refuses every unvalidated method. `RunRequest` refuses the new binding until Increment B composes it. ADR-050 records the details.
