# HT02 wider calibration and explicit development-case sessions

Date: 2 December 2026. Status: proposed specification; not implemented. No installation, project edit, MIDI write or live calibration is authorized by this file. Keep the current Bass-down fader unchanged until the owner performs a separately specified next step.

## Problem and evidence

Trial002's approved single read-only inspection matched title `HT02 Live Calibration v001`, insert5 Bass, build5654/API45. Its normalized start is 0.6958750002086163, read-back -3.035006284713745 dB. Evidence: study live/HT02/exploratory-trial-002/start-inspection-001.json. The existing production range [0.80,0.995] excludes this start. Do not change the prepared mix to fit that range.

Trial001 is terminal, technically accepted, and separately saved. Its original journal/session and conversion must remain interpretable. Its last retained fader is normalized 0.8540000002831221 / 1.5347195863723755 dB. The owner deliberately opened another saved project. This is a declared case transition, not unexplained drift within a running trial.

## Proposed scope and identity

Create a new neutral title `HT02 Live Calibration v002`, still insert5 Bass, build5654/API45. The owner changes the title on a disposable Bass-down copy and saves it separately; fader, audio, routing and effects stay unchanged. A fresh read-only inspection must verify the new title and exact start before calibration. Any changed reading requires a revised plan, not an automatic adjustment.

Keep v001 title, plan, conversion, profile declaration, historical logs and existing wire bytes unchanged. Proposed new identifiers: plan `ht02-mixer-cal-v2`, conversion wire ID `fl-mixer-h125-ht02-v2`, profile selector `ht02-live-calibration-v002`. Production conversion remains derived from exact title/insert. Never put two conversion choices under the same title/insert or let the caller choose a conversion independently. The new title gives the closed mapping an unambiguous entry and permits old run records to retain their original meaning.

## Proposed range and action space

New normalized operating interval [0.58,0.995]. Under the existing H curve, its endpoints are approximately -6.579032 and +5.452969 dB. Curve arithmetic is a hypothesis before calibration, not evidence that these values are calibrated.

From the measured Bass-down start, a -3 dB request would target approximately normalized 0.5973163, and a +3 dB request approximately 0.7987779; both fit. An unchanged version's actual start must still be inspected rather than inferred from the reference audio. The old Bass-up start retains its existing asymmetric boost ceiling. Preserve per-direction limits of 0.1–3.0 dB and current tolerances. The range is an execution capability, not a balance rule, extra musical constraint or instruction to take a particular action.

## Calibration sequence, proposed for review

Pin the fresh title-matched Bass-down start in a new digest-bound plan. Proposed primary points, in order:

`0.58, 0.60, 0.64, 0.68, 0.695875, 0.72, 0.76, 0.80, 0.84, 0.88, 0.92, 0.96, 0.98, 0.99, 0.995`.

Staging points: 0.56 and 1.00. For each primary p visit `[0.56, p, 1.00, p]`: 60 probe writes, followed by one exact planned restoration and a final inspection. Playback stopped throughout. Staging points do not grant production range. The 1.00 visit momentarily reaches the existing fader maximum; this is calibration, not an audio trial. The actual wall time includes the existing 0.5-second connection settle where connections are opened.

Use the existing evaluation criteria unchanged: normalized target error <=1e-6, primary curve error <=0.01 dB, repeat visits agree within 1e-6 dB, fresh initial and final readings equal the pinned start exactly, correct command/reply chains and no replayed/unknown outcomes. No tolerance tuning. Interpolation remains an H assumption; one sampled session does not establish drift reliability. Restore the Bass-down start, not trial001's retained fader.

Reuse the single persistent HT02 calibration guard for the entire scope, independent of plan version/digest/run ID/log. A new v2 identifier must not bypass an unresolved v1 calibration. No retries, override, recovery writer or new general recovery framework. Old evaluated evidence remains accepted under its original evaluator/plan, not reinterpreted as wider calibration.

## Case sessions without resetting history

For this small known development study, use explicit named sessions per separately saved case project, rather than adding a generic rebase command or weakening drift checks. The case-session choice is declared in the reviewed package before starting; it is not a fallback when a command is refused.

