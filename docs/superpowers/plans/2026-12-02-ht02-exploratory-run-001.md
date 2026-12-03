# HT02 exploratory end-to-end run 001 — completed

Date: 2026-12-02. Completed under owner authorization; technically accepted and saved separately. The preparation sections below are historical and are superseded by this completion record where they describe pending work. Source S2 commit 2da4eb9471b74b116c5919a0be5d62dc32139485. Location: test/development-data/house-mixing-study-v001/live/HT02/exploratory-trial-001/.

## Owner decision and change from the parent plan

The owner agreed to make the next live work the exploratory end-to-end trial, skipping the standalone four-write demonstration. Its 21-case offline helper remains unrun and preserved. S1 exercised bidirectional probes and exact restoration; S2 gates/wire/device/controller/journal were tested offline. HT02 production set_gain_db has not been demonstrated live: the first agent trial will exercise that path. No new code or safety framework is introduced.

The selected starting project is the owner's calibrated open HT02 development copy, title HT02 Live Calibration v001, insert 5 Bass. It is not assumed to be the old neutral case-001. A fresh export becomes this trial's baseline. The parent plan's earlier selection-by-case-ID and requirement to match that older packaged case are superseded for this trial; no mismatch is silently resolved by selecting another condition. Preparation/reference labels stay outside runtime inputs.

## Current evidence and remaining baseline

S1 run ht02cal20261202a passed its sampled points, exact restoration and independent evaluation. Approved operating range [0.80, 0.995]; interpolated values rely on H. After S2 installation/reload the fresh inspection matched build 5654 / API45 and the pinned start normalized 0.9074999997392297 / +3.03476881980896 dB. It establishes identity/fader, not project contents or routing. Routing declaration: Bass feeds only Master; Kick Peak Controller drives Bass EQ. No other dependency is established from screenshots alone.

Fresh baseline export is still needed. The expected neutral FLP filename was not located under private/projects/HT02; record the actual saved path from the owner, not a guessed case mapping. Do not reopen or alter the active project just to infer it. Export full-song split WAVs with the agreed baseline settings into exploratory-trial-001/baseline-export/. Inspect hashes, format, duration and initial guards afterwards; do not predeclare success or change guards to fit the result. No second repeated baseline is required unless an actual inconsistency warrants it.

## Proposed frozen run settings, to be approved with the package

- Schema 4 / ExploratoryCriteria; no targets, improvements or objective approvals.
- Standard production prompt 7, packet 6, response 4. Diagnosis mode screened, existing measurements and rules unchanged. This is not identical to E2's temporary no-hypothesis interface: production screening may produce candidates and normal coverage. Do not monkeypatch the prompt or declare all hypotheses/diagnoses absent artificially.
- Direction-neutral E2 intent, copied with its original provenance: balanced house mix, clear Kick, audible/supportive Bass; increasing, decreasing, keeping state and abstaining all valid.
- Bass only; application-gain origin zero at the new baseline. Policy [-3,+3] dB intersected with current verified state and calibrated window. Current nominal headroom about +2.418 dB. No prescribed magnitude or target. Protected other tracks.
- Separately attributed trial-protocol text: changes under 0.1 dB magnitude are not executed by this control path; it is an engineering verification limit, not a minimum useful/audible step. The advertised interval includes this gap. Exact no-op sends nothing. Freeze wording before the request.
- Proposed guards: Master sample peak <= -1.0 dBFS and fresh Kick RMS change <= 0.1 dB. No Bass level target or delta guard. Required fresh Bass, Kick control and Master exports, plus any actual declared dependencies.
- One decision, one attempt, one DAW write, three recovery operations, no provider retry, 600 s active time. Manual FL export does not consume an offline renderer call. Stop at terminal result or suspension; no second model call under this authorization.
- Same model/settings as the reviewed experiments: claude-sonnet-4-6, temperature 0, max 2048 output tokens, 60 s.
- New run ID ht02-exploratory-001 and create-only stores/workspace. Reuse fixed authoritative HT02 journal live/HT02/journal/ht02-fl.sqlite, session ht02-live-session-001; it is currently absent because the standalone check never ran. If history appears, inspect and preserve it rather than reset or switch journals.

## Package and offline review

After the baseline, copy only selected files to a neutral inputs folder and record provenance/hashes separately. Keep references, FLPs, source maps, condition labels and evaluation outside the input root. Build the ordinary tool/run files with HT02 profile; check initial guard eligibility and prepared policy; review the real request for technical/private paths and labels. A calibrated fader is local control state, not provider evidence.

Reuse the trial-006 composition and operator workflow, not another executor. Rehearse boost, cut, no-change, abstention, gap/out-of-range refusal, candidate guard failure and exact recovery with simulated transports. Do not rerun the full source suite for package-only changes unless code changes or failures justify it. Pin source, installed device, source project, input/config and rehearsal evidence before live authorization.

## Later live operation

Review the complete package before authorizing a call/write. The start path performs its existing fresh inspections; no extra repetitive probes are added here. The owner authorization must include the first production HT02 write and existing automatic recovery on failure. A normal suspension leads to manual staging export, truthful attestation and separately authorized continuation. No-change, abstention and refusal are valid results, not triggers for another call. Save As after final retention remains an explicit operator step, never automatic.

Technical retention means guards passed, not diagnosed-fault correction or improved mixing. Freeze the complete result before separate private/reference evaluation. Preserve unsuccessful results and the fact this is one known development composition; do not pool it as held-out validation or prompt reliability evidence.


## Completion record — 2 December 2026

Fresh baseline and saved starting FLP verified; schema-4 package passed production preflight and six asserted simulations. Owner authorized the live start and continuation. Claude freely selected -1.5 dB Bass; one production cut was confirmed. Fresh candidate exports passed Kick RMS and Master peak guards. Terminal result: technically_accepted / accepted_edits_retained, one call, one write, zero recovery. Owner saved a separate accepted FLP; original starting project unchanged. The standalone four-write helper remains unrun; live boost and failed-candidate recovery were not demonstrated here.

The full result, unsuccessful invocations, export-location deviation, evidence paths, hashes and limits are in [the trial report](../../research/2026-12-02-ht02-exploratory-trial-001-results.md). The six package rehearsal scenarios did not separately exercise gap/out-of-range refusal; those remain existing source-test evidence. Preparation-time claims that baseline or journal are absent are historical: both now exist. No musical improvement or reference recovery is claimed.
