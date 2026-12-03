# HT02 exploratory end-to-end trial — readiness and minimal staged plan

Date: 2026-12-02. Status: **draft for review; planning and read-only inspection only.** It authorizes no code change, provider call, MIDI connection, installation, calibration, save, export or write. Source checkpoint: `cceb944`.
Parent: `2026-12-01-exploratory-mixing-evaluation.md` (E3 and E4). Predecessor in practice: HT01 trial 006 (accepted, prescribed −0.5 dB).

## 1. Question and limits

HT01 trial 006 showed that the loop can execute and verify a **prescribed** action live. This trial asks whether the same loop works when the agent **chooses**: a bounded Bass gain, no change, or abstention. The choice is followed by FL Studio execution, manual export and guard-only verification.

Limits, fixed now:

- **One case, one development composition.** HT02 is closely related to HT01, and the owner knows the condition mapping. Nothing here is independent validation.
- **Technical retention means only that the declared guards passed.** It is not improvement. Musical quality and movement towards the reference are judged separately, after the run's records are frozen, outside the runtime.
- **Valid outcomes:** no change, abstention, a refusal and a restored candidate all count. None of them is a failure of the trial.

## 2. Readiness (read-only inspection, 2026-12-02)

Sources:

- the public study README, runtime README and evaluation README;
- `evaluation/offline-analysis-v001` and the public E2 results;
- the FL adapter (`protocol.py`, `profile.py`, `calibration.py`, `controller.py`), core DAW admission and records, and the run-file loader.

Nothing under `private/` was opened or listed. One attempt to list `private/` was blocked by the session's permission check before anything was shown.

| Item | Status | Evidence | Missing / unknown |
| --- | --- | --- | --- |
| Exploratory decision route | **ready** | ADR-052: run-file schema 4, `ExploratoryCriteria`, `ProposeExploratoryAction`, `technically_accepted`; DAW path tested with a cut and a refused boost | — |
| Prompt / packet / schema | **ready, unchanged** | prompt 7, packet 6, response schema 4; the fader reading is not sent (trial 006 request checked) | — |
| Transport | **ready** | ADR-054 settle time; trial 006: every inspection replied | Lost replies remain possible |
| Runtime inputs | **ready (public)** | `runtime/cases/case-00N/inputs`: six neutral WAVs each; public roles Kick, Bass, Clap, Hi Hat, Chords (silent), Master | — |
| Saved public analysis | **ready** | `evaluation/offline-analysis-v001/case-00N` (e.g. case-001: Bass RMS −29.58, Kick RMS −24.34 dBFS) | Must be re-verified against current input hashes |
| Producer intent and guards | **approved for E2 (proposal-only)** | E2 manifests: direction-neutral intent; Master peak ≤ −1.0 dBFS; Kick change ≤ 0.1 dB | Confirmation that they also apply to a live trial |
| HT02 FL project for a case | **unknown (private)** | Projects are under `private/projects`; the case↔project mapping is private | The owner opens it; Claude never learns the mapping |
| Project title, Bass insert index/name, build, API | **unknown** | A filename number is not an insert number (runtime README) | One read-only inspection after the owner names title and insert |
| Bass fader start | **unknown** | — | Same read-only inspection |
| Routing: Bass → Master, sends, sidechain (e.g. Kick keying Bass), dependents | **unknown** | — | Owner declaration (`DawControlledRoutingDeclaration`) |
| Calibrated HT02 scope | **missing** | Exactly two literal profiles exist (ADR-044); the HT01 scope binds title "HT01 Live Calibration v001", insert 5, range 0.78–0.92 | A new calibration and profile (sections 3 and 4) |
| Boost capability | **missing** | Refused in five places: `DawControlProfile` cut limits, `daw_cut_rejection` (`delta > 0`), protocol `DB_CUT_RANGE` (−3.0, −0.1), and the same checks in the device script | A reviewed bidirectional extension (S2) |
| FL journal | **missing** | ADR-044 refuses a journal that records another scope (`incompatible_scope`); the HT01 journal records HT01 writes | A new journal with its own session key, legitimately empty for the new scope |
| State-matched native baseline | **missing** | Packaged inputs are exports of the private condition project | A fresh export from the trial project copy, compared to the packaged inputs |

## 3. Calibration required for cuts and boosts

