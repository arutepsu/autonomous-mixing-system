# HT01 before/after comparison, version 1

- **Status:** Draft, 2026-11-30. Frozen when the owner approves it. The approval, date and this file's SHA-256 then go in the research log. Nothing is implemented or run by this document.
- **Purpose:** say exactly what may be reported after one HT01 correction attempt, before any candidate exists.
- **Basis:** the accepted [P1 method](2026-11-20-p1-diagnosis-method.md), section 7; [ADR-046](../../decisions/0046-objective-driven-proposals.md); [ADR-047](../../decisions/0047-control-stems-in-daw-exports.md).
- **Not included:** new metrics, thresholds, conditions, detectors, records, adapters, or a reporting framework. No field is sent to the decision maker.

**Author limitation:** the drafting assistant has seen private HT01 details. None is used here; no value or threshold is chosen. The fields are the recorded measurements plus two fixed arithmetic summaries of recorded evidence.

## 1. Scope

- One run, one attempt. **Before** is the attempt's before state. **After** is the candidate assessed in `ATTEMPT` mode, whether accepted, rejected or inconclusive.
- Sources: the completed run's store, its `evidence/` and `plans/` files, read-only and from copies. Audio is not reopened and nothing is re-measured.
- One report per completed attempt. Every row below appears, including unfavourable, unchanged and unavailable ones.
- The report is made after the run ends. It changes no verdict, acceptance, recovery or later decision.

## 2. Section A — Engineering outcome

Copied from records. No interpretation.

| Row | Record |
|---|---|
| Objective approval, proposal and admission | `ObjectiveApprovalSet`, `ReadyForAdmission`, `AdmittedAction` |
| Requested absolute gain | `DawCorrectionPlan.requested_gain_db` |
| Fader before and after, achieved change | `DawWriteConfirmed` |
| Export and import | `DawImportVerified`, or the recorded rejection code |
| Control stem bytes identical or different (Kick) | `daw_identical_control_tracks`; a fact, not proof of a fresh export |
| Bass and Kick stem RMS, before and after | persisted `audio.sample_rms_dbfs@1` |
| Master sample peak, before and after | persisted `audio.sample_peak_dbfs@1` |
| Every condition's status and the verdict | `VerificationResult` |
| Attempt disposition and termination | `CorrectionAttempt`, `TerminalSnapshot` |
| Restoration, if any | `DawRestoreConfirmed` and the rollback record |

Bass RMS conditions largely restate that the requested level change reached the export. A `PASS` is not independent evidence of improvement.

## 3. Section B — Model change on the same support

Pair Bass (masker) to Kick (target) only, as configured.

**Section B does not assess the main low-frequency Kick/Bass region.** Model band 0 is never assessed, as masker or target cells. It is not one frequency range: in the model's mapping it is FFT bins 0 to 3, bin 4 with weight 0.056, and bins 465 to 512 (bin spacing 44100/1024 Hz). Model thresholds include spreading between partitions, so Bass energy in band 0 can still influence thresholds in the configured bands; that does not make band 0 assessed. A configured band with no frozen cell is not assessed either. Not assessed means neither a detected fault nor an all-clear. This paragraph is printed with the section, together with the run's own configured bands and frozen cells per band.

**Preconditions.** All must hold, otherwise every row in section B is `unavailable`, with the reason:

1. Both states have the three persisted `p1.experimental.*` observations, each with its evidence reference, and each evidence file's SHA-256 equals its reference.
2. Both evidence files have the same `prepared_digest`, `support_digest`, `geometry_digest`, `policy_digest`, frozen `cells` list, `profile`, `analyzer`, `specification` and `noise_reference_sha256`. The `prepared_digest` equals the run's plan.
3. The source hashes in each file equal the corresponding state's Bass and Kick artifacts.
4. Both files state `comparison_available: true`, and `margin_db` is finite at every frozen cell.
5. Recomputing support size, robust count and longest run from the stored margins reproduces the persisted scalars exactly. A mismatch is reported as an integrity failure.
6. The run declared Kick as a control stem, so that both tracks' after files are from the same export.

Evidence from another run, or from another prepared plan, is never compared. If a fresh baseline is adopted, its own support applies and trial 003 is not a "before".

**Rows.**

| Row | Source | Type |
|---|---|---|
| Frozen cell count | `p1.experimental.support_cells@1` | persisted |
| Robust exceedance cells: before, after, difference | `p1.experimental.robust_exceedance_cells@1` | persisted |
| Longest same-band robust run: before, after, difference | `p1.experimental.longest_robust_run_seconds@1` | persisted |
| Transitions: robust to not robust, not robust to robust, unchanged robust, unchanged not robust | `margin_db` at the frozen cells, the plan's recorded deadband | derived |
| Median over frozen cells of (after margin − before margin), in dB | `margin_db` at the frozen cells | derived |

