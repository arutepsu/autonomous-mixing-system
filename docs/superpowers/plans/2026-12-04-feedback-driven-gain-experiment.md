# Feedback driven gain experiment specification

Date: 4 December 2026. Status: draft for review. The owner authorized this specification, not implementation, provider calls, rendering, installation or live control. This is a separate development experiment; the completed HT03 proposal-only batch stays frozen.

## Purpose and expected limits

Test whether Claude uses measured consequences of a gain change to decide whether to stop, reverse direction or adjust the amount further. A larger correction is allowed, but not required. The experiment must not tell the model to recover a hidden 3 dB preparation offset or select an answer for agreement with the reference.

HT03 already permitted absolute application gains from -3 to +3 dB. The observed -1 and -1.5 dB choices were not caused by a 0.25 dB execution limit. In the Bass-down case, the proposed direction was wrong; making that cut larger would worsen the reference-level error. Both direction and amount therefore remain outcomes to evaluate.

Fresh level measurements can confirm the effect of gain. They do not establish which level is musically appropriate. Without an explicit target, runtime reference or listening feedback, repeated measurements may reinforce the same mistaken judgement. This experiment tests that possibility rather than promising convergence to 3 dB.

## Proposed configuration

| Setting | Proposal |
| --- | --- |
| Editable control | Bass gain only; other tracks protected |
| Total application gain | -3 to +3 dB relative to each case's initial exported input |
| Maximum retained or attempted changes | Two attempts total, including rejected attempts |
| Maximum decisions | Three, including the initial decision |
| Last decision | Review after two changes; no third change is executed |
| Provider | Existing claude-sonnet-4-6 configuration, temperature 0, 2048 output tokens, 60 second timeout |
| Retries | None |
| Technical guards | Existing Master sample peak <= -1 dBFS and Kick RMS change <= 0.1 dB from the initial state |
| Musical target or minimum improvement | None |
| Minimum step | No new musical minimum; existing controller-specific execution limits are disclosed where applicable |

These are proposed run settings, not hard-coded numerical policy. They reuse the existing budget mechanism. A proposal at an exhausted execution budget remains a recorded proposal; it cannot execute. No successful outcome is defined as using all available calls or reaching a bound.

Application gain is an absolute coordinate. From 0 to -1.5 dB, then to -3 dB, the total change is -3 dB and the second increment is -1.5 dB. Requesting -3 dB twice does not compound to -6 dB. Never clamp a requested value or silently split it into smaller operations. Live controller calibration may narrow the advertised interval or limit the change between consecutive states.

## Measurement and decision sequence

1. Measure the actual initial audio and check the initial guards. Build the first packet from that state, with the direction-neutral producer intent and the real available budgets.
2. Claude may propose a cut, boost, no change or abstention. No change and abstention finish normally. A zero-gain proposal at the current gain is recorded as a no-movement proposal, not silently rewritten as a different response type; it finishes without rendering or spending another call on identical evidence.
3. For an admitted nonzero proposal, apply the chosen absolute gain through the selected real executor, render/export fresh audio and run the existing verification. A failed or inconclusive verification follows existing recovery and finishes this experimental trajectory; no replacement attempt is generated after failure.
4. A passing candidate may be retained technically, without a musical-success claim. If a change and decision budget remain, the next packet contains its current measurements plus existing decision history: prior action, measured before/after observations, guard results and technical disposition. Historical observations remain historical. No invented judgement such as "improved" is added.
5. Claude chooses again from the same absolute total bounds. It may keep the current state, abstain, reverse or adjust further. A second nonzero change follows the same measurement and guard path.
6. If two changes are technically retained, allow the third decision to review the resulting measurements. No third execution is available. Record a further proposal as budget-limited, not convergence. Finishing the budget never means that the mix is correct.

The full request history is recorded. Do not send the private reference, preparation amounts, condition labels, scoring errors, recommended answer, private fader readings or reference-based coaching. Analysis, detector settings, guard values and public intent are fixed before calls. The masking model's existing coverage limitations remain visible.

## Small implementation scope

The existing exploratory acceptance branch in `core/loop/acceptance_flow.py` returns `EXPLORATORY_CANDIDATE_RETAINED` whenever targets are not configured. Raising budgets alone will therefore not provide feedback rounds. Add an explicit opt-in continuation policy with a stored, validated meaning. Default exploratory runs must still finish after one retained trial.

Reuse existing history, verification, budgets, controllers, resume and recovery paths. Do not create a general agent framework, extra agent, balance detector, automatic reference target or new explanation-rejection gate. Do not change the prompt merely to encourage a larger number. The run's protocol statement must honestly describe multiple possible trials and their absolute gain coordinate.

The implementation design must specify how the opt-in survives reopen, and how the final review call is reached when the attempt budget is exhausted. If the current loop cannot do that, make the small explicit change and test it; do not pretend another provider call occurred. Any changed model-facing or stored contract gets an appropriate new version; old runs are preserved, not reinterpreted.

A rejected candidate restores the state before that attempted change, preserving any earlier accepted edit. Guards continue to compare Kick against the initial state, not a moving baseline. An unresolved execution stops further writes and decisions under the existing rules. No added automatic recovery or speculative retries are introduced.

## Actual audio and scope

Feedback must come from newly rendered or exported audio, not arithmetic presented as an observation. Scripted feedback is suitable for software tests only.

For an offline experiment, gain is applied after the effects baked into the exported stems. This is not equivalent to changing HT03's native Bass insert before its downstream processing. Use the existing renderer and declare the exact mix recipe. Check the zero-gain reconstruction against the supplied Master before any calls. HT03's common Master trim means that raw summation of its split stems cannot simply be assumed to reproduce the Master. If reconstruction is incompatible, report the mismatch and choose an explicit recipe/new baseline before freezing requests; do not manufacture a Master as baseline plus scaled Bass and call it a native export.

