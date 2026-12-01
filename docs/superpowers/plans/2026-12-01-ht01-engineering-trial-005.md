# HT01 engineering trial 005 — one bounded end-to-end run

Date: 2026-12-01. Status: **draft for review; planning only.** It authorizes no provider call, MIDI connection, installation, save, export, write or recovery. Source checkpoint: `eb8373f` (prompt 7, packet 6, response schema 4).

## 1. Purpose and what it cannot show

One complete pass through the existing path on real material: start inspection, one provider decision, admission, one fader write, manual export, verified import, measurement, guards, and acceptance or exact restoration. Every live step so far stopped before a write (`ht01-objective-003`: 0 commands).

This is an engineering trial with a prescribed objective. It does not test musical judgement, diagnosis, masking or improvement, and is not pooled with the exploratory observations (E2). A single outcome exercises acceptance **or** restoration, not both.

## 2. Inspected state (read-only, 2026-12-01)

| Item | Finding |
| --- | --- |
| Control scope | Only `HT01 Live Calibration v001`, insert 5 `Bass`, build 5654 / API 45, normalized 0.78–0.92, cuts of 0.1–3 dB. HT02 has no calibrated scope, and increases are refused everywhere. |
| Device script | Installed `Thesis Bridge v2` pair equals the repository pair (`b4b816b4…`, `7d5ddd6f…`). Which script is loaded in FL Studio is not known from disk. |
| Project | `HT01-engineering-trial-004.flp` (`f504b8ed…`) holds the calibrated title on disk; that was the cause of an earlier refusal. File contents were searched for the title only. |
| Start fader | Last live reading 0.9056249996647239 / 2.982499599456787 dB (2026-11-26 and later inspections). Not read today. |
| Baseline | `baseline-a`, `baseline-b` and the 2026-11-26 export: all five stems are byte-identical in the three sets. Master differs in 8 to 10 samples, by at most 1 LSB, with equal sample peak -1.6460879591875672 dBFS. Bass RMS -22.909727517251447, Kick RMS -19.150822738457514 dBFS; both exact dual mono. |
| Format | WAV PCM_16, 44,100 Hz, stereo, 1,365,677 frames, start 0.0 s |
| FL journal | `HT01-engineering-trial-001/journal/ht01-fl.sqlite` (`5c8f81c2…`): 6 inspections, 0 commands, 0 ledger entries; no recorded fader state |
| Runs | `ht01-observe-001`, `-002` and `ht01-objective-003` are terminal and stay unchanged |

Repeatable files are evidence for these exports only. They do not authenticate the project or prove the fader position. The Master difference is far below the guard's margin.

## 3. Proposed exact action

**Bass (t02), absolute application gain -0.5 dB, i.e. one cut of 0.5 dB, or nothing.** Admission policy and session permission are both `[-0.5, -0.5]` (equal bounds permit one exact setting), so no other amount can be executed. Model abstention, no change or an invalid answer ends the run without a write and is a valid result; no second call follows.

- **Fader:** 2.982499599456787 → 2.482499599456787 dB, normalized 0.90562 → about 0.88773, inside the calibrated range.
- **Why not -0.25 dB as in trial 003:** the projected Bass RMS at -0.25 dB equals the target exactly (margin 0.0), while a write counts as successful within 0.05 dB, so a correct run could fail by chance. At -0.5 dB the margin is 0.25 dB, five times that tolerance.
- **Not derived from a reference:** target and improvement are unchanged since 2026-11-26. The -0.5 dB follows from the tolerance and the existing 1 dB bound. Earlier documents and this log disclose approximate preparation facts about HT01 to the preparer; they were not used, and the choice is not blind.
- **Decision basis:** the approved objective `bass-target` (schema 2, `ADR-046`). A diagnosis is not expected: the saved analysis had zero candidates. No threshold changes.

## 4. Criteria and guards

| Condition | Value | Baseline | Projected at -0.5 dB |
| --- | --- | --- | --- |
| Target `bass-target` | Bass RMS ≤ -23.159727517251447 dBFS | – | -23.40973 |
| Improvement `bass-improvement` | at least 0.25 dB lower | -22.90973 | 0.5 lower |
| Guard `bass-change-guard` | change ≤ 1.0 dB | -22.90973 | 0.5 |
| Guard `kick-stability-guard` | change ≤ 0.1 dB, **on a fresh Kick export** | -19.15082 | 0 if unaffected |
| Guard `master-headroom-guard` | Master sample peak ≤ -1.0 dBFS | -1.64609 | about -1.708 |

