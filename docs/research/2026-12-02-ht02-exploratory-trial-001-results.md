# HT02 exploratory trial 001: completed live engineering case

Date: 2 December 2026. Run: `ht02-exploratory-001`. Source commit: `2da4eb9471b74b116c5919a0be5d62dc32139485`. Documentation only; no new execution is authorized here.

## Result and supported claim

The exploratory agent-to-DAW loop completed: measured starting audio, one Claude decision, admission, a live FL Studio Bass gain write, owner-performed export, fresh candidate verification and retention. The terminal outcome is `technically_accepted`, with `accepted_edits_retained`. Both declared guards passed. No automatic recovery was required.

This supports a working end-to-end engineering path for this development case. It does not establish independent fault detection, correct balance, perceptual improvement, reliability or generalization. The retained candidate is not the reference mix. No private/reference comparison or listening evaluation was performed in this trial record.

## Frozen design and inputs

The owner elected to skip the separate fixed cut/restore/boost/restore demonstration. Its helper remains unrun. This trial was therefore the first live HT02 production `set_gain_db` use. S1 had already calibrated sampled bidirectional probe points and exact restoration; S2 production controls had been tested in simulation. This trial demonstrates a production cut live; it does not demonstrate a production boost live or live recovery after a failed candidate.

The owner-selected starting project was the calibrated `HT02 Live Calibration v001`, insert 5 `Bass`, build 5654 / scripting API 45. It was not assumed to be the earlier neutral `case-001`. Routing was declared as Bass to Master only, with an incoming Kick Peak Controller link to Bass EQ. The declaration and fresh exports do not prove routing independence or complete project identity.

Six new starting WAVs and `ht02-start.flp` were preserved. Runtime inputs are neutral copies in `inputs/`; source filenames and the FLP remain outside that audio root. All six WAVs are PCM_16 stereo, 44,100 Hz, 1,365,677 frames (30.967732426303854 seconds). Snapshot capture time records preparation, not export time. Non-header render settings rely on the operator's export declaration.

Run schema 4 uses guard-only `ExploratoryCriteria`, no targets, improvements or objective approvals. Standard production prompt 7, packet 6 and response schema 4 were used with screened diagnosis mode; no E2 temporary wording override was used. The existing direction-neutral public intent permits increasing, decreasing, no change or abstention. Only Bass may be edited; other tracks are protected.

Policy permits application gain [-3,+3] dB relative to this baseline, intersected with the calibrated normalized range [0.80,0.995] and directional limits. From this start the upper usable gain is about +2.418 dB. The protocol statement discloses that nonzero changes below 0.1 dB magnitude are not executed, as a technical limit rather than a musical minimum. No direction or amount is prescribed.

Guards are fresh Kick RMS change <= 0.1 dB and Master sample peak <= -1 dBFS. There is no Bass target or Bass change guard. Budgets: one decision, one attempt, one DAW write, three recovery operations, 600 seconds active time and no provider retry. Provider configuration: claude-sonnet-4-6, temperature 0, maximum 2,048 output tokens, 60-second timeout.

## Preparation and offline evidence

Parser, typed records, profile, input hashes/headers and production preflight passed. Source, lock, installed device pair, baseline project and configuration/input pins were recorded before execution. Installed files matched the repository.

Six asserted offline scenarios passed using scripted provider replies, fake FL Studio and disposable stores: retained cut, retained boost, Kick guard rejection with restoration, Master guard rejection with restoration, no change and abstention. Network connections were blocked. Candidate Master audio was synthesized as the baseline Master plus the scaled Bass difference; this tests contract behavior, not FL rendering. Gap and out-of-range behavior were covered by the existing source tests, not separate scenarios in this package rehearsal. No full source suite was rerun for package-only preparation.

## Live sequence, including unsuccessful invocations

1. The first start timed out on its fresh inspection. No provider call or fader write occurred and no run store was created. FL Studio's subsequent log showed an ok inspection followed by repeated invalid type messages with the same ID, consistent with reply feedback. The owner corrected MIDI routing and reloaded the bridge. This is diagnostic evidence, not proof of the complete timeout mechanism.
2. The resumed start passed its fresh checks, made one provider call and admitted an exploratory Bass proposal of -1.5 dB. The live write was confirmed and the run suspended for manual export. There was no second model decision.
3. The owner exported six candidate WAVs. They were found beside the starting exports in `baseline-export/`, rather than the suggested staging folder. Originals and project pins remained unchanged. All six were copied to `staging-after/`; Bass, Kick and Master were hash-checked into the exact required workspace filenames. No original was moved or overwritten.
4. The first continuation invocation omitted `.env` loading and refused for a missing credential before verification. A corrected invocation loaded the credential privately and completed verification without another provider call.
5. The run terminated with technical acceptance and retained edits. The owner then used Save As to a separate accepted FLP. Original `ht02-start.flp` remains hash-identical.

