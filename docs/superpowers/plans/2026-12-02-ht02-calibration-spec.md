# HT02 S1 calibration specification (for review)

Date: 2026-12-02. Status: **specification with owner decisions recorded (section 7); not yet implemented.** It authorizes no code change, installation, MIDI write or calibration run. Source checkpoint: `cceb944`.
Parent: `2026-12-02-ht02-exploratory-trial-plan.md`, stage S1. Model: `2026-11-25-ht01-calibration-design.md`, whose procedure and criteria are reused unchanged unless stated.

## 1. Observed starting point (S0, 2026-12-02)

| Item | Value |
| --- | --- |
| Project title (owner-set neutral copy) | `HT02 Live Calibration v001` |
| Insert | 5, `Bass` |
| Build / API | Producer Edition v26.1.7 [build 5654] / 45 |
| Start | normalized 0.9074999997392297, dB 3.03476881980896 |
| Evidence | S0 attempt 5 (command `ht02s0_1cbabb7c…`, 14:19:08Z), `development-data/house-mixing-study-v001/live/HT02/s0-inspect-001/result-5.json` |

Notes on this reading:

- **Curve agreement:** H(v) = 20·log10((11^(1.25·v) − 1)/10) at the start differs from the read-back by −1.2e-6 dB. This is one reading, not a calibration.
- **Privacy:** the start may reflect the private preparation.
  - It is pinned in the calibration plan, as HT01's start was, and the evidence stays in the study's `live/HT02` folder.
  - The provider request carries no fader reading.
  - It never enters `runtime/cases`.
  - It is pinned in source as calibration provenance and included in the plan digest (owner decision, section 7).
- **Routing (owner confirmation, 2026-12-02):** Bass is routed to Master only. A Peak Controller driven by Kick modulates the Bass EQ.
  - This is the owner's declaration, not a measurement.
  - Neither this declaration nor any later control export proves that no other signal path can change an export.
  - **For calibration:** the Peak Controller acts on the Bass EQ, not on the fader, and playback stays stopped, so fader writes and read-backs are unaffected.
  - **For S3:** the Bass fader has no declared dependents besides Master. Kick stays the control stem. The Bass stem's sound also depends on Kick through the Peak Controller, and the routing declaration's notes must record that.

## 2. Proposed range (to be approved only after calibration)

**Operating range: normalized [0.80, 0.995].**

| End | Normalized | Fader dB | Change from start |
| --- | --- | --- | --- |
| Lower | 0.80 | 0.000 | −3.035 dB |
| Upper | 0.995 | +5.453 | +2.418 dB |

What this range allows:

- **Cuts:** a −3.0 dB cut targets about 0.8012, inside the range. The proposed ±3.0 dB permission still caps cuts at 3.0 dB.
- **Boosts:** up to about +2.42 dB, not +2.5.
  - **Owner decision (2026-12-02): upper end 0.995.**
  - The alternative upper end 1.0 (+2.555 dB) was not chosen. It is the fader's maximum, so nothing above it could be visited and it could not be approached from above like every other primary point.
- **No widening:** the range comes from these points only and is never widened. Staging points grant nothing.

## 3. Points and order

- **Primary points (12), in this order:** 0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98, 0.99, 0.995.
- **Staging points:** 0.78 below and 1.00 above. They lie outside the operating range, and their readings are descriptive only.
- **Order:** for each primary p, in the listed order, the four-target block [0.78, p, 1.00, p]. That gives 48 logged writes: 24 primary visits, each point once from below and once from above, and 24 staging visits.
- **Restoration:** one planned exact restoration to the start, then a final inspection.

As in HT01, the order is simple and reproducible, not randomized. It tests direction repeatability, not time drift or perceptual effects.

**Practical notes:**
- Playback stays stopped throughout.
- The staging point 1.00 sets the Bass fader to +5.59 dB for a moment, so keep monitoring low.
- Nothing else is changed: no processing, routing, automation or other control.

Points and order approved by the owner on 2026-12-02.

Plan ID: `ht02-mixer-cal-v1`. Its canonical digest covers:
- scope;
- **the start** (normalized and dB);
- ordered targets and roles;
- hypothesis version (`fl-mixer-h125-v1`);
- tolerances and the restore rule.