Same conditions and values as trial 003, except that the Kick guard now reads a re-exported control stem (ADR-047), which trial 003 did not declare. The projections are linear arithmetic on the saved files (Master plus scaled Bass); they ignore processing and are predictions, not results. They stay out of the runtime inputs.

Budgets: 1 decision call, 1 attempt, 1 DAW write, 3 recovery operations (a rejected attempt used 2 in tests), 0 renders, 0 provider retries, 600 s active time without the export pause. Provider: claude-sonnet-4-6, temperature 0, 2,048 output tokens, 60 s.

## 5. Exports and the naming step

The runtime will require exactly three files, checked offline with this routing declaration:

| File | Content | FL file from a split export |
| --- | --- | --- |
| `01-stem.wav` | Bass (changed) | `<name>_Bass.wav` |
| `02-stem.wav` | Kick (control, must stay unchanged) | `<name>_Kick.wav` |
| `03-master.wav` | Master | `<name>_Master.wav` |

**Conflict to settle.** The printed instructions say "export into exactly this folder" and the R6 plan says not to rename. A split FL export writes six files under FL's names, and the import refuses any unexpected file. Proposed procedure, without a code change:

1. Export all inserts into a new **staging** folder outside every audio root and the workspace, with the recorded dialog settings (song selection, cut remainder, 32-point sinc, HQ for all plugins, dithering off, split mixer tracks, insert and master effects on, Master included).
2. Hash the six files. **Copy** (not move) the three required ones into the workspace under the required names; compare hashes.
3. Keep the staging folder as evidence. The attestation states the export, the copying, the mapping and the hashes.

Identical Kick bytes are expected and are reported, but prove nothing about a fresh export. Byte-identical Bass would contradict the write and must stop the operator before `continue`.

## 6. Smallest missing prerequisites

No code, device, calibration or threshold change is needed. A scratch run file with sections 3 to 5 passed the existing parser and `DawAgentRuntime.check` in memory (schema 2 and 3), with no MIDI, provider or store.

| # | Prerequisite | Who |
| --- | --- | --- |
| P1 | **Settled:** the owner approved all three points of section 12 in chat for offline preparation and rehearsal; recorded 2026-12-01T21:14:50Z | done |
| P2 | Baseline declaration: **settled** from earlier confirmations and file evidence, section 12; nothing needs repeating. The current live state is checked at gate B | done |
| P3 | **Done:** `test/HT01-engineering-trial-005/` (run `958704ce…`, tool `f6a892cf…`); `verify.py before-gate-b` checks package, source, `uv.lock`, device, project and journal; `verify.py immutable` is for after gate B, when the journal has an expected new inspection row and is recorded separately | done |
| P4 | **Done:** 23 rehearsed scenarios in throwaway copies; outbound request reviewed (section 13) | done |
| P5 | Commit and pin: HEAD, `uv.lock`, tool, run, device and project hashes | after review |
| P6 | Live state, only with authorization: project open, transport stopped, v2 script loaded, ports free | owner |

## 7. Operator sequence and authorizations

Each gate needs its own yes.

| Gate | Step | Live effect |
| --- | --- | --- |
| A | P3 to P5 | none |
| B | First `daw start` without confirmation; expected refusal (exit 4) that prints the fresh reading | one read-only MIDI inspection; inspect-ID row in the FL journal |
| C | `daw start … --accept-current-fader <exact printed text>`, only if the reading equals the declared start exactly | inspection, **one provider call** and, if admitted, **one write** in one command |
| D | After `SUSPENDED`: check the fader display, export (section 5) | manual export only |
| E | `daw continue` with export ID, operator and attestation | import, analysis, acceptance, or automatic recovery with MIDI reads and at most one restoration write |
| F | Any manual `daw recover` operation | only the one shown and authorized option |

Run ID `ht01-engineering-005`, never reused. Gate C authorizes the trial: the provider payload, the one write and the **existing automatic recovery wherever the coordinator invokes it**, in `start` or in `continue`. Gate E is a separate yes to continue with the exported files; it does not withhold or repeat the recovery authorization. Automatic recovery may reconcile an uncertain write, restore the journaled start reading once and inspect, within the recovery budget, and it needs no further question. It may therefore already have run before the operator sees a stop. Manual `daw recover` operations are outside it and stay with gate F.

