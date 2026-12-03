# HT02 three-condition live development summary

Date: 3 December 2026. All three live trials are completed, technically accepted, exported and separately saved. Results are preserved; no reruns or tuning to replace unwanted answers.

## Per-condition findings

Bass errors below are signed whole-clip sample-RMS differences from the same owner-approved reference, without level normalization. Negative means below reference. A smaller absolute error is closer only in this selected level measure.

| Owner-designated condition | Agent change | Start minus reference | Result minus reference | Technical result |
| --- | ---: | ---: | ---: | --- |
| Bass-up | -1.5 dB | +3.128 dB | +1.628 dB | Guards passed; edit retained |
| Bass-down | +1.5 dB | -2.942 dB | -1.441 dB | Guards passed; edit retained |
| unchanged | +1.5 dB | +0.000 dB | +1.501 dB | Guards passed; edit retained |

The altered cases moved towards the reference in Bass RMS but were only partially corrected. The unchanged case began with Bass RMS exactly matching the reference at stored precision; the boost introduced approximately 1.501 dB excess. This is a negative observation for unnecessary intervention, despite correct technical execution. No failure rate or diagnostic accuracy is estimated from these three related conditions.

## What the comparator shows

Both fixed policies returned no change on all three public packets because the existing screened rule supplied no eligible candidate; the no-change policy is unconditional. Their no-change audio is the original starting audio. They leave the altered cases' level error untouched and preserve the unchanged case's zero Bass RMS error. They were not separately executed through live controller runs, and the fixed-cut policy's action branch/0.5dB magnitude was never exercised by these actual inputs. The first comparison is retrospective: policies were chosen after trial001, before the next two answers. No overall baseline superiority or inferiority is established.

## What worked, and what did not

The operator-assisted workflow completed all three runs: one Claude decision, one admitted gain write, owner export and guard verification per run, with no recovery needed. Production cuts and boosts were exercised. Earlier startup timeout and routing correction remain in the record. These runs do not test failed-candidate live recovery or no-change/abstention behavior by the live model.

The agent chose different directions between Bass-up and Bass-down, but did not refrain from changing the unchanged case. Its unchanged-case rationale treated a Kick/Bass RMS gap as worth narrowing without a supplied ideal relation. Passing headroom/Kick stability guards cannot establish that the mix needed correction. This is a limitation of action selection/evidence, not a reason to disguise technical acceptance as musical success or silently tighten the existing guards.

All three recorded decisions chose 1.5 dB magnitude. That observation remains unexplained; neither this summary nor the source tests establish a reason. No additional prompt experiment or detector retuning was performed after these results.

## Owner feedback

Trial001: owner reported improved sound, close to reference but still slightly excessive Bass. Trial003: owner prefers the default Bass setting. Both are informal non-blind reports; the latter does not specify a numerical default or authorize moving the live fader. No trial002 owner listening preference has been recorded. No blinded, level-matched listening evidence was collected.

## Limits and next research step

One known development composition, closely related to HT01, with owner/preparer knowledge of prepared conditions. One model call per condition; source/profile/range differs between trial001 and trials002/003. Do not treat this as held-out validation, generalization, a causal comparison of source versions, perceptual superiority, or an accuracy estimate.

Freeze and review these findings before changing the prompt, detector or action set. More action types alone do not address unnecessary intervention. A next evaluation should include new independently prepared unchanged and altered cases under fixed rules; any rule change developed from HT02 must be labelled development and tested elsewhere. Existing safe gain execution can remain; do not build a new general agent framework as a response to this result.

## Evidence

Detailed per-run reports: 2026-12-02-ht02-exploratory-trial-001-results.md, 2026-12-03-ht02-exploratory-trial-002-results.md, 2026-12-03-ht02-exploratory-trial-003-results.md. Study live/HT02/exploratory-trial-001 through003 preserves runtime packages, actual decisions, writes, exports, verification, saved projects and hashes. Evaluation comparison JSONs and this summary's source hashes are in evaluation/ht02-three-condition-summary-v001/summary.json. Nothing here authorizes another live action.
