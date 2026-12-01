# Increment B — owned hypothesis runtime composition

Date: 2026-12-01. Status: Draft for review; planning only.
Base: `955b3ba` (Increment A, ADR-050); working tree clean at inspection.
Parent: `2026-11-30-hypothesis-agent-integration.md`.

## 1. Outcome and non-goals

Enable explicit composition of the existing informational-hypothesis interface into the owned DAW runtime, including create, suspension, reopen, continuation, evidence replay and read-only status. Prove behavior on simulated transports and synthetic files before any provider or MIDI authorization.

Hypotheses remain informational. They never enable diagnosis-based actions, even with custom coordinator wiring. A hypothesis-only run may keep state or abstain; it cannot reach suspension through an action. A separately approved objective may independently justify a bounded action and exercise the existing export/verification/recovery loop. Passing such criteria is engineering success, not fault diagnosis, confirmation of a hypothesis or better mixing.

Do not change the model, screening thresholds, prepared support, candidate rule, proposal outcomes, core action barrier, attempt-charge order, budgets, accepted-state authority, protected tracks or recovery behavior. Do not mix screened and hypothesis diagnosis jobs in one run. Do not add a detector, automatic method fallback, decision-file adapter, new recovery framework or dataset requirement. No live call, installation, export or dataset modification belongs to implementation approval.

## 2. Code findings and coordinated scope

- `ProviderRunBinding` and `DawAgentBinding` hold the screened policy; only the latter carries local `runtime_settings`.
- `HypothesisProviderRunBinding` holds the wrapper policy and `mapping_sha256`, but lacks owned runtime settings. `RunRequest` deliberately refuses it. Keep this generic binding refused.
- `DawAgentRuntime.create` constructs only `DawAgentBinding`. `reopen` recognizes only that type, reconstructs the recorded provider settings, compares runtime settings and checks frozen objectives.
- `_assemble` directly reads `policy.measurement_plan` and builds `MaskingCoverageContext`. It also owns plan loading, analyzers, audit, FL controller and decision composition.
- `core/loop/observation.py` directly reads the policy's measurement plan for analysis provenance and its jobs for diagnosis validation. These fields live inside `source_policy` for hypotheses. The report's required method must still be the OUTER hypothesis method, not the screened method.
- `drivers/decision_evidence.py` already validates the hypothesis context and mapping digest in its constructor, but `verify_run` directly reads the screened measurement plan. Constructor support alone is not restart support.
- `daw_commands._provider` directly formats the screened plan and jobs. Status must handle the new owned binding without opening evidence files, audit stores, manifests or transports.
- Run files currently support schemas 1/2; schema 2 requires objective approvals. The tool schema controls calibrated FL profile selection independently. Preserve that separation.

Audit every `diagnosis_policy`, binding-type and `.measurement_plan`/`.jobs` access before implementation; this list identifies observed consumers, not a substitute for that search.

## 3. Binding and compatibility decision (B1)

Recommended: add one frozen `DawHypothesisAgentBinding(HypothesisProviderRunBinding)` with `runtime_settings`. Avoid multiple inheritance. Reuse a private settings-validation helper with `DawAgentBinding` so canonical JSON and credential-key refusal are identical. Do not add fields to existing serialized types, rename tags or broaden the meaning of the generic hypothesis binding.

The new type inherits the exact policy and mapping digest and stores the same owned settings needed by the runtime. Mode is derived from the exact binding type; do not duplicate a mutable mode flag in core records. The wrapper's stored method identifies hypothesis semantics, while its source policy provides measurement geometry and jobs.

Keep `RunRequest` refusing the generic `HypothesisProviderRunBinding`. Admit the new owned subtype only for DAW requests, with a DAW session and the existing structural invariants, after all consumers below support it. Use a closed supported-type check, not an unrestricted removal of the refusal. Unsupported subclasses/bindings must fail at construction/decode or before dispatch, never with an AttributeError after analysis. The old unsupported-store status behavior remains safe.

Prefer one small typed records-layer accessor for obtaining the measurement/source policy from either supported diagnosis policy; alternatively use explicit local branching if it is clearer. Do not add transparent `jobs`/`measurement_plan` properties that conceal whether a rule is screened or informational. Always validate diagnosis rows against the actual outer rule method and source job scopes.

Compatibility tests must pin old binding encodings byte-for-byte, new binding round-trip and wrong/missing fields, mapping digest validation, settings credential refusal, the generic-binding refusal and new owned-binding restrictions. Existing v1-v4 runs stay readable and non-continuable under v5; no migrations or trial-store edits.

## 4. Explicit configuration decision (B2)