- Preserve `live/HT02/journal/ht02-fl.sqlite`, session `ht02-live-session-001`, as trial001's authority. Do not edit, truncate or replace it.
- Proposed trial002 authority: `live/HT02/journal/ht02-case-session-002.sqlite`, session `ht02-case-session-002`.
- Proposed trial003 authority: `live/HT02/journal/ht02-case-session-003.sqlite`, session `ht02-case-session-003`.

Before creating either new authority, record the owner-selected project-copy hash/title, prior terminal result and all existing HT02 command/ledger states. A suspended, unresolved or uncertain prior operation blocks the transition; preserve it for reconciliation instead of making a new session. Trial001 is already terminal, but inspect the actual retained records at preparation time. Keep that cross-session audit with the new package. No source condition label or reference enters provider inputs.

A different saved project may intentionally have a different fader; this transition must be visible in the evidence. Within each case session, retain the existing exact-start confirmation, journal/profile matching, drift refusal, unresolved-command handling, duplicate protection and recovery. No silent session key change, generic force flag or journal discovery/reset mechanism is added. A new journal is for a declared different case, not a way to continue an uncertain old one. If review finds existing unresolved-history checks insufficient for this explicit small-study procedure, stop and specify the narrow missing check before live launch.

## Implementation sequence

Increment W1: introduce the new digest-bound calibration plan, table selection and operator-helper plan option, retaining old plan/digest/wire behavior. Support the new scope's read-only inspection and probe path only. Test malformed plan values, order, cross-plan replies, new plan guard reuse, replay/uncertainty and exact restoration. Pin protocol copies and snapshot hash. Run affected checks and one isolated full suite with named failures retained.

After code review/commit, separately authorize installation, owner reload, one fresh inspection and the 61-write calibration. Evaluate independently from stored evidence. A failed result grants no wider production capability. Owner approval of the sampled range is required before W2; the specification alone does not grant it.

Increment W2: add the new literal two-way profile/conversion using accepted v2 evidence. Preserve the v001 declaration, stored records, default selection and command bytes. Add the new explicit selector to schema2 tool configuration. No core profile-record redesign, decision prompt/packet/schema change, gate relaxation, new threshold or numeric target. Test both directions, range endpoints, subminimum and out-of-range refusal, exact restore and journal separation. Do not claim live boost/recovery validation based on simulation.

After review/commit, separately authorize the device protocol update and reload. The first actual agent trial can exercise the new production path; do not make a separate fixed cut/boost live demonstration a default prerequisite. Continue trial002 only after its new baseline/session package is reviewed and rehearsed.

## What stays fixed

The follow-up order remains Bass-down then unchanged. Same prompt7, screened mode, direction-neutral intent, guard-only criteria, Bass-only editing, fresh Kick control, Master peak limit, budgets and Claude configuration. No reference or condition key is provided to any decision source. Passive no-change and screened-fixed-cut baselines stay pinned. No adjustment of these policies in response to the next answer.

The next live step, after W1 exists and its installation is authorized, is one fresh inspection of the owner-renamed v002 copy. Until then, only implementation/review work can proceed. Reference/listening evaluation of future candidates remains post-run, separate from technical acceptance.

## W1 implementation status (2026-12-03)

Implemented tests first; uncommitted for review. Nothing installed, reloaded or run live; no MIDI, provider call or project edit. W2 and the case sessions are not implemented. The specification text above is unchanged; only this section was added.