Formulas for the derived rows: a cell is robust if its margin is strictly greater than the recorded `margin_deadband_db`. `margin_db[k][b]` is indexed by call `k` and band `b`. The median is the ordinary median, the mean of the two middle values for an even count. No cell is dropped, added, weighted or grouped by band or time.

The robust fraction may be shown as count/frozen cells. The report never states whether it lies above or below the diagnosis minimum as a result, and never says "candidate appeared" or "candidate disappeared".

**Interpretation limits, printed with the section:**

- The support, screens, deadband and diagnosis minimum are uncalibrated. No difference is called significant, sufficient or an improvement.
- Lowering a masker is expected to lower its model threshold, so a fall in margin is largely a consequence of the action. The same model cannot also validate the action. A count can stay unchanged although margins fall.
- The change includes any change in the fresh Kick export. It may be attributed to the Bass only if Kick's control bytes are identical; even then it is a model change and proves neither routing independence nor a fresh export.
- Bands outside the configured region, the other direction and other pairs are not assessed.

## 4. Section C — Perceptual claims

This section contains only: "No perceptual evidence was collected. This report supports no claim about audibility, masking reduction, Kick clarity, Bass weight, balance or mix quality." A listening result would need its own, separately approved protocol.

## 5. Permitted and forbidden wording

| Permitted | Forbidden |
|---|---|
| "The approved objective-driven change was executed and the declared criteria passed / failed." | "The Bass imbalance was detected / corrected." |
| "Robust model-exceedance cells changed from X to Y on the same frozen support." | "Masking was reduced." |
| "The comparison was unavailable because …" | Treating unavailable as zero or as no change |
| "The candidate was rejected and the fader restored to the recorded reading." | "The project was restored", or "failed" for a legitimate rejection |

## 6. Outcomes without a comparison

| Case | Report |
|---|---|
| No proposal, abstention, or refusal before a write | Section A as far as recorded; B: "no candidate" |
| Import rejected, or candidate analysis failed | A with the code and recovery; B: "no after measurement" |
| P1 unavailable after the export | A complete; B unavailable with its recorded reason; persisted `unavailable` values shown as such |
| Rejected or inconclusive, then restored | A and B describe the measured candidate; the authoritative state is the restored one |

## 7. Records: what exists and what is missing

**Sufficient; no new record is needed.** The evidence files keep the full margin grid, frozen cells, deadband and flags, and the trace keeps the observations, evidence references, verification and recovery. Checked 2026-11-30:

- Recomputing trial 003's baseline evidence gives its persisted 1931 cells, 448 robust and 0.09142857142857143 s exactly.
- In a throwaway simulation (synthetic files, simulated FL and provider) an accepted and a rejected candidate both kept observations and evidence on the same support and reproduced their scalars; a silent Kick kept an explicit `unavailable` reason.

| Item | State | Handling in version 1 |
|---|---|---|
| Any real HT01 after state | Missing: no HT01 write has occurred | Specification only |
| Master RMS or loudness | Not declared or measured; only the sample peak is | Not reported |
| Bass peak, spectra or any "Bass weight" measure | Not measured | Not reported |
| Reverse direction (Kick to Bass) margins | Not measured | Not assessed |
| Band 0 cells | Margins are in the raw evidence grid, but band 0 is outside the supported region and the frozen cells | Not assessed; the raw margins are not reported or used |
| Chords, Clap and Hi Hat after the change | Not re-exported | Unknown; seen only through the Master peak |
| Audio after a restoration | Not exported | Only the fader reading and retained files are evidence |
| Fresh-export or project authentication | Not obtainable from these records | Operator declaration only |
| Who knew what when intent and approval were written | Not recorded as evidence | Stated limitation; no independence claim |
| Listening evidence | None | Section C |

None of these is proposed for addition here.

## 8. Change rule

After approval, a changed row, formula, precondition or wording rule is a new version with its own log entry. A version written after its candidate was measured is labelled post hoc. Version 1 applies to HT01 as a development engineering case and is not evaluation evidence.

## Open questions

- Whether the three `p1.experimental.*` jobs are still configured in the write-trial run file. Version 1 needs them; check at preparation.
- Section B is unavailable without the Kick control (precondition 6). Confirm that this is intended.