Recommended: run-file schema 3 adds required `diagnosis_mode`, with exactly `screened` or `interaction_hypotheses`. It also requires `objective_approvals`, allowing an empty list as in schema 2. Schemas 1/2 retain screened behavior and reject the new key. Keep tool schemas and `daw_profile` unchanged; diagnosis selection never widens calibration.

Add a trailing driver-local mode field defaulting to screened for existing programmatic callers, and a keyword-only runtime-create selection with the same default. Validate it before artifact creation or transport construction. This is a declared method selection, not a test switch. No thresholds are copied into a new policy or altered. Use the existing exact reviewed preparation policy.

No CLI mode override. `daw start` uses the validated run declaration; `daw continue` takes mode solely from the stored owned binding, not a new run file or caller preference. A new method requires a new run ID. Unknown, contradictory or unsupported mode selections refuse with the existing configuration/refusal categories.

## 5. Create, loop and composition

1. Validate configuration, approvals, mode, permissions and calibrated project/profile as today. Preserve the pre-check transport ownership block and cleanup behavior.
2. Prepare the same plan and screened source policy. For explicit hypothesis mode, wrap it using the existing stored-method constructor; construct the hypothesis coverage context from the current DSP mapping and calculate its existing digest helper. Select the new owned binding. Screened mode remains byte-compatible in its settings and binding construction.
3. Use the underlying source plan for analyzers, prepared manifest lookup and exact observation/evidence associations. Use the actual diagnosis policy for `ConfiguredDiagnosisSource` and the matching context for the decision adapter and verifier.
4. Check policy, method, mapping, provider and interface identities before provider/MIDI construction. Preserve missing-manifest refusal; never regenerate missing stored evidence. Frozen objectives remain independent and use their existing content-addressed file/trace checks.
5. Update analysis and diagnosis validation together: evidence digests match the source plan; masking coverage matches the source job scopes and outer method. Unknown-family methods remain refused under the hypothesis context. Retain all current exact-source/count checks.
6. Ensure the provider-bound decision evidence still reproduces the exact packet, schema, local binding and exchange fingerprints before an outcome can be used. The existing hypothesis action barrier remains mandatory and cannot be bypassed by selecting this mode.

Do not relax the generic request refusal as an isolated first commit. A reviewable B1 implementation checkpoint must include the supported owned type, all its consumers and simulated composition tests together; CLI selection can remain unreachable until B2 below.

## 6. Reopen, restart and duplicate handling

Recognize only the two supported owned binding types. Decode stored mode, provider settings, source plan, outer policy, mapping digest and local settings. The recorded binding is authoritative; never translate a screened run into a hypothesis run or silently fall back in either direction.

Under existing run ownership, verify settings, exact loaded manifest, frozen objectives, mapping, raw analysis associations and decision-audit records. Rebuild historical objective evidence at each call's trace prefix and reconstruct every recorded request exactly using that call's policy/context. Refuse missing/altered/incompatible evidence or mode drift before provider or MIDI construction/call. Inspect current factory ordering: if construction currently precedes checks, minimally defer those factories; do not introduce a new lifecycle framework.

Use existing `load_suspension`/restart classification and `resume_daw` admission. Only the recorded suspension may continue. Finished, interrupted or unexplained FL histories remain refused, with accepted authority preserved. Duplicate continuations do not resend decisions or writes. A hypothesis-only finished run is not made resumable to force more calls.

Test a new-process objective-backed hypothesis suspension and continuation, accepted then abstained, rejected then restored, a later round, and duplicate continuation. Count actual provider calls and fader writes across processes. Tests may inject labelled transports; configuration must not contain a test-mode field.

## 7. Status and operator output

`daw status` stays read-only and unverified for provider provenance. Show the explicit diagnosis mode, outer method, prepared-plan digest and mapping digest from the stored binding. Retain provider identity/settings and SHA-256 of local runtime settings, never settings contents or paths. Do not read the manifest, audio, evidence or audit to make status look verified. Show unavailable FL facts as unavailable; preserve busy/legacy/corrupt-store behavior and the snapshot-after-open race handling.

Old screened rows should retain their previous fields/meaning where practical; mode may be additive. An unsupported or corrupt binding must not crash the whole listing: other readable runs are still listed. JSON and plain output must agree. Keep the existing uncertainty block, writes/acceptances/authority/verified state and manual export guidance.

Label hypothesis mode informational. An objective-backed accepted result remains an objective-driven engineering action. Do not announce a masking correction, identified Bass fault or perceptual improvement. No changes to recover options, authorization fingerprints, accepted-edit protection or operator budget policy are planned.

## 8. Reviewable implementation checkpoints

### B1 — owned runtime contracts and library composition