## Measured result

| Quantity | Starting value | Candidate value / change |
| --- | ---: | ---: |
| Live fader normalized | 0.9074999997392297 | 0.8540000002831221 |
| Live fader dB | 3.03476881980896 | 1.5347195863723755 |
| Achieved fader change | — | -1.5000492334365845 dB |
| Bass whole-clip RMS | -23.507973923147834 dBFS | -25.00802253973097 dBFS |
| Bass RMS change | — | -1.5000486165831362 dB |
| Fresh Kick RMS change | — | -1.3340109461523753e-8 dB |
| Master sample peak | -6.012121738240401 dBFS | -6.471598390299914 dBFS |

Fresh Kick bytes differ from baseline, although the RMS difference is negligible. Neither identical nor differing bytes alone proves freshness; the operator declaration and export provenance remain relevant. Clap and Hi Hat are byte-identical; Chords remains silent. These additional files were inspected outside the runtime's required Bass/Kick/Master candidate coverage.

Terminal usage: one decision call, one attempt, one DAW write, zero recovery operations, one acceptance, 40.312 seconds recorded active time. The write and export were independently measured stages; arithmetic expectations were not used as acceptance substitutes.

## Evidence and saved project

Package root: `C:/uni/Bachelor-Thesis/test/development-data/house-mixing-study-v001/live/HT02/exploratory-trial-001/`.

- `run.json`, `tool.json`, `inputs/`: actual runtime configuration and neutral inputs.
- `baseline-verification.json`, `pre-live-pins.json`: baseline provenance and pre-execution pins.
- `rehearse.py`, `rehearsal-result.json`: labelled simulation and six asserted results.
- `live-start/`: original timed-out start and its recorded zero-call/zero-write outcome.
- `live-start-2/`: successful start console, selected recorded events and consistent SQLite snapshots.
- `export-check.json`, `staging-after/`, `exports/c63109265c4345aa9032c2a6f1a2db68/`: export provenance and exact imported files.
- `live-continue/`: missing-credential refusal.
- `live-continue-2/`: successful continuation console, verification records, final result and consistent SQLite snapshots.
- `completed-evidence-hashes.json`: recorded execution-artifact hashes.
- `saved-project.json`: owner-reported Save As, file location and hashes.

Saved accepted project: `baseline-export/ht02-exploratory-001-accepted.flp`, SHA-256 `206bdd0a4438a931042901ed31a745448586d10ac338ff567649675bb78dc8f2`.

Starting project: `baseline-export/ht02-start.flp`, SHA-256 `a2eac55fed3bf9e2cf1eab57be746cbe6231010ec6911f535a8db1a51d1b217c` (unchanged). File presence and hashes were verified; saved parameters were not independently decoded.

## Remaining evaluation

Preserve this outcome before evaluating against the separate reference under the study protocol. Report direction/amount relative to that reference and any listening evidence separately from technical acceptance. This is one known development composition with a non-blind owner, not held-out validation. Do not select another call or tune a rule because the answer is undesirable. No additional live operation is needed to document this completed trial.


## Subsequent informal owner listening feedback

After completion, the owner reported that the result sounds better because Bass is less loud, is close to the reference, but still has slightly too much Bass. This is a non-blind subjective owner judgement. Controlled comparison conditions and level matching were not documented; no independent listening validation or numerical reference comparison is established. This later feedback supplements, rather than changes, the technical outcome and the earlier statement that no listening evaluation had been performed at completion. Local record: owner-listening-feedback-001.json. No further gain change is authorized by this feedback.


## Subsequent offline reference-level comparison

After the result and owner feedback were recorded, a descriptive whole-clip sample RMS comparison used the owner-approved original reference exports identified by private/projects/HT02/README.md. Bass RMS: reference -26.635858499 dBFS; starting mix -23.507973923 dBFS; candidate -25.008022540 dBFS. The candidate reduced the positive reference gap from 3.127884576 to 1.627835959 dB, approximately 47.96% of the absolute dB gap. This supports movement towards the reference in this metric, not full reference recovery or that percentage of musical improvement. Kick RMS is effectively unchanged. Equal format/frame geometry was checked; temporal alignment and perceptual similarity were not independently validated. This is post-hoc descriptive evaluation, not a prespecified success test. Full six-role values, formulas, source paths and hashes: evaluation/ht02-exploratory-001-reference-v001/comparison.json. No reference information was added to runtime inputs and no further live action occurred. Earlier pending-evaluation statements describe the report state before this follow-up.
