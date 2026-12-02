# HT01 engineering trial 006 — repeat of trial 005 after the transport fix

Date: 2026-12-02. Status: **draft for review; planning only.** It authorizes no provider call, MIDI connection, installation, save, export, write or recovery. Source checkpoint: `e1f8d95` (ADR-054 settle time at `df8e3d9`; prompt 7, packet 6, response schema 4 unchanged).

## 1. Why a new trial

Trial 005 (`ht01-engineering-005`) ended at gate C with `execution_preparation_failed`. One provider call admitted Bass −0.5 dB, and then the reply to the inspection before the write was lost, so nothing was written. Its run ID is spent, and its package and records stay unchanged. The probes, ADR-054 and one read-only check through `df8e3d9` followed (research log, 2026-12-02). That check got a reply, and the reading equalled the declared start exactly.

## 2. What stays exactly as in the trial 005 plan

Everything in `2026-12-01-ht01-engineering-trial-005.md` applies unchanged except the items in section 3. That covers:

- the purpose and its limits;
- the exact action: Bass −0.5 dB or nothing, with policy and permission at [−0.5, −0.5];
- the criteria and guards;
- the export procedure, staging and naming step;
- the outcomes, recovery, stopping rules, private-information rules and report.

`run.json` is byte-identical to trial 005's (`958704ce…`). The objective approval keeps its time, 2026-11-29T13:54:59Z. The producer statement keeps the time its approval was recorded for trial 005, 2026-12-01T21:14:50Z. Both labels inside the file that name trial 005 stay as they are: the checkpoint `baseline-a-005` and the snapshot time. No declaration is new or re-dated.

## 3. What changes

| Item | Trial 005 | Trial 006 |
| --- | --- | --- |
| Run ID | `ht01-engineering-005` (spent) | `ht01-engineering-006`, never reused |
| Package | `test/HT01-engineering-trial-005/` | `test/HT01-engineering-trial-006/`; `tool.json` changes only the store, inputs and exports paths |
| Source pin | `eb8373f`, checked at `fc3ac96` | `e1f8d95`, which includes the settle time |
| FL journal pin | `5c8f81c2…` (6 inspections) | `2b988f0e…` (10 inspections, 0 commands, 0 ledger entries) |
| MIDI exchange | send right after opening | 0.5 s wait after opening, once per connection |
| Accepted project file (recommended Save As) | `HT01-engineering-trial-005-accepted.flp` | `HT01-engineering-trial-006-accepted.flp` |

The project `HT01-engineering-trial-004.flp` (`f504b8ed…`), the FL journal and its session key, and the device files (`b4b816b4…`, `7d5ddd6f…`) are the same files as before.

## 4. Gates

The gate sequence A to F and its authorizations are those of the trial 005 plan, section 7, with the new run ID. Each gate needs its own yes. The read-only check does not replace gate B: gate B tests the `daw start` refusal path and its exact printed reading.

Lost replies remain possible after ADR-054. If an inspection times out, the trial stops as before, without a retry, and trial 006's run ID is then spent as well.

## 5. Rehearsal (2026-12-02)

`rehearse.py` is trial 005's with only the run ID and the later-run labels changed. Its results are in the research log entry for this preparation. It uses a simulated FL host and provider, so it shows contract behaviour only. It is not evidence about the live bridge, FL Studio's rendering or the model.

Open: review, commit, and every live gate B to F.