**HT01 evidence does not transfer.** The conversions are scoped by exact title, insert, build and API. HT01 calibrated the curve H(v) = 20·log10((11^(1.25·v) − 1)/10) for normalized 0.78–0.92 only, around that project's start.

**What a new calibration shows, and what it doesn't:**
- Live probes in both directions around the HT02 start test conversion accuracy and repeatability over the whole proposed range. HT01's design already approaches each point from above and below.
- They do not show that the production write path can boost. That needs the bidirectional command, device checks, journal lineage and recovery after an upward write (S2), plus its own live check.
- `restore_gain` writes upwards only to a journaled reading. Exact restoration does not establish boost capability and must not be used as a boost.

**Range depends on the unknown start.**
- With a start reading of s dB, a ±3 dB space needs normalized [H⁻¹(s − 3), H⁻¹(s + 3)], with calibration points beyond both ends, as HT01's staging points 0.76 and 0.94.
- Example: a start of 0.0 dB (normalized 0.80) needs about 0.697–0.906.
- The fader's top is H(1.0) = +5.59 dB, so the largest possible boost is 5.59 − s dB. HT01's start of +2.98 dB would allow only +2.61 dB.
- The bounds are computed from the real start and never widened. If +3 dB doesn't fit, the advertised space is asymmetric, and that must be declared before the trial.

**Re-use:** HT01's procedure carries over unchanged:
- a pinned plan digest;
- fixed primary and staging points;
- a fresh initial inspection equal to the recorded start;
- every write journaled before dispatch;
- a stop on an unknown outcome;
- exact restoration and a persistent restart guard;
- acceptance criteria of 0.01 dB H error and 1e-6 repeatability.

Failure means HT02 stays unsupported. There is no tuning and no fallback.

## 4. Minimal staged plan (each stage reviewed; each live step separately authorized)

### S0 — owner preparation and one read-only inspection (no code change)

1. The owner selects the case project privately (section 7) and makes a **disposable copy** with a **neutral title** that does not encode the condition, e.g. `HT02 Live Calibration v001`. The title becomes a source constant and a committed record, so it must carry no label.
2. The owner states the Bass insert index and name, and declares the routing: sends, sidechains, anything the Bass fader affects besides Master, and whether Kick depends on Bass.
3. After authorization: **one read-only inspection** with the existing reviewed check script, adapted only in title and insert. It records title, insert, build, API and the start reading.

The start may reflect the private preparation. It goes into the trial records only, never into a provider request (checked in S3).

**S0 status (2026-12-02):**
- **Inspection:** complete after five read-only attempts.
  - Attempts 1–2 timed out because FL Studio's MIDI ports were swapped.
  - Attempts 3–4 saw the copy still carrying a condition-naming working title. The title is recorded only in those attempts' S0 files.
  - Attempt 5 matched: `HT02 Live Calibration v001`, insert 5 `Bass`, build 5654, API 45. The start is in the S0 records and the S1 specification.
- **Range consequence:** the fader maximum leaves at most +2.555 dB of boost, so ±3 dB does not fit. S1 proposes about −3.0 to +2.4 dB.
- **Routing (owner, 2026-12-02):** Bass → Master only; Kick's Peak Controller modulates the Bass EQ. A declaration, not proof that no other signal can change an export.

### S1 — HT02 calibration (code change, then live)

Specification: `2026-12-02-ht02-calibration-spec.md` (draft for review).

- **Software:** an HT02 plan constant set, with a digest, beside HT01's. The runner and evaluator are generalized to take the plan, with HT01's plan, digest and behaviour byte-identical. The device script accepts probes of the HT02 plan only. Tests first: the existing HT01 calibration tests unchanged, plus the HT02 plan's scope, order, digest and restore.
- **Points:** primary points across [H⁻¹(s − 3), H⁻¹(s + 3)] within [0, 1], with staging points outside, fixed only after S0.
- **Live, each separately authorized:** device installation with backup and hashes; reload; a fresh inspection; the pinned probes plus exact restoration.

### S2 — HT02 profile and bidirectional write (one increment, one new ADR)

- **New ADR:** extends ADR-044 to three literal profiles. The HT02 profile is the only bidirectional one, with change magnitudes in [0.1, 3.0] dB in either direction inside the calibrated range. HT01 and the bridge-test profile keep their cut-only meaning and wire bytes.
- **Changes:**
  - `set_gain_db` accepts a signed change for the HT02 conversion only;
  - the device recomputes and checks it the same way;
  - `daw_cut_rejection` and `daw_gain_bounds` become direction-aware for the HT02 profile only;
  - schema-2 tool configuration accepts the third name.
