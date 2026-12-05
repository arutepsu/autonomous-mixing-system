# ADR-057 — Optional exploratory feedback rounds

Date: 4 December 2026. Status: Proposed; F1 implemented and focused tests passing, full suite pending. Uncommitted for review. No provider, MIDI, rendering of study audio, installation or live control occurred.

## Context and scope

RQ3 and SR-01 require comparing one-pass with feedback decisions. ADR-052 deliberately ends an exploratory run after one technically retained candidate. Larger budgets alone cannot provide further observations to the decision maker. The owner authorized F1 of the 4 December feedback implementation brief. The scope is a small explicit opt-in, not new musical criteria or a general agent framework.

## Decision

1. Add fieldless `ExploratoryFeedbackCriteria(ExploratoryCriteria)`. It inherits guard-only invariants and has its own canonical record tag. Existing criteria fields/tags and ordinary single-trial semantics are unchanged. No mandatory field is added to a stored record.
2. For this type only, accepted ATTEMPT results route to COMMIT_THEN_ITERATE and the acceptance flow does not impose ADR-052's one-trial stop. Existing configurable budgets bound the run. The proposed experiment uses three decisions and two attempts; these numbers are not hard-coded in core behavior.
3. Reuse accepted-state analysis and recorded history. Current observations come from the current selected state. Historical observations remain historical. Budget exhaustion may block a final proposal without preventing the already-authorized review decision. This does not claim musical convergence.
4. Exact equality with the current absolute application gain is a no-movement proposal. It remains a proposal in the decision/audit and records NOT_EXECUTED feedback with `gain_unchanged`. It ends as `EXPLORATORY_GAIN_UNCHANGED` (ABSTAINED), without an attempt, render or write. The comparison uses offline processing gain for offline states and the selected DAW application gain for DAW states. It is not a fader reading comparison and gain zero is not inherently a no-op.
5. No-ops still pass structural/reference gating and static admission, and require an advertised control for that track. A confirmed no-op is checked before the dynamic directional execution window: a cut-only profile can advertise only values below the current gain, which does not justify rendering an unchanged value. No new nonzero action bypass is introduced. Other proposals retain existing charge/gate/admission order.
6. A rejected feedback candidate runs existing recovery and ends as `EXPLORATORY_CANDIDATE_REJECTED` (FAILED) once the preceding accepted state is verified. Recovery uncertainty/failure retains its existing higher-precedence stop. Any previously retained change remains authoritative. Ordinary exploratory rejection can still consider another decision as before. Initial and unavailable verification behavior is unchanged.
7. F1 does not add a CLI/config mode. Schema 4 now requires the existing exact `ExploratoryCriteria` type so that the new stored tag cannot silently opt a run file into different behavior. This small driver refusal is a deliberate scope deviation needed to keep activation in F2. Direct core/library construction is the F1 entry point.

## Compatibility and versions

Canonical decoding discovers the new public frozen record automatically; no codec algorithm change was needed. Architecture inventory and terminal-reason membership baselines deliberately include the new type and two terminal reasons. Existing criterion/result encoding pins and default-route tests pass. No prompt, decision packet, response schema, device or calibrated profile changed. F2 must review the truthful multi-round request/configuration and any needed interface versions before a provider experiment.

The new type survives durable DAW run-store close/reopen, retaining state, history and usage. This is tested in-process with new journal/controller instances and a persistent simulated host, not claimed as a new subprocess-crash or live-FL experiment.

## Evidence

`tests/unit/test_exploratory_feedback.py` has 37 cases. Initial collection failed because the record did not exist. With the record alone, 13 of the first 23 cases failed and ten compatibility/control cases passed. Further budget, restart, real synthetic WAV and driver tests were then added. The new DAW no-op regression exposed and caught an incorrect offline-only coordinate check in the first implementation. Several test-fixture mistakes were corrected (schema mode, RunSuspended import and fixture write counting); these are not product defects.

The focused run including existing exploratory tests, recording contracts and all architecture checks passed 439 tests. Real synthetic WAV tests show two absolute-gain renders in both directions and reversal, with fresh measured values and unchanged input hashes. Durable tests close/reopen twice and complete two writes with three decisions, without duplicate writes. Rejection tests preserve the initial delta baseline and restore the preceding retained state. No synthetic data supports a musical-quality claim.

Lint and formatting pass on src/tests. One isolated full suite is running; its final outcome will be appended before handoff. No mutation probes were run for F1.

## Remaining work

F2 owns explicit run-file/driver activation, request descriptions, model-facing version review and actual experiment composition. The audio route is not selected by this ADR: HT03 native Master does not equal the existing plain-sum render recipe. A declared derived offline baseline or the existing calibrated HT02 native path needs its own concrete package and owner authorization. No code change here makes an HT03 live profile available.


## F1 full suite outcome on 4 December 2026

One isolated suite completed with exit 0: **8,547 passed, 4 skipped**, no failures/errors. This is the earlier 8,510 plus 37 new cases. The suite remained active through a turn interruption and was not restarted. Recorded duration 3,758.66 s (about 63 minutes), unusually long; the cause was not established. Logs and source/test hashes are retained in study `evaluation/feedback-f1-review-v001`. No source code changed after this suite. F1 remains uncommitted for review; F2 and any provider/live experiment remain unstarted. This outcome supersedes the pending-suite wording above.