Tests first: additive owned binding; request admission; all direct consumers; exact evidence verification; status; simulated create/start/continue/reopen through the composition API. No CLI mode selection yet. Lift refusal only for the supported owned subtype. Review and commit before proceeding.

### B2 — explicit run schema and CLI composition

Tests first: strict schema 3 with closed mode, schemas 1/2 unchanged, load-once behavior, start forwarding the selection, continue using only recorded selection, credentials/transport ordering and exact operator labels. Through `main`, replace only external transports. Keep source defaults screened. Review and commit before any real provider call.

These are sub-checkpoints of Increment B, not permission to partially activate an unsupported binding. If B1 cannot maintain safe request/status/replay behavior as one coherent change, keep its activation refusal until the same checkpoint includes the missing consumer.

## 9. Required test matrix

- Hypothesis-only with scripted no-change and abstention: zero fader writes/exports; no false success claim.
- Forged hypothesis-based action: schema/parser failure; direct custom decision source blocked by core gate. Pin existing attempt charge and `hypothesis_not_action_basis` feedback when the gate is reached. Zero render/write; do not assume the provider and direct-source paths fail at the same stage.
- Independent objective with hypotheses: legitimate target evidence passes; stale/missing/uncited evidence, wrong track or direction refuse. Hypothesis observations cannot replace objective evidence. Test zero-write budget separately.
- Actual simulated export: accept under unchanged engineering criteria; reject with verified rollback; uncertain outcomes preserve current authority/recovery behavior. Include fresh Kick control output where the request declares it.
- Mismatch/tampering: source/outer method, job scope, mapping, plan digest, manifest, objective file, provider identity, interface version, local settings, audit or raw evidence. Refuse before external construction or dispatch as applicable; no repair/fallback.
- Status: both owned modes, unsupported generic binding, forged/corrupt store alongside healthy store, busy-after-open race, JSON/plain output. Assert files byte-identical and forbidden opens absent.
- Restart subprocess: exact stored-mode restoration, one recorded write not resent, correct later decision count, duplicate refused, interrupted continuation not adopted. Use existing stable fault-injection helpers, not new timing-sensitive sleeps.
- Compatibility: literal old binding bytes; old schema defaults/key rejection; existing screened scenarios unchanged; old interfaces readable but not continued. No real historical trial originals are needed: use committed/synthetic fixtures and copy-only evidence if separately authorized.

Only after targeted checks run meaningful guard-removal probes in a complete throwaway copy if useful. Never run mutation probes concurrently with verification. Then run one isolated full suite, retaining failures by name; record anomalous elapsed times and targeted reruns honestly. Report tests that passed initially as controls, not failing-first evidence.

## 10. Scientific and authorization boundary

The three HT02 variants remain related development cases. Do not tune a detector or require a proposal on injected material. No reference, private condition mapping or injection history enters runtime preparation or requests. Exact raw track IDs/digests in existing public limitation text are a separately recorded presentation concern; this increment must introduce no new private content and must not silently rewrite old audit records.

Increment C remains separate: first a provider-only observation trial without a MIDI-capable runtime, with a frozen request protocol and explicit call/cost authorization. Implementing B does not authorize it. Live DAW writes additionally require calibrated project identity, baseline correspondence, manual export/control coverage and separate run approval. HT02 is not made eligible by reusing the HT01 profile.

## 11. Proposed decisions for approval

- B1: one additive owned hypothesis subtype; generic binding stays refused.
- B2: run schema 3, required closed diagnosis mode, no CLI override; old schemas stay screened.
- B3: two coherent review checkpoints (library consumers/status, then run-file/CLI exposure).
- B4: no packet/prompt bump solely for composition if exact public v5 semantics remain unchanged; any intentional payload change requires its own version review. Response stays v3 while its contract is unchanged.

Implementation should add a short ADR referencing ADR-046/048/049/050 and the relevant existing requirements. No requirement edits, ADR status changes, code, tests or dataset changes are part of this planning draft.

## 12. B1 outcome (2026-12-01; uncommitted)

Implemented as planned in sections 3, 5, 6, 7 and the B1 checkpoint: `DawHypothesisAgentBinding`, the closed request admission, `measurement_policy_of`, all consumers, reopen and status. ADR-051 records the decisions. B2 is not started: run files, schemas and CLI options are untouched, and a test pins that none of them selects the mode.

Deviations and findings:

