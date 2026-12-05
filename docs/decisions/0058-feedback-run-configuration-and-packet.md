# ADR-058 — Feedback run configuration and decision packet

Date: 4 December 2026. Status: Proposed; F2 implemented and focused checks passing, full suite pending. Uncommitted. No provider, MIDI, device installation, study-audio preparation or live trial.

## Context

ADR-057 implements optional exploratory feedback in the core. F2 makes that mode selectable through the existing owned DAW runtime and reports its meaning honestly to the decision component and operator. It does not choose an audio recipe, extend calibration, impose a musical target or encourage a larger correction.

## Decision

1. Run-file schema 5 has the schema-4 envelope: `diagnosis_mode` is required and closed to the existing screened/hypothesis choices, and `objective_approvals` is refused. It requires the exact `ExploratoryFeedbackCriteria` record. Schema 4 still requires the exact single-trial `ExploratoryCriteria`; schemas 1-3 keep their prior meanings and refuse exploratory criteria. Budgets stay explicit and are not replaced with hard-coded values.
2. The mode is carried by the existing criteria record inside the immutable run request. No new runtime binding or settings field is needed. The existing factory, store codec, reopen, evidence replay and continuation therefore preserve it automatically. Continue follows the stored request, not the current run-file contents. There is no new command-line mode override.
3. A feedback-mode Situation produces `autonomous_mixing.decision_packet@7`, adding only `exploratory_feedback`. Ordinary Situations retain packet @6. The section describes absolute application gain, technical-only retention, current measured feedback and history, no-op/normal stop choices, recovery limits and the possibility of a final decision after execution budget exhaustion. It promises restoration only when verified. The mode itself does not declare that an offline renderer or native executor is available; actual context, budgets and calibrated controls still apply.
4. The system prompt stays @7, byte unchanged. Response schema @4, response generation and parsing stay unchanged. Packet @7 is bound by the existing exact Situation re-projection. Both packet metadata and payload identify the selected version. An ordinary complete request is pinned byte-for-byte against the pre-F2 SHA-256; old packet meanings are not silently replaced.
5. Start/continue output and JSON/plain status identify bounded exploratory feedback, technical retention only and no musical-improvement claim. Status retains its existing unverified-provider-evidence classification and exit behavior; the new mode label does not certify resumability or provenance.

## No-op recording correction

Additional runtime tests exposed a remaining F1 edge: a proposal equal to the current gain has no charged AttemptId, but it can still be refused by existing static admission or evidence checks. `_rejection` previously attempted to construct REJECTED ActionFeedback without an AttemptId, violating its existing invariant and raising. It now records NOT_EXECUTED when there is no charged attempt; the refusal code/explanation remain intact. Permission/evidence checks are not weakened and no attempt is invented. Effectful proposal charge order is unchanged.

The initial test used a current gain of 2 dB outside that fixture's static permission. Its expectation of an admitted no-op was wrong, but the crash it uncovered was a product defect. Separate regressions reproduce permission-blocked and evidence-blocked no-op recording before the fix. A valid no-op after a retained change also stops without a second write.

## Tests and compatibility

`tests/unit/test_feedback_runtime.py` adds 25 cases: exact schema/type selection; refusal before provider/device construction; old-schema refusal; packet version and explanatory fields; unchanged ordinary-request hash; both diagnosis modes; two owned-runtime reopen/continue cycles with fresh current gain/history; CLI continuation after removal of the run file; status in both formats; final budget-blocked proposal; no-op; guard-rejection stop; and the two no-attempt rejection regressions.

Of the initial 20 cases, 12 failed before F2 implementation and eight compatibility/already-working library cases passed. Further cases were added for real audited-runtime edges. The two no-attempt regressions failed first and passed after the correction. Two CLI-status test expectations were corrected to preserve the established exit-4, single-object JSON behavior; no status refusal was relaxed.

One existing schema test is deliberately renamed from an unknown "schema 5" case to "schema 5 with single-trial criteria" and now pins `run.criteria`, since schema 5 is supported but that type mismatch remains invalid. No other existing version baseline needed updating. The focused run including F1, feedback records, ordinary exploratory interface, run-file tests and architecture passed 700 tests before formatting-only edits. A single full suite runs next; no result is assumed here.