- **Not changed:** recovery stays exact restoration to the journaled reading, in either direction.
- **Tests first:**
  - simulated boosts and cuts at both bounds;
  - a refused out-of-range or wrong-scope change;
  - drift, lost replies and replay;
  - exact restoration after a boost;
  - cross-scope journal refusal;
  - HT01 bytes and behaviour unchanged.
- **Live symmetric check (no provider), each separately authorized:** installation, then one bounded boost with exact restoration and one bounded cut with exact restoration on the calibration copy. This is the evidence that the write path works upwards.

### S3 — baseline and trial package (offline)

- **Baseline:** the owner exports the trial copy at its start with the HT01 export settings. Claude compares it to the packaged `case-00N/inputs`: hashes, format and frames. A mismatch stops the trial. The comparison is only against public inputs, never references.
- **Package:** derived from trial 006's structure in a create-only folder. It contains:
  - a schema-4 run file and a new FL journal and session key;
  - the HT02 profile name;
  - inputs copied from the verified baseline;
  - `prepare.py`, `verify.py` and `rehearse.py` adapted, with the same create-only, pin and hash discipline.
- **Rehearsal:** with the simulated host and the bidirectional device script. It covers boost, cut, no change, abstention, out-of-range answers, guard failures with restoration, lost replies and the pre-checks.
- **Outbound check:** no path, file name, title, fader reading or label in the frozen request.

### S4 — live trial (gates B to F as in trial 005/006)

- **Gate B:** a read-only first start.
- **Gate C:** one provider call and, if admitted, one write, including automatic recovery.
- **Gate D:** the manual export, with staging and hash-checked copies.
- **Gate E:** `daw continue`.
- **Gate F:** manual recovery only.

No retries. After the run is frozen, the private evaluation (section 9) follows.

**Decided (owner, 2026-12-02): two-way writes.** The reason is the direction-neutral trial design: the agent must be able to choose a boost, a cut, no change or abstention, and a cut-only profile would limit that. Earlier E2 answers proposing boosts are not the reason and do not show that a boost is correct.

Scope of the decision:
- both directions for the new HT02 profile only; existing profiles keep their behaviour and wire bytes;
- the range is approved only after calibration; ±3 dB is a proposal, and every target stays inside the verified range;
- tests cover boosts, cuts, boundaries, uncertain replies and exact restoration;
- reference information and condition labels stay outside runtime inputs.

This approves the design direction only, not implementation, calibration or live writes.

## 5. Proposed first-run settings (for review; nothing frozen)

| Setting | Proposal | Source |
| --- | --- | --- |
| Run file | schema 4, `ExploratoryCriteria`, no objective approvals | ADR-052 |
| Diagnosis mode | `screened`: no interaction hypothesis, matching the latest E2 condition (hypothesis withheld) | E2 no-hypothesis / prompt 7 |
| Producer intent | the E2 direction-neutral intent, unchanged, with its recorded approval time | E2 manifests |
| Protocol statement | separately attributed: one live exploratory trial; bounds are calibrated capability; no hidden reference or condition | new wording, owner approval |
| Adjustable track | Bass (t02) only; Kick, Clap, Hi Hat and Chords protected | E2 |
| Gain permission | [−3.0, +3.0] dB application gain, minimum magnitude 0.1 dB, intersected with the calibrated range; 0.0 means no change | E2 space; profile limits |
| Guards | Master sample peak ≤ −1.0 dBFS; fresh Kick RMS change ≤ 0.1 dB; **no Bass RMS guard** | E2-approved values |
| Required exports | Bass stem, Kick control stem, Master, plus any dependents the owner declares | ADR-047 |
| Budgets | 1 decision call, 1 attempt, 1 DAW write, 3 recovery operations, 600 s; retries 0 | trial 006 |
| Provider | claude-sonnet-4-6, temperature 0, 2048 output tokens, 60 s, no retry | E2 / trial 006 |
| Export settings | WAV PCM_16, 44.1 kHz, song selection, cut remainder, dithering off, split mixer tracks, insert and master effects on | HT01 |

## 6. Approvals and operator actions

**Reusable, with confirmation only:**
- the E2 intent text and its approval time;
- the E2 guard values and the ±3 dB proposal space;
- the provider settings;
- the export procedure (staging, hash-checked copies, manual Save As after the run);
- the gate sequence B to F.