For native FL feedback, fresh Bass, Kick and Master exports are required after each actual change. HT03 has no registered calibrated scope; HT02's scope must not be used by renaming HT03. The already working HT02 controller can support a separate operational pilot without another fixed-gain demonstration. A native HT03 experiment needs its own control integration before dispatch. Choosing the first real execution route is a review decision, not authorization supplied by this specification.

This separates implementation from study preparation: complete the opt-in loop and simulated checks first, then select and freeze one honest audio route. Do not mix offline and native outcomes into one comparison.

## Tests before implementation

- Default single-trial exploratory behavior is unchanged.
- Two technically retained changes lead to current measured observations and prior history in the next calls, then the third review call; no third execution.
- Smaller first steps can reach -3 or +3 dB total. Absolute gains do not compound; out-of-range proposals are refused, not clamped.
- A valid boost, cut or reversal is possible. No change, abstention and an exact no-op stop normally without manufactured feedback.
- Directionally mistaken proposals are not blocked by a new reference-aware rule: reference agreement is evaluated later.
- Guard failure or uncertainty after the second change restores the preceding retained state and ends the trajectory. The initial Kick baseline remains fixed.
- Zero budgets, provider failure, failed export and unresolved execution never produce an extra decision or write.
- Restart/resume retains the opt-in, current state, history and spent budgets and does not resend a prior call or write.
- Existing objective, screened and single-trial exploratory regressions remain intact.

Use simulated providers and synthetic WAVs for these contract tests. Test both directions without claiming that synthetic cases validate musical decisions. Run affected suites, architecture checks and one isolated full suite after implementation. No live connectivity demo is required by this specification.

## Evaluation and comparison

Use all four HT03 conditions if the chosen audio route supports them, with the same frozen mapping. Compare the final reference-level error with the initial error and the earlier one-shot proposals descriptively. The earlier batch differs in budgets and feedback availability; this is a development comparison, not a controlled estimate of the effect of feedback.

Freeze the reference predictions and model-facing configuration before new calls. Per condition, report every proposed absolute gain and its incremental change, measured states, technical outcomes, stopping reason, whether direction reversed, and the final measured Bass offset from the private reference. Report wrong-direction growth, oscillation and no movement as outcomes. Never choose the best intermediate state after scoring or describe an arithmetic projection as a measured result.

Also compare the frozen H-step and no-change alternatives using the same public evidence where applicable. Apply the existing four descriptive reasoning categories. Keep zero-movement proposals distinct from formal no_change. Do not pool technically accepted states with musical improvement, or pool HT02/HT03 conditions as independent songs.

The reference is only an evaluation norm chosen by the owner. It remains hidden from the model. Approaching it does not by itself establish audible improvement. No threshold, prompt or detector change is selected from these results alone.

## Next deliverable

Review this specification, select the real audio route, then implement the opt-in loop tests-first. Prepare a new run package and honest model-facing request examples after the implementation review. Provider and live execution authorization follows only after that concrete package is ready. This document does not authorize implementation or execution.


## Review corrections and reporting rules — 5 December 2026

Claude's independent review found no blocking defect and identified three small corrections. The parser now checks the packet schema label against the freshly projected payload, the feedback no-op text explicitly requires admission and an advertised control, and old run schemas point feedback criteria to schema 5. Packet 7 has not been committed or used live; its wording is amended in place. Prompt 7, response schema 4, permissions and numerical limits remain unchanged.

Nine of eleven new regression cases failed before these corrections; the two correctly labelled controls passed. Existing tests now check fresh measured values across feedback rounds, the final out-of-bounds stop, evidence-refused no-op recording and cut-only no-op behavior outside the advertised directional window. The broad targeted run passed 712 tests, including architecture, in 86.18 seconds. The earlier full suite (8,572 passed, 4 skipped) predates these corrections and is not claimed as a full run of this tree. Evidence is preserved in evaluation/feedback-review-corrections-v001.

### Final-state comparison, not stop-label comparison

Report RunOutcome, termination_reason, final_project_state and authoritative.sequence separately. They describe control flow and recorded state; they are not interchangeable measures of musical success. A feedback trajectory can retain an edit and later end as no change, attempt limit or rejection. Do not compare those outcome labels directly with the single-trial technically_accepted label as success rates.

The primary descriptive comparison uses the final verified selected audio state against the same initial baseline. Join private reference scores only after responses and run evidence are frozen. Report every proposed absolute gain and incremental change, attempted/retained/restored changes, final net gain, measured guards and final reference error. Do not select the best intermediate state. A positive authoritative sequence records prior acceptance, not necessarily a nonzero final edit or improvement. For restoration to last accepted, identify the actual authoritative state: sequence zero can mean the initial state, while a later sequence preserves an earlier edit. Unknown or unverified physical state remains unresolved; a last-known state is not confirmed current audio.

Count refusals by recorded reason, stage and underlying events, including NOT_EXECUTED records without an AttemptId. Group records by decision/action to avoid double counting. Do not count only REJECTED dispositions.

Before packaging, explicitly settle or disclose the post-rejection policy: ordinary single-trial exploratory rejection can continue, whereas feedback rejection ends after recovery. One possible matched design uses feedback criteria in both arms with different explicit decision/attempt budgets; that choice is not adopted here. Different opportunities/call budgets also prevent attributing an observed difference to feedback alone. Freeze the selected design before calls. The pre-existing ordinary offline feedback label restoration_failed can be misleading even after verified restoration; it is recorded as a limitation, not changed in this review correction.

No new runtime refusal, threshold or instruction favoring an action size follows from these reporting rules. The real audio route and actual experiment package remain undecided and unauthorized.