- **Plan.** `ht02-mixer-cal-v2` in the shared protocol: title `HT02 Live Calibration v002`, insert 5 `Bass`, build 5654 / API 45, start normalized 0.6958750002086163 / -3.035006284713745 dB, range [0.58, 0.995], the 15 primary points above, staging 0.56 and 1.00, sequence `[0.56, p, 1.00, p]` (60 probes, then one exact restoration). Digest `3e67adb14395dc696f3cce34f76ef75cfbc6e5e26f2470a202a8e715ee014570`, reconstructed independently from this specification. Same tolerances and hypothesis as v1.
- **Start.** The pinned start is trial002's read-only reading taken under the v001 title. The fresh inspection of the renamed v002 copy must equal it exactly, or the run stops before any write; a different reading needs a revised plan.
- **Selection.** A third `SCOPED_PLANS` entry. The operator helper gains `--plan ht02-v2`, with its own digest. The default stays `ht01`.
- **Guard.** `ht02-v2` checks and arms the existing `HT02_GUARD_PATH`. Its record kind stays `ht02_calibration_guard` and names the v2 plan ID and digest. An unresolved v1 attempt blocks v2, and the reverse. The HT01 guard is independent.
- **Unchanged.** The runner, evaluator and device script were already plan-generic and needed no code change. HT01 and HT02 v1 plan identities, digests, conversions and command bytes are unchanged. The v002 title has no conversion, so `set_gain_db` and `restore_gain` stay refused there. The source and device protocol copies are byte-identical; the snapshot pin moved deliberately from `61d0dd01...` to `449dcf85...`.
- **Limit.** The device's in-memory uncertainty latch is keyed by plan ID. Within one FL session, an uncertain v1 write does not block a v2 probe at the device. The persistent scope-wide helper guard does block it. W1 does not change the device latch.
- **Next steps.** Each needs separate authorization: device protocol installation and owner reload, one fresh inspection of the v002 copy, then the 61-write calibration and its independent evaluation.


## Live W1 evidence — 3 December 2026

After installation/reload and an exact v002-title read-only start check, owner authorized one 61-write calibration. Run ht02v2cal20261203a completed with H_accepted, 15 points/two visits each, 60 probes plus exact restoration. Independent saved-log computation agrees: primary curve error <=2.3942e-6 dB, repeat difference0, target error <=4.4704e-10 normalized. Final inspect equals the pinned start exactly; scope guard released. Evidence under live/HT02/calibration-v002-001. Owner adoption of [0.58,0.995] is still pending. W2/profile production extension and case sessions remain unimplemented; no wider production permission follows from this entry.


## Owner adoption — 3 December 2026

Owner adopted the sampled normalized range [0.58,0.995] and authorized tests-first W2 implementation for review after accepted live evidence and independent recomputation. This supersedes pending-adoption statements above. Installation and live execution remain separately unauthorized. See calibration-v002-001/owner-range-approval.json for the receipt-time record.

## W2 implementation status (2026-12-03)

Implemented tests first after calibration `ht02v2cal20261203a` (repository evaluator `H_accepted`, independently recomputed) and the owner's approval of normalized [0.58, 0.995]; recorded in ADR-056 (Proposed). Uncommitted for review. Nothing installed, reloaded or run live; no MIDI, provider call or project edit. The text above is unchanged; only this section was added.

- **Conversion.** `fl-mixer-h125-ht02-v2`, selected only by the exact v002 title and insert 5 `Bass` (build 5654 / API 45). Range [0.58, 0.995], compared exactly. Two-way, with the same 0.1–3 dB magnitude limits as HT02 v1.
- **Profile.** `ht02-live-calibration-v002`, appended to the profile names and selectable explicitly in tool schema 2. Limits, tolerances, no-op behaviour, the sub-minimum refusal and recovery equal the v1 profile's; only the title, conversion and ranges differ.
- **Unchanged.** The v001 declaration, the stored encodings and bounds of the existing profiles, HT02 v1 and older command bytes, schema 1 and the default selection, prompts, the decision schema, thresholds and guards. Pins were captured from 0ec7697 before the change.
- **Not implemented.** The case-session journals of this specification. Each trial package must still declare its own journal authority.
- **Evidence.** The new test file has 76 tests, and five mutants were all caught. The affected suites plus architecture tests passed, 1642 in all. One isolated full suite: 8510 passed, 4 skipped, exit 0; its log is retained at study `live/HT02/w2-review-001/full-suite.txt`.
- **Next steps.** Each needs separate authorization: the device protocol update and owner reload, then the reviewed trial002 baseline and session package.