- **Create selection.** Section 4 places the runtime-create keyword under B2; B1 needs it to compose through the library, so it is included here. The run file, its driver-local mode field and the CLI remain B2.
- **Reopen order.** The provider transport was constructed before evidence verification and classification. Both now run first, for both modes; this is the minimal deferral section 6 allows.
- **Direct decision sources.** In an owned (provider-bound) run the evidence gate or the evidence record refuses a direct decision before the core gate, so `hypothesis_not_action_basis` and the attempt charge are not reachable there; they stay pinned by the unbound coordinator test of Increment A.
- **Additional loop check.** An other-family row that names a method is refused in the loop as well as in projection, so it is a recorded refusal rather than an exception.
- **Reachability.** `daw continue` and `daw status` work on a stored hypothesis run because they follow the recorded binding. Operator wording through `main` is reviewed in B2.

### B1 review fixes (2026-12-01; uncommitted)

A self-review with new adversarial probes found three issues, fixed on owner request: deeply nested stored data escaped as `RecursionError` (crashing the status listing and leaving a lock held), unusable recorded settings and local databases were refused with raw exception types, and a refused reopen could create or change the FL journal or an empty audit store. The first predates B1 but fell under section 7. The fix touches the shared record codec's error handling, outside the files B1 names; its encoding and accepted data are unchanged. ADR-051 decision 7 records it.

### Codex review of B1 (2026-12-01; uncommitted)

Accepted: `diagnosis_mode` on `create` in B1, since it enables library composition without a CLI selector. Required and done: deeply nested FL journal rows (ledger records and command payloads) crashed `daw status` and reopen and could leave the database held; the distinction between unchanged successful screened semantics and intentionally changed refusal ordering is stated in ADR-051. Recommended: commit the codec and journal error handling with `tests/unit/test_deeply_nested_stores.py` separately from B1, because it affects every durable reader; that file is independent of B1. Open, before B2: a copied store reports the original run ID, and a store stripped of its binding shows `suspended_resumable`; neither bypasses continuation.

## Pre-B2 status follow-up (2026-12-01, uncommitted)

Added local status checks for requested/stored run-ID equality and for recorded provider decision evidence without a provider binding. The reader is closed before either check; contradictions stop before FL access and yield unavailable under the requested ID. Continued listing, byte-identical files and both output formats are regression-tested for screened and hypothesis modes. This does not authenticate a trace or detect a stripped binding if all evidence of provider use was also removed. Continuation/recovery and the run-file schema are unchanged. See ADR-051's dated follow-up. Verification totals follow after completion.

Verification (2026-12-01): 318 focused status/CLI/architecture tests passed with warnings as errors; the subsequent isolated full suite passed **8,030 tests, 4 skipped**, in 417.76 s. Ruff lint and formatting (341 files), lock consistency and `git diff --check` passed. No source mutations or concurrent test suites were run. All changes remain uncommitted for review.

Status review corrections (2026-12-01, uncommitted): 14 new regression cases failed first for ordinary Windows copy filenames aborting listing and rejected provider evidence bypassing the missing-binding check. Listing now reports invalid discovered names individually as unavailable while valid runs remain shown; explicit invalid run IDs still give configuration errors, pinned by two controls. Both verified and rejected evidence require a binding. Read-only guards, JSON/plain output, no FL access for binding contradictions and byte-identical files are asserted. The first corrected status set passed 35 tests with warnings as errors, before the two controls were added. Exact case-sensitive identity comparison is documented. Copied/stripped-store recovery is a separate open issue to fix before live recovery; this status-only work changes no recovery authorization or behavior. Verification pending.

Status review-fix verification (2026-12-01): 37 focused status tests passed with warnings as errors; the subsequent isolated full suite passed **8,046 tests, 4 skipped**, in 432.05 s. Lint, formatting (341 files), lock consistency and whitespace checks passed. Fourteen regressions failed first; two explicit-input controls passed on the fixed source. No mutation campaign or overlapping suite was run. Changes remain uncommitted; copied-store recovery remains separately open.

## Pre-B2 recovery identity fix (2026-12-01, uncommitted)

The open copied-store recovery issue is closed: both recovery phases refuse an unavailable snapshot, another run's store and provider evidence without its binding, before FL access, and release what they opened. Status and recovery share one check. Details and limits are in ADR-051's recovery follow-up. Run-file and CLI selection (B2) are untouched and no live recovery is authorized.

## 13. B2 outcome (2026-12-01; uncommitted)

Implemented as in section 4: schema 3 with a closed required `diagnosis_mode` and required, possibly empty `objective_approvals`; older schemas screened and unchanged; `daw start` forwards the selection; `daw continue` follows the recorded binding; one informational label. Deviations: the runtime-create keyword already existed from B1; the mode constants moved to `daw_runtime` to avoid a second list; a B1 test that pinned the absence of any run-file selection now pins only the absence of a command-line option, and another excludes the new label from its "no fault wording" check. No other module, record or schema changed. Increment C stays separate and unauthorized.