This differs deliberately from HT01, whose digest excluded the start and which pinned it separately as `HT01_START`; HT01 is unchanged. Including the start means a different start needs a new plan, which section 5's single guard still covers.

## 4. Acceptance criteria (HT01's, fixed before any run)

1. Every write stores its normalized target within 1e-6, and every required reply validates against its command.
2. At every primary visit, |H(read-back normalized) − read-back dB| ≤ 0.01 dB.
3. The two visits of each primary agree within 1e-6 dB.
4. A fresh initial inspection equals the start exactly; otherwise stop before any write and review the change.
5. The planned restoration targets the start's normalized value exactly. The final inspection equals the start in both normalized and dB.
6. The whole sequence is evaluated before acceptance:
   - scope and IDs;
   - starting readings chained from each read-back;
   - reply and replay consistency;
   - the restoration.

   Missing or invalid evidence cannot establish the conversion.
7. A failed curve or restoration leaves HT02 unsupported. There is no tolerance change, fallback or range enlargement.

**What acceptance shows, and what it doesn't:**
- It shows the curve's accuracy and repeatability **at the 12 sampled points and their two visits each, in one session**, for this title, insert, build and API, approached from both directions.
- Values between the points still rely on the curve hypothesis H. Accuracy over the continuous range is not measured directly, and neither is stability across sessions or over time.
- An accepted range [0.80, 0.995] therefore means "sampled points within tolerance, interpolation by H assumed", not measured accuracy everywhere in it.
- It does **not** establish the production boost path: the signed `set_gain_db` command, device checks, journal lineage and recovery after an upward write. That is S2, with its own live check.
- Exact restoration does not establish boost capability either.

## 5. Software increment (specification only; implemented after approval, tests first)

**Changes:**
- **Protocol** (`adapters/fl_studio/protocol.py` and its byte-identical device copy):
  - add the HT02 constants: title, insert, start, range, primary and staging points, sequence, plan JSON and digest;
  - accept `probe_gain` for the HT02 plan, selected by the command's exact title and insert;
  - no production conversion, so `set_gain_db` and `restore_gain` stay refused for HT02.
- **Device script:** probes of the HT02 plan are accepted only for that title, insert and API 45. Every HT01 and bridge-test check is unchanged.
- **Calibration runner and evaluator** (`adapters/fl_studio/calibration.py`): generalized over a plan record. HT01's plan, digest, log format and verdicts stay byte-identical, with `run_ht01` and `evaluate_ht01` kept as the HT01 entry points.
- **Operator helper** (`drivers/ht01_calibration.py`): an explicit plan choice.
- **Restart guard (owner decision, 2026-12-02):** one persistent guard for the whole HT02 calibration scope.
  - It is independent of plan version, digest, run ID and log path, like HT01's.
  - A revised plan, a new run ID or a new log can never bypass an unresolved HT02 attempt.
  - Only validated evidence after clean MIDI cleanup releases it; manual clearance stays an owner decision outside the tool.
  - HT01's existing guard keeps its path, format and behaviour. The two guards are independent: an HT01 attempt neither blocks nor releases HT02, and the reverse.

**Tests first:**
- the existing HT01 calibration tests unchanged;
- the HT02 plan's scope, order, digest and roles;
- a wrong title, insert, build or API refused before writing;
- an initial reading that differs stops before writing;
- a staging target accepted only within the plan;
- an uncertain or lost reply stops without a speculative restoration;
- replay detection;
- exact restoration and a final mismatch;
- incomplete evidence;
- the HT02 guard blocks a second run after an unresolved attempt even with a revised plan, digest, run ID or log path;
- HT01's guard file and behaviour unchanged, and neither guard releases the other;
- MIDI cleanup ownership;
- the frozen hashes of the protocol and device copies.

**Not changed:** no profile, production conversion, boost command, provider or runtime path. Those are S2.

## 6. Live sequence (each step separately authorized)

1. Review and commit the increment.
2. Install the device pair, with a backup and hashes of the old and new files; the owner reloads the script.
3. One fresh read-only inspection, which must equal the start exactly.
4. One calibration run through the helper with a fresh create-only log in `development-data/house-mixing-study-v001/live/HT02/calibration-001/`, followed by independent re-evaluation.
5. **Range approval:** the owner approves the operating range from the evaluated evidence, or rejects it.

No retries: an unknown outcome stops the run, and recovery follows the reviewed reconciliation procedure only.