The exact request depends on fresh run identities and cannot be frozen byte for byte beforehand; P4 reviews its content, and the runtime records the sent body.

## 8. Outcomes, recovery and stopping

| Event | Handling |
| --- | --- |
| Refused before C's write, provider failure, invalid answer, no change, abstention | Ends without a write; keep the record; no retry under this authorization |
| All conditions pass | `ACCEPTED: the latest candidate met the declared criteria`; the fader stays at the new reading |
| Any condition fails, including a Kick change beyond 0.1 dB | Candidate rejected; the runtime restores the exact start reading and checks both coordinates; report as a valid outcome |
| `continue` refused **before** continuation and the output says that the run "still awaits this export" (the preliminary file checks: names, missing or extra files, changed workspace) | Nothing was recorded. Correct the workspace copy from staging, then `continue` again under the same gate E; never edit the request file |
| Any other refusal, rejection or failure of `continue`, including an import rejected **after** continuation began (for example encoding, frames, hash, continuity) | Do not retry and do not change files. The attempt may have ended and automatic recovery may have run. Inspect the recorded outcome with `daw status` and treat it by the matching row; no second export under this authorization |
| Off-target or uncertain write, lost reply, restoration mismatch, terminal record not durable | **Stop.** Automatic reconciliation or restoration may already have been attempted; its recorded result, not the fader's look, says what happened. Do not touch the fader or project. `daw status`, then `daw recover` phase 1 (both read-only, no MIDI). Perform an option only after gate F. A write that lands on target but misses the dB change blocks this conversion until a separate review; a misplaced or unanswered write that was restored and resolved does not, but a later run still needs its own authorization |
| FL Studio closes between write and end | **Stop.** Reopening may show the old fader while the journal records the write; that is drift, not recovery. Status and phase 1 only |
| Unexpected dialog, transport movement, other fader change, doubt about files | **Stop**, same read-only steps |

Never edit stores, journal or request file; never move the fader by hand or undo in FL Studio; never use `restore_gain` as a boost.

**After acceptance.** The journal then records -0.5 dB as the latest state, and `daw recover` never restores an accepted edit. If FL Studio is closed without saving, the project reopens at the old fader and a later start is refused as unexplained drift. Recommended: the owner does one manual *Save As* to a new file `HT01-engineering-trial-005-accepted.flp` with the same title, after the run has ended, and records its hash. Alternative: leave it unsaved and accept that this journal cannot start another run until that is resolved. Do not create a new journal to get around it.

## 9. Keeping private information out

- Runtime inputs are only the six neutral copies; the tool file names only `inputs` and `daw-exports`.
- The reference exports, `private/`, the private source map, condition keys, injection records and evaluation results are not opened, copied or named. The projections in section 4 and this plan stay outside the roots.
- P4 checks the outbound text for paths, file names and such terms. Any evaluation against a reference happens later, outside the runtime, after the record is frozen.

## 10. Report

Pinned hashes; transcript and `status --json` at each gate; readings before and after; request, response and token use; staging and workspace hashes; every condition's value; acceptance or restoration; budget use; anomalies. Engineering completion is reported separately from musical quality; "accepted" means only that the declared checks passed.

## 11. Decisions requested

1. Is this the right trial (HT01, cut-only, prescribed objective)? An exploratory trial would use an action space that today's live path cannot execute upwards.
2. Exactly -0.5 dB, with unchanged criteria?
3. The staging-and-copy export procedure?
4. *Save As* after acceptance, or leave unsaved?
5. Gate A only, next.

## 12. Baseline and approvals: what is already on record

Reviewed 2026-12-01 in the research log, this project's Claude transcripts and the owner's turns in the local Codex transcripts of 26 to 30 November. Times are those of the transcript records that contain the turns, so a confirmation may be somewhat earlier; no declaration time is inferred. Quotes are the owner's words.

**Owner statements**

