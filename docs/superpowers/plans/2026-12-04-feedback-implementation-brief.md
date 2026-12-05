# Feedback gain implementation brief

Date: 4 December 2026. Draft following the checkpoint and feedback specification. This brief is implementation guidance for review; no production code, provider call or audio execution has occurred. Thesis writing may proceed in parallel; the implementation owner must not edit report chapters assigned to the writing task.

## Small change to build first

Add an opt-in exploratory feedback mode to the existing coordinator. Keep ordinary single-trial exploratory behavior unchanged. The proposed representation is a new fieldless `ExploratoryFeedbackCriteria` subclass of `ExploratoryCriteria`, subject to compatibility review. It carries the same guard-only fields and a distinct stored tag: do not add mandatory fields to old records or silently migrate old runs. If a smaller compatible explicit representation is found, document it before implementation.

Reuse configurable limits rather than embedding two or three in the mode. The experiment proposes three decisions and two attempts. Application-gain bounds are absolute -3 to +3 dB from the initial state, not a +/-3 dB increment per round and not a new restriction on total path length when reversing direction.

## Consumers that must agree

- Verification still means technical guard acceptance, with no musical target or improvement assertion.
- `core/loop/verification_routing.py` currently sends accepted exploratory attempts to COMMIT_THEN_FINISH.
- `core/loop/acceptance_flow.py` also explicitly stops every NOT_CONFIGURED candidate. Both consumers must honor the opt-in; removing only one stop is insufficient.
- After technical retention, use the existing committed state, analysis and history for the next decision. Decisions remain possible when execution budget is spent, up to the decision-call limit. A third nonzero proposal is recorded as budget-blocked, not executed or treated as convergence.
- Existing history conveys prior observations and checks. Do not fabricate feedback, put research reference errors in history or present current values as prior ones.
- For this mode, failed/inconclusive candidate verification follows existing recovery and finishes the trajectory. Restore the preceding accepted state, not always the initial state. Default rejection/iteration behavior stays unchanged.
- No change, abstention and an exactly unchanged gain finish without rendering. Preserve a zero-gain proposal's formal type in the audit. On later rounds compare against current application gain; gain 0 is not a no-op if the current gain is nonzero.
- Store/reopen must preserve the mode, accepted state, history and spent limits. Do not reconstruct a new experiment by rewriting an old request or replaying a call.

## Increment F1

Core records, routing/acceptance, codec/inventories and focused integration tests only. No driver run schema, CLI mode or provider experiment in this increment. Show both ordinary and opt-in behavior, two measured accepted changes, final review, both gain directions, reversal, no-op at a nonzero current gain, rejected second candidate restoring the first, exhausted budgets and restart. Use synthetic WAVs and simulated external services as software tests, not musical evidence.

Check every constructor/type check that consumes exploratory criteria and each stored-record registry. Pin old record encodings and existing single-trial outcomes. Reuse existing budgets, recovery and histories; introduce no generic framework, hidden-reference gate or explanation-scoring admission rule. Run meaningful affected and architecture tests, then one clean full suite with named failures retained. Keep changes uncommitted for review.

## Increment F2

After F1 review, expose the opt-in in a deliberately versioned run configuration and owned runtime. Prior schemas keep their meaning. Make the model-facing protocol truthful about multiple bounded trials, actual current gain and exhausted budgets; review whether interface versioning is needed instead of silently reusing a changed meaning. Test configuration, CLI/library composition, reopen and the request history that reaches the provider. No live calls or installation follow from implementation approval.

## Audio route finding

Read-only comparison is archived in study `evaluation/feedback-route-review-v001/reconstruction-check.json`. Raw stem sum differs from the native Master substantially. The declared nominal -1.5 dB output trim reduces the difference, but maximum residuals remain approximately 27-153 PCM16 units across cases; no claim of sample-exact reproduction is justified. No acceptance tolerance was invented, no scaling was fitted and no WAV was changed.

The existing renderer is explicit float64 absolute gain plus recipe-ordered stem sum. It has no Master-trim field in MixRecipe. Float64 P1 ingress already exists, with a recorded quantization transform; do not add a new ingress path without checking the existing one.

Recommended first research route: a separately named offline HT03 dataset revision with an explicit recipe and a new baseline, using the existing renderer. If a common gain is applied to every stem to preserve headroom, it must be declared, approved before preparing audio, applied equally to all cases and used for the corresponding private evaluation reference too. It must not be hidden normalization or be presented as native FL output. Recheck measured guards and supported analysis on that actual derived baseline. Rerun the single-pass comparison under the same recipe; historical native-Master one-shot results are descriptive context, not a matched baseline.

Alternative operational route: existing calibrated HT02 native control with fresh manual exports after each change. This needs a new package/authorization, but not another scripted connectivity demo. HT03 native control remains unavailable until its own calibration/profile exists; renaming it to an HT02 title is not an alternative.

The real audio route and any derived-audio preparation remain a decision before F2 experiment packaging. They do not block F1 software work. No new controller calibration or larger dataset is a prerequisite for implementing the loop.

## Ownership and exclusions

Claude implementation ownership: the focused core/adapter/tests changes above and a separate ADR/implementation entry as necessary. The thesis writer owns `docs/report/chapters/`; do not edit those concurrently. Other contributors may be in the same repository: accommodate their edits and never revert unrelated work.

No prompt tuning to recover the known 3 dB labels, new balance detector, EQ/dynamics/stereo tool, provider call, MIDI operation, device installation, FL save/export, dataset mutation or commit is part of F1. The source change is a small explicit continuation behavior, not an instruction to force larger actions.


## F1 implementation status recorded 4 December

The fieldless opt-in and core continuation/no-op/rejection behavior are implemented, uncommitted for review (ADR-057). Existing schema 4 refuses the new tag; this small driver refusal is necessary to defer activation to F2. Thirty-seven new cases exist; the combined focused/architecture run passed 439 tests. Lint and src/tests formatting pass. One isolated full suite is running and will be reported separately. No study audio, provider, MIDI, device, profiles or report chapters were changed.


F1 full suite completed: 8,547 passed, 4 skipped, no failures/errors, exit 0. One run, 3,758.66 s, retained through a turn interruption without restart. Logs/source pins: study evaluation/feedback-f1-review-v001. This supersedes the running-suite status above; no source changed after it. F1 is uncommitted and F2 is not started.


## F2 implementation status recorded 4 December

Schema 5 selects exact feedback criteria with existing diagnosis modes and explicit budgets. Feedback packets use version 7 with protocol facts; ordinary packets remain version 6 and a full ordinary request is byte-pinned. Prompt 7/response 4 unchanged. Stored-mode continuation and operator/status labels are tested. F2 also fixes F1 no-op rejection recording when no attempt was charged. Twenty-five new cases; focused 700 passed before formatting-only edits; one full suite pending. ADR-058 records details. No live operations or experiment preparation.


F2 full suite completed: 8,572 passed, 4 skipped, no failures/errors in one 618.61-second run. Source/test start/end hashes equal; review evidence in study evaluation/feedback-f2-review-v001. Prompt 7/response 4 and ordinary packet 6 retained; only feedback uses packet 7. The earlier focused 700-test run preceded final test assertion/format cleanup; the full run covers all final files. F1/F2 remain uncommitted. Actual audio route/package and calls unstarted.