## 7. Owner decisions (2026-12-02)

1. **Upper end:** 0.995, about +2.42 dB from this start.
2. **Points and order:** the 12 points and the 48-write sequence of section 3.
3. **Start in source:** acceptable as calibration provenance, provided it stays out of provider inputs. The start is included in the plan digest.
4. **Routing:** Bass → Master only; Kick's Peak Controller modulates the Bass EQ (section 1). This is a declaration, not a proof that no other signal can change.
5. **Restart guard:** one persistent HT02 scope guard; HT01's guard preserved (section 5).
6. **Claim limit:** sampled points and repeat visits in one session; interpolation and long-term stability not measured (section 4).

These approve the specification for implementation review. They do not authorize implementation, installation or a calibration run.

## 8. Implementation outcome (2026-12-02; uncommitted, for review)

The owner approved implementation. Implemented tests first; nothing installed or run live.

**What changed:**
- **Protocol** (`protocol.py`, device copy byte-identical):
  - HT02 plan constants;
  - plan ID `ht02-mixer-cal-v1`, digest `4df14477e9a5dc1f49bae8bd7eeb89d71d6f91076afe2722345965bad59d62a3`, with the start included;
  - one table `SCOPED_PLANS` of the two digest-bound plans, read by the probe check, the probe builder (`scoped_probe_command`, `ht02_probe_command`), the device and the runner.
  - HT01's plan, digest and wire bytes are unchanged. HT02 has no production conversion: `set_gain_db` and `restore_gain` stay refused.
- **Device script:** probes of either digest-bound plan require that plan's build and API, start only from its pinned start, follow its order and keep one session per plan. An uncertain HT01 write does not block HT02, and the reverse.
- **Runner and evaluator** (`calibration.py`):
  - `run_calibration` and `evaluate_calibration` take the plan by ID or by the log header's digest.
  - `run_ht01`, `evaluate_ht01` and `release_evidence` keep their HT01 meaning, output and test seams.
  - A log of one plan never evaluates under the other.
- **Operator helper** (`drivers/ht01_calibration.py`):
  - `--plan ht01|ht02`, default `ht01`;
  - the digest is read from the scope's protocol constant;
  - one fixed HT02 guard at `%LOCALAPPDATA%/autonomous-mixing-system/ht02/ht02-calibration.guard.json`, independent of plan version, digest, run ID and log path;
  - HT01's guard path, record and behaviour are unchanged.

**Tests:** `tests/unit/test_ht02_calibration.py` has 33 tests. 32 failed before the implementation. They cover:
- plan, digest and range;
- refusals before any host access;
- build, API, start, order and session;
- boost and cut probes with exact restoration, up to the fader maximum;
- an uncertain session, and plan independence in the device;
- no production conversion;
- a full run with 49 writes and exact restoration;
- a changed start, an uncertain or lost reply, plan mixing, and truncated or altered logs;
- the HT02 guard: blocking after an unresolved attempt, a revised digest, independence from HT01, and its location.

Existing tests:
- the existing HT01 calibration tests pass unchanged;
- the pinned runtime protocol snapshot was repinned (`3f6ae1b4…`, previously `7d5ddd6f…`).

**Mutation checks:** seven mutants in a throwaway copy, all caught:
- device sessions shared across plans;
- the HT02 build and API check skipped;
- the start left out of the digest;
- the restore target unchecked;
- one guard shared by both scopes;
- the digest compared against the plan table;
- the runner's identity fixed to HT01.

**Consequence:** the repository's device pair now differs from the installed one. The S0 inspection script, which requires them equal, will refuse until the separately authorized installation (section 6, step 2).

**Review fix (2026-12-02):** Codex found that a malformed `plan` value such as `[]` or `{}` made the new dictionary lookup raise an uncaught `TypeError` in the device handler. HEAD answered such commands with `invalid_command`; no host access or write occurred in either version.
- **Fix:** `scoped_plan()` accepts only a text plan ID. It is used by the protocol's field and probe checks, the device and the runner. The device copy is byte-identical again. No broad exception handler was added.
- **Tests:** 10 new cases. Four, the `[]` and `{}` cases for HT01 and HT02 probes, failed before the fix. All now answer `invalid_command` without host access, as do `None`, an integer and `true`.
- **Snapshot:** the runtime protocol snapshot was repinned to `69affcec…`.