## Limits and next step

All provider/FL transports in the tests are labelled doubles; rendered/exported audio in tests is synthetic numerical material. This does not show model behavior, real provider acceptance of a feedback packet or improved mixing decisions. No third write is allowed merely because a review call exists. No numerical guard, action bound, calibration profile, response option or new explanation-rejection condition was added.

F1 and F2 remain uncommitted for review. Actual comparison packaging still needs an honest declared audio route: a derived offline baseline with a reproducible mix recipe, or the already calibrated HT02 native path. HT03 still has no live calibrated scope. Old experiment artifacts remain frozen and source-pinned historical scripts may require their historical checkout even though ordinary packet bytes are preserved. No new run or call is authorized by implementation.


## F2 full suite outcome on 4 December 2026

One isolated run completed: **8,572 passed, 4 skipped**, no failures/errors, exit 0, 618.61 seconds. The 25 added cases account for the increase from F1. The full source/test tree matches its suite-start hashes exactly. Logs and pins are preserved in study evaluation/feedback-f2-review-v001. The earlier focused run passed 700 tests; final test assertion/format cleanup preceded the full run, which covers the final tree. No source edits followed the full suite. This supersedes pending-suite wording above. F1/F2 remain uncommitted for review; no actual study/audio/provider/live operation.


## Review corrections and reporting rules — 5 December 2026

Claude's independent review found no blocking defect and identified three small corrections. The parser now checks the packet schema label against the freshly projected payload, the feedback no-op text explicitly requires admission and an advertised control, and old run schemas point feedback criteria to schema 5. Packet 7 has not been committed or used live; its wording is amended in place. Prompt 7, response schema 4, permissions and numerical limits remain unchanged.

Nine of eleven new regression cases failed before these corrections; the two correctly labelled controls passed. Existing tests now check fresh measured values across feedback rounds, the final out-of-bounds stop, evidence-refused no-op recording and cut-only no-op behavior outside the advertised directional window. The broad targeted run passed 712 tests, including architecture, in 86.18 seconds. The earlier full suite (8,572 passed, 4 skipped) predates these corrections and is not claimed as a full run of this tree. Evidence is preserved in evaluation/feedback-review-corrections-v001.

### Final-state comparison, not stop-label comparison

Report RunOutcome, termination_reason, final_project_state and authoritative.sequence separately. They describe control flow and recorded state; they are not interchangeable measures of musical success. A feedback trajectory can retain an edit and later end as no change, attempt limit or rejection. Do not compare those outcome labels directly with the single-trial technically_accepted label as success rates.

The primary descriptive comparison uses the final verified selected audio state against the same initial baseline. Join private reference scores only after responses and run evidence are frozen. Report every proposed absolute gain and incremental change, attempted/retained/restored changes, final net gain, measured guards and final reference error. Do not select the best intermediate state. A positive authoritative sequence records prior acceptance, not necessarily a nonzero final edit or improvement. For restoration to last accepted, identify the actual authoritative state: sequence zero can mean the initial state, while a later sequence preserves an earlier edit. Unknown or unverified physical state remains unresolved; a last-known state is not confirmed current audio.

Count refusals by recorded reason, stage and underlying events, including NOT_EXECUTED records without an AttemptId. Group records by decision/action to avoid double counting. Do not count only REJECTED dispositions.

Before packaging, explicitly settle or disclose the post-rejection policy: ordinary single-trial exploratory rejection can continue, whereas feedback rejection ends after recovery. One possible matched design uses feedback criteria in both arms with different explicit decision/attempt budgets; that choice is not adopted here. Different opportunities/call budgets also prevent attributing an observed difference to feedback alone. Freeze the selected design before calls. The pre-existing ordinary offline feedback label restoration_failed can be misleading even after verified restoration; it is recorded as a limitation, not changed in this review correction.

No new runtime refusal, threshold or instruction favoring an action size follows from these reporting rules. The real audio route and actual experiment package remain undecided and unauthorized.