**Genuinely missing:**
1. which case project is opened, and its neutral-titled copy (owner, private);
2. the Bass insert and the routing declaration (owner);
3. confirmation that the E2 intent and guards apply to a live trial, plus approval of the protocol statement;
4. the decision between bidirectional and cut-only;
5. approval of the numeric calibration points once the start is known;
6. separate authorizations for:
   - the S0 inspection;
   - the S1 and S2 code reviews;
   - each device installation;
   - the calibration run;
   - the symmetric live check;
   - gates B to F.

## 7. Starting case and selection rule

**Recommendation: `case-001`.**

**Rule:** take the first case in lexical order of the public neutral IDs, fixed before any HT02 live data exists. The runtime README states that case numbers do not indicate fault status. The rule uses no label, no measurement and no earlier model answer, and anyone can apply it without the private key.

Selecting by E2 outcome or by measurements would tie the choice to information that may correlate with the condition. The owner still knows which condition case-001 is; that is recorded, and it is why this is a development case. The other two cases are not run until this one is frozen and reviewed.

## 8. Explicit limits

- One case of one related development composition, with a non-blind owner. It is no reliability, accuracy or generalization estimate.
- Calibration shows conversion and repeatability for one project copy, insert, build and API. It shows nothing about masking or musical quality.
- Exported stems are FL's renders on this machine. Kick bytes unchanged are compatible with a fresh export but don't prove one.
- The proposal space is an engineering range covering nominal preparation sizes. The recorded preparation amounts may differ, and exact recovery of the reference is not expected.
- A changed project file, a lost reply or a manual fader move stops the trial. Nothing is repaired by hand.

## 9. Evaluation after the run is frozen

The run's records are frozen first and hashed: request, response, decision, write, exports, verification and outcome. Only then does a separate evaluation compare the run with the private reference:
- whether the chosen direction and size move the Bass level towards or away from the reference;
- whether the measured result differs from the reference;
- unnecessary change on a balanced condition.

Each result is reported beside the technical outcome and never merged with it. The comparison follows the study protocol and stays outside runtime inputs. A score triggers no further live operation.

## 10. Open questions

- Whether the HT02 projects use a sidechain or send that makes Kick or other exports depend on the Bass fader.
- Whether the selected case's start allows +3 dB below the fader maximum.
- Whether FL Studio's own export is bit-identical between two exports of an unchanged HT02 project, as it was for HT01's stems (HT01's Master differed by at most 1 LSB).


Study-local organization (2026-12-02): the unrun S0 tool and its test now live under `test/development-data/house-mixing-study-v001/live/HT02/s0-inspect-001/`; repository discovery was adjusted and old hashes preserved. HT02 projects should be saved under the existing `private/projects/HT02/` branch. Completed HT01 records and journals remain path-bound and were not moved. No live operation is authorized by this relocation.


Development-data consolidation (2026-12-02): all new HT02 operations use `C:/uni/Bachelor-Thesis/test/development-data/house-mixing-study-v001/`. S0 tooling is `live/HT02/s0-inspect-001/` under that study; authoring/calibration copies belong under `private/projects/HT02/`. Old absolute paths remain compatibility aliases, not separate data or permission to rerun anything. See `test/development-data/README.md` and the consolidation manifest for the locked trial-004 exception.


2026-12-02 owner-approved next-step change: the standalone live four-write demonstration is skipped; its helper is preserved, unrun. See 2026-12-02-ht02-exploratory-run-001.md for the fresh-baseline exploratory trial, which supersedes the older case-001 matching requirement for this owner-selected calibrated project. No live trial authorization follows from preparation.


## Completed first exploratory trial — 2 December 2026

The owner-selected calibrated project superseded the earlier case-001 selection requirement. The separate four-write check was deliberately skipped. Run ht02-exploratory-001 completed with one freely selected -1.5 dB Bass cut, fresh Bass/Kick/Master exports and technical acceptance; one decision, one write, no recovery. A separate accepted FLP was saved and the starting FLP is unchanged. This establishes a live production cut, not a live boost, reliable diagnosis or improved mixing. See [the completed report](../../research/2026-12-02-ht02-exploratory-trial-001-results.md) for all deviations and evidence. Earlier missing-item lists describe the original planning state; this completion and the run-specific plan supersede them for trial 001. Reference/listening evaluation remains separate and pending.