| Fact | Owner's words and context | Record |
| --- | --- | --- |
| Bass routing | Asked whether Bass feeds only the Master, with no sends, buses or Bass-driven effects (the Kick → Peak Controller → Bass EQ link can remain active): "Yes, Bass feeds only Master" | 2026-11-26; research log |
| Song selection | "it was full song, confirmed" | 2026-11-26, for that export |
| Render dialog of that export | Screenshot sent by the owner ("its ok"); settings transcribed in `HT01-engineering-trial-001/offline-check/README.md` | 2026-11-26 |
| Trial copy and exports | After written instructions to *Save As* `HT01-engineering-trial-004.flp` from the calibrated session and export six WAVs to `baseline-a` and `baseline-b`: "saved. baseline-a and -b created as well you can checl" | by 2026-11-30 10:26 UTC |
| Same settings in A and B | "the two projects were savbed with the idefntical rendering and project settings" | same |
| Dithering | Asked whether it was enabled or disabled in both exports: "disabled" | same |
| Objective | Bass statement and target approved for trial 003, recorded 2026-11-29T13:54:59Z; intent, cuts up to 1 dB and the three guards approved 2026-11-26; fresh Kick control approved 2026-11-30 | research log, ADR-047 |

**File evidence (no declaration)**

- All five stems of A and B are byte-identical to each other and to the 2026-11-26 export. Bass level and Bass processing, including the Kick-driven EQ, therefore produced the same exported audio. This is strong evidence for an unchanged fader, routing effect and render configuration at export, not proof of them.
- Master equals the sum of the stems within -98.9 dBFS RMS. This shows that the exported files are consistent with each other; it does not establish the complete project state, for example a mute or solo that applied to all of them.
- File dates: project 2026-11-30 10:57, A 11:00, B 11:01 local; names carry the trial-004 prefix.
- Last live fader reading: equal to the declared start at the `ht01-objective-003` start, 2026-11-29.
- Codex noted a doubled extension on 2026-11-30; the file on disk now has a single `.flp`. Hash pinned in section 2.

**Not settled by any record, and not needed from the owner:** the state of FL Studio now. The owner has since opened HT02 (2026-12-01), so the trial-004 project has to be opened again. Gate B reads title, insert, build and fader; a difference stops the trial.

**Owner decisions (P1), open when this was written; all three approved afterwards, for offline preparation and rehearsal only**

1. Exactly -0.5 dB or no action. Earlier approval covers cuts up to 1 dB, not this exact amount. It includes that this is an engineering demonstration of the loop, not a claim that Bass should be lowered; Codex asked this on 2026-11-30 and no answer was found.
2. The unchanged objective and guards for trial 005, reusing the recorded approval with its own time, 2026-11-29T13:54:59Z.
3. The staging-and-copy export step and *Save As* after acceptance. Codex supports both; no owner approval was found.

## 13. Rehearsal (2026-12-01)

Exactly `run.json` through `daw start` and `daw continue` with a simulated FL host behind the reviewed device script, scripted replies, exports computed from the neutral copies and a copy of the real FL journal; sockets blocked. This is contract behavior, not a live run or evidence about FL's rendering or the model.

- **Accepted:** one write (2.4825 dB), three staged and copied files, acceptance, no second call. A later start with the project back at its old fader is refused as unexplained, as section 8 says.
- **Rejected and restored exactly:** Kick ±0.2 dB, Master above -1 dBFS, Bass without the cut, 24-bit files (after continuation began). A Kick change of 0.05 dB stays within the guard.
- **No write:** no change, abstention, invalid answer, timeout, -0.25, -1.0, 0.0 and +0.5 dB.
- **Files:** six FL-named files are refused before continuation with "still awaits this export" and nothing recorded; corrected files then succeed.
- **Write failures:** lost reply, misplaced write, misplaced restoration, off-target dB; automatic recovery ran inside `start`. The first rehearsal showed that the draft wrongly said any off-target write blocks the conversion; section 8 is corrected.
- **Prechecks:** another fader reading and an empty title are refused before any provider call.
- **Outcome words:** a rejected candidate prints `LIMIT REACHED: decision_call_limit`, and an uncertain, restored write prints `FAILED: render_failed`; the recorded lines decide.
- **Outbound request:** 29,314 bytes in the rehearsal; no path, file name, project name, projection or private term. "Reference" and "hidden" occur only in fixed prompt and glossary text. Only the objective proposal, no change and abstention are offered, with bounds [-0.5, -0.5].

- **Provenance:** the added producer statement is assistant-drafted and owner-approved in substance; `captured_at` is the time this snapshot was assembled, not the audio-export time (2026-11-30).
- **Simulated Master** (baseline Master plus scaled Bass) is adequate for contract rehearsal, not proof of FL rendering.

Open: P5 (review, commit, pin HEAD) and every live gate B to F.
