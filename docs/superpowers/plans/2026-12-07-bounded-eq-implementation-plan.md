# Bounded bell EQ: staged implementation plan (E0)

Date: 7 December 2026. Status: **amended after Codex review (7 December 2026); uncommitted.** Amendments: §4.1-4.2 Welch reference and leakage, §5 packet and response selection, §7.1-7.2 test claims, §8.3 comparison controls and budgets, §8.4 complete scoring, §10 codec increment split, §12 decisions recorded. E1a, E1b and E2a are committed (`1e960ba`, `9275b8a`, `79799dd`); E2b is implemented and uncommitted (§13, status updated 7 December 2026). This document implements stage E0 of [`2026-12-07-bounded-eq-and-dataset-specification.md`](2026-12-07-bounded-eq-and-dataset-specification.md) (the "specification"). It was written after inspecting the code at HEAD `1778816`. It authorizes no implementation, data injection, provider call, MIDI operation, study-audio rendering, installation or commit. Existing experiment records, private evaluation material and thesis chapters 05-08 are not touched.

Goal: add **one** frequency-selective tool, a stereo-linked peaking ("bell") filter on one stem, to the existing single-agent offline loop. This is not a new agent framework, a multi-action planner or a resonance detector.

---

## 1. Findings at HEAD that shape the plan

| # | Finding | Location | Consequence |
| --- | --- | --- | --- |
| F1 | `Action.operation` admits `SetTrackGain` only. Many consumers read `operation.value_db` directly: admission, preflight, decision gate (objective direction rule), decision round (unchanged/advertised checks), transitions, references, coordinator progress, DAW admission/records and FL serialization. | `core/records/actions.py:39`; grep list in §3 | Every consumer must branch explicitly on the operation type with `match` and `assert_never`. No consumer may silently treat an EQ operation as gain. |
| F2 | The record codec requires an **exact field set** on decode (`set(data["f"]) != names` → refused). | `adapters/journal/record_codec.py` `_decode` | Adding a trailing field to `ProjectState`, `ActionAdmissionPolicy`, `RendererCapabilities`, `ProcessingSpec` or `ActionCapabilityView` would make every stored run store and every DAW run file unreadable. This is the main compatibility risk (§2.6). |
| F3 | The offline renderer re-renders the target from its **fixed input** at absolute gain (`apply_absolute_gain(fixed.samples, gain)`). | `adapters/rendering/gain_mix.py:221` | Once EQ state exists, a later *gain* action on that track would silently drop its EQ unless the plan carries the full target chain. A regression test is required. |
| F4 | Output is already `SampleEncoding.FLOAT64` WAV with `LevelPolicy.PRESERVE` (no clipping or normalization). | `core/records/mix.py` | No new output encoding is needed. EQ boosts above full scale stay representable, and the existing technical guards decide. |
| F5 | `AnalysisScope` already has an optional `frequency_range`, and the packet already projects it. `FileAudioAnalyzer` refuses frequency-restricted scopes. | `core/records/observation.py:53`; `file_analyzer.py:104` | Band measurements fit existing `Observation`/`MeasuredScalar` records with **no new core record**. They need a new analyzer identity. |
| F6 | The P1 dist10 partition and band tables (`bands.py`, `partitions.py`) are an encoder-specific model mapping. | `adapters/dsp_analysis/` | As the specification says, these are not reused as a frequency-band table. |
| F7 | The packet schema is chosen per situation (@6 ordinary, @7 feedback, @8 feedback plus partial report). Response schema @4 is the only version the parser accepts. History hard-codes `"operation": "set_track_gain"`. | `decision_agent/request.py:103-115, 598`; `response.py:86, 489, 559` | EQ needs a new packet version and a new response version. Gain-only packets and responses must stay byte-identical. |
| F8 | **No offline audited provider runtime exists.** `drivers/agent_runtime.py` and the run-file runtime (`daw_runtime.py`, schemas 1-6) require a `daw_session`. `FileRunRenderer` is composed only in tests. | `agent_runtime.py:432` | A provider-backed offline EQ study needs a new driver composition (increment E2f). Without it, the offline extension can only be exercised with scripted decision makers. The specification does not mention this gap. |
| F9 | `src/autonomous_mixing/evaluation/` and `drivers/experiments/` do not exist yet. | — | Scoring code would be their first real code (ADR-027 allows this). Until then, scoring can stay outside the package in the study evaluation folder (§7.5). |
| F10 | `ExploratoryFeedbackCriteria` is guard-only. Technical retention is not musical improvement (ADR-052/057). | `core/records/verification.py:140-167` | EQ adds no acceptance target. Band observations inform the agent and the evaluator only, not acceptance. |

---

## 2. Design decisions proposed for review

### 2.1 Operation and parameters

New operation `SetTrackBellEq(track_id, centre_frequency_hz, gain_db, q)`, defined in a new module `core/records/equalization.py`. All values are finite built-in floats. Validation in `__post_init__` covers type and finiteness, `centre_frequency_hz > 0` and `q > 0`. Bounds are checked by admission, not by the record. `Action.operation` becomes `SetTrackGain | SetTrackBellEq`. One action per decision (gain **or** EQ), with no compound actions.

### 2.2 Slot semantics: replacement, never stacking

- Each track has **at most one bell slot**. `SetTrackBellEq` is **absolute** and replaces the slot, just as `SetTrackGain` is absolute. Feedback rounds therefore cannot accumulate filters.
- **Zero gain is an exact bypass:** a proposal with `gain_db == 0.0` (or `-0.0`) clears the slot. The track then has no EQ entry, and its frequency and Q are kept only in the recorded proposal. The rendered target is bit-identical to a gain-only render.
- **Unchanged proposal:** a proposal whose normalized result equals the current slot is a no-op, like the existing unchanged-gain rule. Examples are exact equality of all three values, or zero gain when no slot is set. It ends a feedback run without a render, under a new termination value `EXPLORATORY_EQ_UNCHANGED`; `EXPLORATORY_GAIN_UNCHANGED` keeps its meaning.
- Multiple bells per track, shelves and filter types beyond the peaking bell are out of scope.

### 2.3 Processing state

- `TrackEqState(track_id, setting: BellEqSetting)`, where `BellEqSetting(centre_frequency_hz, gain_db, q)` has nonzero gain.
- `ProjectEqState(project_id, revision, tracks)` holds unique tracks.
- An EQ entry requires a `TrackGainState` for the same track in the same state. That state supplies the fixed input, and EQ never introduces a second fixed input.
- `ProjectState` gains a trailing `equalization: ProjectEqState | None = None`, validated against the snapshot like `daw`. A DAW state with EQ is refused in `__post_init__`: native EQ is E4.
- Rollback needs no new mechanism. `validate_rollback_references` compares whole states, so restoring the retained before state restores its EQ too. Reversibility is reselection of retained artifacts, not an inverse filter (specification §4).

### 2.4 Signal chain and order

Per track: fixed input stem → bell EQ (if a slot is set) → absolute gain → recipe-ordered sum (unchanged). The order EQ-before-gain mirrors a channel insert placed before the fader. Both operations are linear and time-invariant, so the order changes only floating-point rounding. It is still fixed and recorded for reproducibility.

The order is recorded as a new `EqRule` enum value in a trailing `ProcessingSpec.eq_rule: EqRule | None = None`, named `RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN`. Preflight rejects any EQ action, and any state carrying EQ, when `eq_rule is None`, so an old processing spec can never render EQ by accident.

The render plan always carries the **full target chain**, which fixes F3. `RenderPlan` gains trailing `target_eq: BellEqSetting | None = None`, and `requested_gain_db` stays the target's absolute gain:

- For a gain action, `target_eq` is the track's current slot.
- For an EQ action, `target_eq` is the new slot (or `None` for bypass) and `requested_gain_db` is the current gain.

### 2.5 Filter, state, edges and output

- **Coefficients:** the W3C Audio EQ Cookbook `peakingEQ` formulas, with `A = 10^(gain_db/40)`, `w0 = 2π f0/Fs` and `alpha = sin(w0)/(2Q)`. Coefficients are normalized by `a0` and computed in float64.
- **Execution:** `scipy.signal.sosfilt` with one section, causal, applied independently to each channel with identical coefficients. No `sosfiltfilt`.
- **Filter state:** zero initial state at the clip start, with the whole clip processed in one call. The read limits already bound the clip in memory. A chunked-equivalence test pins `zi` carry-over, so a later streaming change cannot alter results unnoticed.
- **Length and tail:** output length equals input length, and alignment is kept. The filter's ringing beyond the last input sample is **discarded**. This truncation is recorded as part of `EqRule`.
- **Edge transient:** a zero-state start on a clip that begins mid-signal produces an onset transient. It is not cropped. Scoring reports full-clip values and also values on an edge-excluded window declared before any call (§7.4).
- **Finiteness and stability:** for `0 < w0 < π`, `A > 0` and `Q > 0`, the cookbook peaking biquad is stable. The kernel still checks finite coefficients, poles strictly inside the unit circle and finite output, and returns `PROCESSING_FAILED` otherwise. There is no silent clamping and no makeup gain.
- **Output:** unchanged FLOAT64 WAV with `PRESERVE`. Channel count and sample rate are preserved. No PCM conversion or dither is introduced, so integer clipping cannot act as a hidden correction.
- **Processor identity:**
  - A plan with no EQ anywhere keeps `autonomous_mixing.gain_mix_processor@1` and is byte-identical in output and evidence.
  - A plan with `target_eq` set reports `autonomous_mixing.gain_eq_mix_processor@1`.
  - Non-target stems are read as their current rendered artifacts (already containing their own EQ), exactly as today.

### 2.6 Record and storage compatibility (needs an ADR, numbered 061 if free)

Two options:

- **Option A (recommended): narrow codec omission.** Add an explicit allowlist in `record_codec.py` of `(record tag, field)` pairs that are omitted on encode when equal to their dataclass default, and filled with that default on decode when absent. Only the new trailing fields are listed: `ProjectState.equalization`, `ActionAdmissionPolicy.eq_permissions`, `RendererCapabilities.bell_eq`, `ActionCapabilityView.eq_actions`, `ProcessingSpec.eq_rule` and `RenderPlan.target_eq`. Effects:
  - Gain-only records encode **byte-identically** to today.
  - Existing run stores (schema 2), run files and decision exchanges decode unchanged.
  - Every other field keeps the exact-set rule.
- **Option B: run-store schema 3 and new run-file schemas with no migration.** This matches the ADR-041 precedent but makes every existing store unreadable by new code, which conflicts with "preserve old stored forms".

Under either option:

- The new `Action.operation` type is just another registered record. Old `Action` encodings are unaffected.
- `fl_studio/serialization.py` must **refuse** `SetTrackBellEq` with `ValueError`; there is no gain coercion.

### 2.7 Where EQ is offered

- **Offline path only.** `daw_capabilities` never advertises EQ. Offline preflight already refuses DAW states, and DAW admission refuses any non-gain operation with a new `AdmissionRejectionCode.UNSUPPORTED_OPERATION`.
- **Proposal kinds:**
  - `ProposeExploratoryAction` and `ProposeAction` may carry EQ.
  - `ProposeObjectiveAction` with EQ is blocked by the gate under a new `ObjectiveGateCode.UNSUPPORTED_OPERATION`. The objective direction rule (ADR-046) is defined for gain only, and no EQ direction rule is invented.
- **Budgets:** an EQ render is charged as one attempt plus one render call, exactly like gain.

---

## 3. Change map (files)

Unless marked *new*, each entry extends an existing module. Responsibilities stay where they are, following the design-restraint rule.

### Core records
- *new* `core/records/equalization.py`: `SetTrackBellEq`, `BellEqSetting`, `TrackEqState`, `ProjectEqState`, `BellEqBounds(min_hz, max_hz, min_db, max_db, min_q, max_q)`, `TrackEqPermission(track_id, bounds)`, `AvailableTrackEq(track_id, bounds)`. This module imports only `identifiers` and `invariants`, keeping the record import graph acyclic.
- `actions.py`: the operation union in `Action`. `ExecutionReceipt` docstring: "track-gain" becomes "track operation". **Staging adjustment (E2b, 7 December 2026):** the union is widened in E2c, together with explicit consumer dispatch, not in E2b; see §13.
- `project.py`: trailing `ProjectState.equalization` with cross-checks (§2.3).
- `capabilities.py`: trailing `RendererCapabilities.bell_eq: BellEqBounds | None = None` and `ActionCapabilityView.eq_actions: tuple[AvailableTrackEq, ...] = ()`, with the same uniqueness and scope checks as gain.
- `admission.py`: trailing `ActionAdmissionPolicy.eq_permissions: tuple[TrackEqPermission, ...] = ()`; new codes `NO_EQ_PERMISSION`, `UNSUPPORTED_OPERATION` and `PreflightCode.UNSUPPORTED_PARAMETER` (centre frequency at or above Nyquist, or `eq_rule` missing).
- `mix.py`: `EqRule` and trailing `ProcessingSpec.eq_rule`.
- `rendering.py`: trailing `RenderPlan.target_eq`.
- `termination.py` and `decision_gate.py` (records): the new enum values from §2.2 and §2.7.

### Core stages and loop
- `admission/capabilities.py`: intersect EQ permission bounds with renderer EQ bounds per dimension. A disjoint dimension omits the track. Nothing is clamped.
- `admission/admission.py`: `match` on the operation: gain keeps exactly its current checks; EQ requires protection, permission and the three inclusive bounds.
- `admission/preflight.py`:
  - EQ requires `eq_rule`.
  - `f0 < render_spec.sample_rate_hz / 2`.
  - The state's EQ must be renderable, so any existing EQ with `eq_rule is None` is refused.
  - The plan is built with the full target chain (§2.4).
- `admission/decision_gate.py`: EQ under an objective route → `UNSUPPORTED_OPERATION`.
- `admission/daw.py` and `daw_correction.py`: refuse non-gain operations before reading `value_db`.
- `loop/transitions.py`: `derive_candidate_project_state` derives the EQ state (replace, clear on zero, keep others); `validate_gain_execution` → `validate_track_execution`, keeping the old name as an alias only if tests need it.
- `loop/references.py`: an operation-aware candidate check. A gain change leaves all EQ unchanged; an EQ change leaves all gains and other slots unchanged.
- `loop/decision_round.py`: `_unchanged_gain` → an operation-aware unchanged check; the advertised-bounds check gets an EQ branch.
- `records/coordinator_progress.py:140` and `records/coordinator_runtime.py:178`: compare the plan against the action by operation type.
- `daw_transitions.py`: assert `equalization is None`.

### Adapters
- `rendering/dsp.py`: `peaking_eq_sos(f0, gain_db, q, sample_rate_hz)`, `bell_eq_initial_state(channels)`, `filter_bell_eq_chunk(samples, sos, state)` and `apply_bell_eq(samples, *, ...)`, under the same input rules as the existing kernels (implemented in E1a).
- `rendering/gain_mix.py`: apply `target_eq`, then gain; select the processor identity (§2.5).
- `rendering/run_renderer.py`: unchanged.
- *new* `dsp_analysis/band_spectrum.py`: the Welch and band-summary kernel (§4).
- `dsp_analysis/file_analyzer.py`: a second analyzer class `FileBandSpectrumAnalyzer` (identity `autonomous_mixing.file_band_spectrum_analyzer@1`). It reuses the module's batch validation, verified single read, clock and identity handling, and accepts only the two new metrics with a frequency-restricted scope. `FileAudioAnalyzer@1` stays unchanged.
- `decision_agent/request.py`: packet `@9` (§5).
- `decision_agent/response.py`: response schema `@5` (§5).
- `decision_agent/prompt.py`: a new prompt version only if the EQ semantics cannot live in the packet `semantics` block. Prefer packet-only, as F2 did.
- `journal/record_codec.py`: the omission allowlist (§2.6).
- `fl_studio/serialization.py`: refuse EQ.

### Drivers (E2f only)
- *new* `drivers/offline_runtime.py`: owned offline composition of the existing audited provider runtime with `FileRunRenderer`, the analyzer router (level plus band spectrum) and the run store.
- An `offline start/continue/status` CLI registration only if the owner wants operator parity. Otherwise, a typed library entry point is used by a frozen experiment script.

### Docs, when each increment lands (not now)
- The ADR (§2.6 plus EQ semantics) and its README index row.
- Requirements status notes for FR-08 and FR-13.
- `roadmap.md` status, only with evidence.
- Research-log entries (append-only).

### Tests (§6)
New and extended files under `tests/unit/`, plus updates to `tests/architecture/` where needed.

---

## 4. Descriptive spectral measurements

### 4.1 Published methods used

- **Welch's averaged modified periodogram** (Welch, 1967, *IEEE Trans. Audio Electroacoustics* 15(2):70-73), implemented by `scipy.signal.welch`.
- **Base-ten one-third-octave band edges** from IEC 61260-1:2014: `fm = 1000·10^(x/10)` Hz with edges `fm·10^(±1/20)`. Only the **band definition** is borrowed. Summing FFT bins is not an IEC-class filter bank and is never described as one.
- **Power reference (corrected after review).** With `scaling="density"`, SciPy normalizes each windowed segment by the window's power, `fs·Σw²`. The sum over **all** one-sided bins of `PSD·Δf` therefore equals the mean of the segments' window-weighted mean squares. It is not the clip's sample mean square:
  - Hann weighting emphasizes segment centres, and samples not covered by a whole segment are omitted;
  - the grid sum also excludes power below 35.5 Hz and above 14.1 kHz.

  Band and range levels are therefore **Welch power estimates expressed in dB relative to a full-scale squared amplitude**. They are not identical to the pooled `sample_rms_dbfs` value from `levels.py` and are never presented as interchangeable with it. Unit label: `dB re FS² (Welch)`. The agreement is approximate for stationary signals and must not be asserted beyond a test with a stated tolerance (§7.2).

### 4.2 Design choices (declared, not validated)

- **Grid:** `x = −14…11`, giving 26 bands with nominal centres 40 Hz … 12.5 kHz and edges 35.5 Hz-14.1 kHz. The grid covers the proposed tool envelope (40-12000 Hz). At Q = 6 a bell is about 0.24 octave wide, narrower than a third-octave band. The agent then sees a selective change smeared over one or two bands. This limit is accepted and stated.
- **Welch settings:**
  - Periodic Hann window, `nperseg = 32768` (≈1.35 Hz bins at 44.1 kHz, ≈1.46 Hz at 48 kHz), `noverlap = 16384`.
  - `detrend=False`, `scaling="density"`, `average="mean"`, one-sided.
  - Per channel; channel PSDs averaged as **mean power**, so the aggregation equals the pooled RMS convention.
- **Bin assignment:** a bin belongs to a band when its frequency lies in `[low, high)`. Bins are not split. The lowest band then holds about six bins.
- **Spectral leakage (added after review).** The Hann main lobe spans ±2 bins and its sidelobes decay slowly. A sinusoid therefore always leaks some power into adjacent bins. Near a band edge it is split between bands, and strong low-frequency components raise neighbouring low bands. Band values are windowed estimates, not exact band powers. Tests use tones placed well inside a band and assert a stated, measured fraction, never an exact containment.
- **Two metrics per subject** (each EQ-permitted stem and the study mix):
  - `spectral_range_level_db@1`: `10·log10(Σ band powers)` over the grid, with scope frequency range equal to the grid edges and unit `dB re FS² (Welch)`, not `dBFS`. One observation per subject.
  - `relative_band_level_db@1`: `10·log10(P_band / P_range)` with unit `dB`. One observation per band, with the band edges as scope frequency range. A broadband gain change leaves every relative value unchanged and shifts only the range level. **Absolute level and spectral shape therefore stay distinguishable by construction**, and absolute band level is recoverable as the sum of the two.
- **Silence and active region:** the whole scope time range is used and no activity gate is introduced. Digital silence adds zero power, so the relative levels do not depend on silent spans. The range level does, and this is stated.
- **Unavailable cases, with no numerical floor:**
  - range power exactly 0: all of that subject's observations are `Unavailable("no signal power in range")`;
  - band power exactly 0: that band is `Unavailable`;
  - fewer frames than `nperseg`, any grid edge at or above Nyquist, or any band without a Welch bin: every value is `Unavailable`. Relative levels require the complete declared grid; no partial-grid denominator is substituted (E1b review clarification).
- **Explicitly not provided:** no peak list, local-contrast metric, "resonance" label, confidence or threshold. Neighbouring values are visible to the agent in the table. A contrast metric is deferred and would need its own justification under SR-08.
- **Size:** 5 subjects × 27 = 135 observations per measurement. E2c includes a packet- and response-schema size test, using scripted data and no call. Fallback if limits bite: a half-octave grid (17 bands), decided **before** any study data are measured.

### 4.3 Information boundary

- The agent sees current and historical band observations, roles, intent, permitted tools and history.
- The agent never sees reference audio features, injection frequency, Q or sign, or any case label.
- Case IDs are neutral (§7.2).
- If E3 shows the grid cannot support frequency selection, the result is reported as a missing capability. The hidden answer is not supplied.

---

## 5. Packet, response schema and history

- **Packet `@9`** = `@7` (feedback) plus:
  - `actions.set_track_bell_eq: [{track, centre_frequency_hz:[min,max], gain_db:[min,max], q:[min,max]}]`;
  - per-track `current_bell_eq: null | {centre_frequency_hz, gain_db, q}` with `"eq_coordinate": "absolute single slot; replaces, zero gain clears"`;
  - `decision_options` reasons that name EQ availability;
  - a semantics block covering the slot, bypass, unchanged-stop and order. It states that band levels are descriptive and that no peak is a diagnosed fault.
- **Selection (amended after review).** A run is an *EQ run* iff its configuration declares renderer EQ support (`RendererCapabilities.bell_eq` set) **and** at least one EQ permission. The selection is a property of the stored run request and never of a single call:

  | Run kind | Packet | Response schema |
  | --- | --- | --- |
  | not an EQ run, ordinary criteria | @6 (unchanged) | @4 |
  | not an EQ run, `ExploratoryFeedbackCriteria` | @7 / @8 (unchanged) | @4 |
  | EQ run, `ExploratoryFeedbackCriteria`, no partial report | **@9** | **@5** |
  | EQ run, ordinary or single-trial exploratory criteria | **refused at configuration** | — |
  | EQ run with the partial report (@8 features) | **refused at configuration** | — |

  - **Why non-feedback EQ runs are refused:** under D4 both agent arms use feedback criteria, so no non-feedback EQ packet is needed. Supporting one would add an untested packet version.
  - **Where the refusals happen:** in run construction, before any provider, renderer or analyzer is built, with a named configuration error.
  - **One version per run:** an EQ run uses @9/@5 on every call, even when `eq_actions` is empty for a call because every EQ track is protected. In that case the packet shows an empty EQ list and states that it is unavailable. Packets cannot switch between @7 and @9 within a run.
- **Restart and continuation:** the run's version follows the **stored** run request (criteria, renderer capabilities, policy), not the current run file, as for feedback mode (ADR-058). Each recorded exchange stores its own packet and response schema. The parser dispatches on the recorded response schema (@4 or @5) and never re-parses an exchange under another version. Tests:
  - reopen and continue an EQ run with fresh band observations and history;
  - reopen a pre-change gain-only store, which continues on @7/@4 with byte-identical packets;
  - an attempt to continue a gain-only run under an EQ-enabled run file is refused or ignored according to the existing stored-request rule.
- **Byte identity:** ordinary, @7 and @8 packets and response @4 stay byte-identical. This is pinned by the existing hash tests.
- **Response `@5`:**
  - adds an `action` variant `{operation:"set_track_bell_eq", track, centre_frequency_hz, gain_db, q}`, with exact keys and finite non-boolean numbers;
  - the per-call schema restricts tracks to the advertised EQ aliases;
  - the parser dispatches on the request's recorded response schema, so `@4` requests are parsed by the unchanged `@4` path and stored exchanges are never reinterpreted;
  - parameters are not repaired, clamped or rounded.
- **History:** `_action_outcome` matches on the operation and emits the gain document unchanged, or the EQ document with the three values.

---

## 6. Proposed numerical envelope

| Dimension | Proposed policy envelope | Renderer-supported domain (tested numerical domain, not a musical claim) |
| --- | --- | --- |
| Centre frequency | 40-12 000 Hz | `0 < f0 < Fs/2`; tested 20 Hz to 0.45·Fs |
| Gain | −6…+6 dB | tested ±24 dB |
| Q | 0.5-6 | tested 0.1-20 |

- **Both are run configuration, not code constants.** The run's capability is their exact intersection. Neither is a scientifically established useful or audible range, and both are stated as such.
- **Practical execution checks only:** finite values, inclusive bounds, Nyquist, finite coefficients and output, and stable poles. There is **no minimum step, no quantization and no prescribed correction size.** The 0.1 dB fader resolution belongs to the MIDI path and is not imported.
- **Near-Nyquist cramping:** the cookbook bilinear design is exact at `f0` but its bandwidth becomes asymmetric near Nyquist. At 12 kHz with 44.1 kHz this is visible in the response tests and is documented; it is not refused.
- **Q is the cookbook Q.** It is not FL Parametric EQ 2's bandwidth parameter, and no equivalence is claimed (E4).

---

## 7. Tests

These are synthetic numerical signals for unit tests only.

### 7.0 What these tests can and cannot show (added after review)

- **What they check:** the kernel reproduces the cookbook formulas and the properties the cookbook states. These are the exact gain at `f0`, unity at DC and Nyquist, gain-sign inversion, the analog prototype under the prewarped bilinear transform, and the midpoint-gain bandwidth relation. A second calculation written independently in the test (a direct transcription, a direct-form loop, `lfilter`) guards against implementation mistakes. It is not **independent validation** of the published method, because both sides follow the same source.
- **What they do not show:** that the cookbook design is perceptually or musically suitable. Nor do they show equivalence with any DAW plugin.

### 7.1 Numerical correctness (E1a: `test_bell_eq_dsp.py`)

1. **Coefficients against an independent reference:** cookbook formulas written out in the test, compared with `peaking_sos`.
2. **Magnitude response** checked by direct complex polynomial evaluation (`numpy.polyval`), not `sosfreqz`:
   - `|H(f0)| = 10^(g/20)`, `|H(0)| = |H(Fs/2)| = 1` and `H_{−g} = 1/H_g`, within a conditioning-based tolerance `16·eps·max(1,Q)/w0²` (floor 1e-12), because coefficient rounding is amplified near z = 1 at low `f0/Fs`;
   - the midpoint-gain (`|g|/2`) edges, found by root finding, equal the analog prototype's edges (`Ω_hi − Ω_lo = 1/Q`, `Ω_hi·Ω_lo = 1`) mapped through the prewarped bilinear transform, to 1e-9 relative.
3. **Time-domain equivalence:** `apply_bell_eq` equals a pure-Python direct-form-I loop and `scipy.signal.lfilter(b, a)` on short random signals, to ≤1e-12.
4. **Zero gain** (`0.0` and `-0.0`) at any f0 and Q: the output is bit-identical to the input and is a new array.
5. **Boundaries:** both signs, Q and frequency bounds, and frequencies near Nyquist give finite output. Pole radius is below 1 across a grid of the supported domain. Nyquist and non-finite inputs are refused.
6. **Shape and channels:** mono and stereo; each channel equals its single-channel result; length is preserved.
7. **State carry:** two-chunk processing with `zi` carry equals the whole-clip result bit-identically. A zero-state step and impulse response is documented as the edge transient.
8. **Immutability:** the input array is unchanged, and the dtype and endianness rules match the existing kernels.

### 7.2 Band spectrum (E1b: `test_dsp_band_spectrum.py`)

1. Band edges equal the IEC formulas.
2. **Power reference (corrected):** two exact identities checked against direct calculations:
   - the full one-sided sum of `PSD·Δf` equals the mean of the per-segment window-weighted mean squares;
   - for a stationary noise of known variance, the grid sum approximates the band-limited variance within a tolerance stated and justified in the test (estimator variance plus out-of-grid power), not exactly.
   No test asserts equality with `sample_rms_dbfs`.
3. **Leakage (corrected):** a tone placed mid-band (in log frequency) puts at least a stated fraction of the grid power in its band. The fraction comes from the Hann main-lobe width at `nperseg`, is recorded, and the residual leakage is reported. A tone exactly on a band edge splits between two bands, and the test documents the split rather than asserting containment.
4. **Gain invariance:** a broadband gain of k dB shifts the range level by k and leaves the relative levels unchanged to ≤1e-9 dB.
5. Silence and short input give the unavailable states. Zero-power bands are unavailable, not floored.
6. Stereo aggregation equals the mean of the channel PSDs.
7. Results are deterministic across repeated calls.

### 7.3 Records, admission and loop (E2b-E2c; codec mechanism alone in E2a)

- **Record invariants:** EQ requires a gain state; DAW plus EQ is refused; uniqueness; zero gain is never stored.
- **Admission and capability matrix:** protection, missing permission, out-of-bounds on each dimension, disjoint intersections, EQ on DAW, EQ under objective proposals.
- **Preflight:** Nyquist, missing `eq_rule`, and an existing EQ state with an old spec.
- **Transitions and references:** replace, clear, keep others; a gain change preserves EQ; a candidate with altered EQ elsewhere is refused.
- **Renderer:**
  - an EQ action renders `fixed → EQ → gain` and the mix sum;
  - **a later gain action on an EQ'd track keeps its EQ (F3 regression)**;
  - an EQ action keeps the current gain;
  - the processor identity follows §2.5.
- **Full offline loops with a scripted decision maker:**
  - EQ accepted → feedback round sees fresh band observations → second EQ **replaces** the slot (rendered target equals a single-filter render, not two cascaded filters);
  - zero-gain clear;
  - unchanged-EQ stop with no render;
  - no change and abstain;
  - guard-rejected EQ candidate → restoration of the retained before state, including its EQ;
  - render failure and uncertain outcomes follow the existing recovery path;
  - budget exhaustion.
- **Restart:** suspend after an accepted EQ, reopen the store, continue; the state and EQ are equal.

### 7.4 Legacy gain compatibility (part of every E2 increment)

- **Codec:** gain-only `ProjectState`, policy, capabilities, `ProcessingSpec`, `RenderPlan` and `Action` encode byte-identically to the pre-change encoding, pinned by hashes captured before the change. Existing run-store fixtures and DAW run files decode unchanged.
- **Gain-only offline renders** are byte-identical in output files and `RenderEvidence`, with processor `@1`.
- **Packets and responses:** ordinary/`@7`/`@8` packet hashes, the `@4` response schema bytes and `@4` parsing are unchanged.
- **DAW path:** never advertises EQ; serialization refuses it; the DAW suites stay green.
- Architecture boundary tests stay green.

### 7.5 Verification policy

One full suite is run at the coherent E2 checkpoint. Focused tests run per increment.

---

## 8. Dataset preparation and scoring protocol

This protocol is frozen before any fault injection. It is written as `protocols/eq-study-v001/protocol.md` in the study root at E3 start.

### 8.1 Owner preparation (can start now)

- HT04 as described in specification §6: composition, roles, intent written first, inventory and licences.
- Exports:
  - synchronized stems and the creative master, kept separately;
  - the **linear stem sum** as the study mix. It is computed offline from the exported stems in recipe order. The FL master is compared with it numerically (max |diff|, residual RMS dB) as descriptive QA only; no tolerance is presented as a quality criterion.
- Stems are WAV with identical rate, length and start. Originals are read-only and hashed.

### 8.2 Case construction (waits for the frozen protocol)

- **Injection kernel:** the same `peaking_sos` kernel on one stem. It is applied privately by an evaluation script outside `src/`, and the output is written as a new stem.
- **Disclosure:** a same-family injection is exactly invertible inside the envelope (`H_{−g}=1/H_g`), apart from the zero-state edge. This makes parameter recovery well-posed but idealized. An optional mismatched-shape case is decided in D6.
- **Parameter rule, declared before calls:**
  - a seeded log-uniform centre frequency in 80-8000 Hz on a stem chosen by a seeded draw among EQ-permitted stems;
  - gain from {−6, +6} dB, sign-balanced;
  - Q from {1, 3}.
  - The seed is recorded in the private key. No parameter is tuned to model success.
- **Set per composition:** 1 unchanged, 2 boost and 2 cut cases, plus an optional gain-plus-EQ challenge.
- **Identifiers:** neutral (`eqs-v001-c01`…), randomized order, no fault encoding.
- **Runtime folder:** `runtime/eq-study-v001/cases/<id>/` holds stems and a public manifest (roles, intent, recipe).
- **Private folder:** `private/evaluation-keys/eq-study-v001/` holds the recipe, seed, nominal and measured injected response, and the reference mapping.
- **Split:** HT04 is **development** material once it has been measured during design. An untouched held-out test needs a separately prepared composition (HT05). Otherwise only a development pilot is reported.

### 8.3 Runtime configuration

- **Same for every condition:** input, envelope, measurement definitions, technical guards (existing sample-peak guard on the mix, with its configured value), processing spec (including `eq_rule`, also in gain-only arms), retry policy and provider settings.
- **Capability comparison (gain-only versus gain-plus-EQ), amended:**
  - **Independent variable:** only the advertised action set.
  - **Measurements are fixed across both arms:** both receive the identical measurement definitions, including the band observations of §4.2. Both therefore use packet @9 and response @5, with the gain-only arm's EQ list empty and marked as not permitted.
  - **Disclosure:** the gain-only arm thus differs from the historical gain-only runs (@7, no band observations). It is not compared with them.
  - **Held equal:** budgets (the B3 column below) and feedback mode. The capability is never varied together with feedback.
- **Feedback comparison (B2 one-pass versus B3 feedback), amended:** both arms use `ExploratoryFeedbackCriteria` and the EQ-enabled action set, and differ **only** in the declared budgets:

  | Budget | B2 one-pass | B3 feedback |
  | --- | --- | --- |
  | `max_decision_calls` | 1 | 4 |
  | `max_attempts` | 1 | 3 |
  | `max_render_calls` | 1 | 3 |
  | `max_recovery_operations` | equal in both, sized to allow recovery after every permitted attempt | |
  | retry policy and elapsed-time limit | equal | equal |

  - **Values are proposals:** they are frozen in the protocol before any call and not tuned on case outcomes.
  - **One combined variable:** the additional calls, attempts, render opportunities and access to post-render measurements vary together. They are reported as one independent variable ("feedback budget"), with each component counted per case. A difference is not attributed to feedback information alone (SR-01).
  - **Difference from HT02:** B2 here is a feedback-mode run with a budget of one, not the HT02 single-trial criteria. This is disclosed (D4).

### 8.4 Scores

Frozen formulas, amended after review. Each score is computed only after responses and candidate audio are frozen and hashed. Scoring code lives outside `src/` until `evaluation/` is created (F9).

**Subjects and states.**
- **Subjects:** the case's injected **target stem** (for unchanged cases, every EQ-permitted stem) and the **study mix**.
- **Evaluated state:** the final verified selected state of the run (ADR-058). A run whose final state is unverified or unresolved gets every score `unavailable: unverified final state`. Nothing is imputed, and the count is reported.
- **Comparison points:** `before` = the case input; `after` = the evaluated state; `reference` = the private balanced material.

**Representation.**
- 1/6-octave base-ten bands, `fm = 1000·10^(x/20)` with edges `fm·10^(±1/40)`, for `x = −30…24` (≈31.6 Hz-15.8 kHz).
- The same Welch settings as §4.2, with the same leakage caveat.
- The runtime third-octave grid is reported as secondary, with the shared representation disclosed.

**Windows.**
- `full`: the whole clip.
- `edge-excluded`: frames from 0.5 s to `duration − 0.5 s`.
- A window shorter than `nperseg` frames is **empty**, and all its scores are `unavailable: window shorter than one Welch segment`. The windows are declared now, before any data.

**Band values.**
- `L_x(b) = 10·log10(P_x(b))` for `x ∈ {before, after, reference}`.
- **Frozen scoring support (clarified after review, 7 December 2026).** For each case, subject and window, the scoring-band support `S` is fixed **once, before any condition is scored**. `S` is the set of bands whose power is nonzero in **both the case input and the reference**. It depends only on prepared material, so it is identical for every condition, arm and run on that case. It is recorded in the private key with the case, and every distance and mean uses `S` and `|S|` as its denominator.
- **Zero-power bands in a compared output.** A candidate never shrinks its own denominator. If a band in `S` has exactly zero power in a compared output, that distance is reported as `unavailable: zero power in a frozen scoring band`, listing the band or bands and the condition. It is not computed over the remaining bands, and it is counted per condition. This is expected to be rare, because a bell filter cannot remove all power from a band.
- Bands outside `S` are listed once per case with the reason (`zero power in input`, `zero power in reference`).
- If `S` is empty, or the affected or unaffected subset of `S` below is empty, that score is `unavailable` or `not applicable` with its reason. There is no floor and no epsilon.
- The affected/unaffected split below is applied **within `S`** and is also frozen per case.

**Affected-band rule** (injected cases only).
- Let `G(f)` be the injected filter's nominal magnitude response in dB, evaluated privately from its recorded coefficients at the injection sample rate.
- A band is **affected** iff its `[low, high)` interval intersects the frequency interval where `|G(f)| ≥ |g_inj|/2`. This is the cookbook's own midpoint-gain bandwidth definition for a peaking filter, so no new threshold is introduced. The interval is found on a frozen evaluation grid of 1/96-octave spacing.
- All other bands are **unaffected**.
- For unchanged cases there are no affected bands; in-band scores are `not applicable`.

**Distances per subject and window**, with `D(b) = L_state(b) − L_ref(b)` for every band in the frozen support `S`; `before` and `after` use the same `S`:
- `LSD = sqrt(mean_{b∈S} D(b)²)`, plus the same over the frozen affected bands in `S` only (`LSD_in`) and the frozen unaffected bands in `S` only (`LSD_out`).
- `spectral_offset = mean_b D(b)`, an **unweighted mean of band dB differences**, and `shape-LSD = sqrt(mean_b (D(b) − spectral_offset)²)`. The spectral offset is a property of the band representation. It is **not** a level change, and it is labelled accordingly.
- `rms_change_db = 10·log10(MS_state / MS_ref)`, where `MS` is the pooled-channel sample mean square over the window (the `levels.py` convention). This is the **actual broadband level change**, reported separately from the spectral offset. A zero mean square in either state makes it `unavailable`.

**Change relative to the start.**
- Report `before` and `after` values of every distance and their difference `after − before`.
- The ratio `after/before` is reported **only when `before > 0`**.
- When `before = 0` (unchanged cases: the input equals the reference bit-for-bit, verified by hash), the ratio is `not applicable` and the absolute `after` distance is reported as introduced deviation.
- No minimum `before` value is introduced. Injected cases have `before > 0` by construction, and a case where this fails is reported as a preparation defect.

**Secondary diagnostics.** These are reported without implying a unique correct setting:
- frequency difference in octaves, `log2(f_prop/f_inj)`;
- gain-sum error `g_prop + g_inj`;
- `log2(Q_prop/Q_inj)`.
They are reported only when the final state holds an EQ slot on the injected track, and are `not applicable` otherwise.
- **Reporting:**
  - per case, subject and window: every score above, including its `unavailable` / `not applicable` reasons and excluded bands;
  - every proposal's parameters, attempts, retained/restored changes, calls and writes, failures and guard values;
  - the per-case budget components of §8.3.
  - There are no success thresholds and no significance tests. The final verified state is compared, never the best intermediate state (ADR-058 reporting rules).
- **Interpretation limits:** technical acceptance is not reference recovery, and reference recovery is not perceptual improvement. Any listening needs its own protocol.

---

## 9. Comparator (B1)

**Recommendation: leave B1 unresolved for the EQ study** and report:

- **B0:** unchanged input;
- **Oracle:** the private inverse filter, as an engineering upper bound with its edge limitations. It is never a runtime baseline;
- **Capability comparison:** the gain-only agent versus the gain-plus-EQ agent.

The only externally sourced candidate found is a long-term-average-spectrum matching rule. It is **not adopted** here. It would fit one bell on a permitted stem so that the study mix's relative band levels move toward a published commercial-mix average spectrum (for example Pestana et al., AES 135th Convention, 2013; the citation must be verified). Problems:

- the target is genre- and era-dependent and describes full mixes, not stems;
- stem choice needs an extra rule;
- any fitting window, smoothing and abstention rule are design choices.

It could be adopted only if the owner accepts its source, its parameters are fixed on non-study material, and it is reported as "a documented deterministic reference policy", not a competent EQ controller. A peak-picking inverse-bell rule would be invented from the challenge structure and is rejected under specification §7.

---

## 10. Increments, calendar and parallel work

| Inc. | Content | Depends on | Size | Target |
| --- | --- | --- | --- | --- |
| **E0** | This plan; owner and Codex review; decisions D1-D8 | — | — | 7-9 Dec |
| **E1a** | `peaking_eq_sos`, `bell_eq_initial_state`, `filter_bell_eq_chunk` and `apply_bell_eq` in `rendering/dsp.py` plus §7.1 tests. No records or integration. **Committed `1e960ba`.** | D2 | ~½ day | 7 Dec |
| **E1b** | `band_spectrum.py` kernel plus §7.2 tests (no analyzer wiring). **Committed `9275b8a`.** | D3 | ~½-1 day | 9-11 Dec |
| **E2a** | **Codec compatibility only, its own reviewed increment.** An ADR plus the `record_codec.py` allowlist mechanism: omit-when-default on encode and default-fill on decode, only for listed `(tag, field)` pairs. It is tested with test-local fixture classes or a temporarily registered list, with **no EQ record or field added**. Legacy byte-identity pins over existing stores, run files and exchanges are captured **before** the edit. Reviewed and approved before E2b. **Committed `79799dd` (ADR-061, Proposed).** | D1 | ½-1 day | 10-12 Dec |
| **E2b** | Equalization records and the trailing fields of §2.3-§2.6, registered in the E2a allowlist; record invariants and encode/decode tests. **Implemented, uncommitted (§13); `Action` union deferred to E2c.** | E2a approved | 1 day | 14-15 Dec |
| **E2c** | Capability, admission, preflight, gate, transitions, references, decision-round and renderer integration; scripted offline loops, restart, F3 regression | E1a, E2b | 1½-2 days | 15-17 Dec, may spill to Jan |
| — | **Break 18 Dec-4 Jan: no work assumed.** Before the break: archive state, record a restart note and leave the branch uncommitted or reviewed per owner. | | | |
| **E2d** | Packet `@9`, response `@5`, selection and refusal rules of §5, history, restart tests, size test | E2c | 1 day | 5-6 Jan |
| **E2e** | `FileBandSpectrumAnalyzer`, router wiring, definitions helper for the declared grid | E1b, E2b | ½-1 day | 6-7 Jan |
| **E2f** | Offline audited runtime composition (F8); scripted-transport tests only | E2d, E2e | 1-1½ days | 7-8 Jan |
| **Gate** | **9 Jan go/no-go (recorded decision):** if E2a-E2f are not integrated, reviewed and suite-green, EQ is reported as a tested tool with stated missing integration, and no EQ study is run. If go, E3 proceeds only with separate provider authorization. | | | 9 Jan |
| **E3** | Freeze protocol (§8); build cases; separately authorized provider pilot on HT04 (development) | Gate; owner material; authorization | 2-3 days | 9-13 Jan |
| **E4** | Native FL EQ: plugin parameter identity, conversion/calibration, restoration, export handoff | separate design | — | Not scheduled; no date promised |

- **Owner in parallel now:** HT04 composition and exports (§8.1); licence inventory; decisions D1-D8; written intent; optionally starting HT05 if a held-out test is wanted.
- **Must wait for the frozen protocol:** any injection, case manifest, private key, or measurement of HT04 variants.
- **Must wait for separate authorization:** provider calls.

Writing proceeds in parallel from the completed gain/feedback evidence; chapters 05-08 are not edited here.

**Schedule risk:** the plan leaves little slack before the 11-17 January draft week. If E3 slips past 13 January, it competes with writing and should be dropped in favour of reporting E1/E2 as engineering results.

---

## 11. Scientific limitations

- **What a bell can and cannot do:** one bell on one stem is a narrow capability. It is not comprehensive EQ and not a resonance detector. Band levels are descriptive, and no peak is labelled unwanted (SR-08).
- **Runtime grid resolution:** third-octave bands smear Q > ~4 changes across bands, which limits observable selectivity.
- **Idealized injections:** same-family injections are exactly invertible, and owner-composed songs and controlled perturbations are not expert or perceptual ground truth.
- **Sample size:** results from a handful of cases are per-case descriptions, with no population claim.
- **Development material:** HT04 becomes development material once it is inspected, so an untouched test needs HT05.
- **Linear-sum study mix:** it excludes master-bus nonlinearity and does not represent the native FL result.
- **Edge transients:** the zero-state start and truncated tail affect the clip edges, which is why both windows are reported.
- **Scripted evidence:** scripted decision makers prove contracts only, not model behaviour.
- **E1a numerical findings (7 December 2026):**
  - In float64 the response identities at DC and the gain-inverse product deviate by up to 1.6e-11 and 1.6e-9 respectively at 20 Hz / Q 20 / 48 kHz. The cause is coefficient rounding amplified near z = 1. These deviations are negligible for audio, but they mean "exact" is not literal at very low `f0/Fs`.
  - The Cookbook's digital bandwidth relation with the `w0/sin(w0)` term is **not exact** for the peaking filter's midpoint-gain edges. Measured deviation: 0.0006 octave at 1 kHz/Q 1, 0.022 octave at 4 kHz/Q 0.7, 48 kHz. The exact relation is the analog-prototype relation mapped through the prewarped bilinear transform. Q is therefore reported as the Cookbook design parameter, never as a measured bandwidth.
  - Cookbook Q's frequency-dependent warping makes the effective bandwidth narrower near Nyquist.

---

## 12. Decisions recorded after Codex review (7 December 2026)

These recommendations were accepted in the Codex review as the planning basis. Each stays open to an owner override before the increment that depends on it starts. Recording a decision here does not mark any work done.

| ID | Decision | Recorded position | Consequence |
| --- | --- | --- | --- |
| D1 | Storage compatibility | **Narrow codec omission allowlist (option A), as its own reviewed increment E2a with an ADR** | No run-store or run-file schema bump; gain-only encodings byte-identical; E2b waits for E2a approval |
| D2 | EQ envelope | **40-12 000 Hz, ±6 dB, Q 0.5-6 as run configuration; renderer domain wider and only tested numerically** | No minimum step, no quantization, no prescribed correction; not scientifically established ranges |
| D3 | Runtime spectral grid | **Base-ten third-octave, 26 bands, Welch Hann `nperseg` 32768, 50 % overlap**; half-octave fallback only if the E2d size test fails, decided before any study data are measured | Values are Welch estimates (§4.1), with leakage stated (§4.2) |
| D4 | Feedback comparison design | **Feedback criteria in both arms; B2/B3 differ only in the declared budgets of §8.3** | Disclosed difference from HT02 B2; the combined budget difference is the independent variable |
| D5 | B1 comparator | **Unresolved. No deterministic EQ comparator is adopted.** | **Recorded limitation:** the EQ study cannot test SR-01's B1 condition. It reports B0, the oracle upper bound and the gain-only versus gain-plus-EQ capability comparison. Any AI-versus-rule claim for EQ is excluded. An LTAS rule could be added only under the conditions in §9. |
| D6 | Injection | **Same peaking family, seeded parameter rule of §8.2**; exact invertibility disclosed; a mismatched-shape case only if time permits and is declared before calls | Idealized task; not perceptual ground truth |
| D7 | Proposal kinds carrying EQ | **Exploratory and diagnosis-based proposals; objective route blocked** | No EQ direction rule invented |
| D8 | E2f entry point | **Typed library entry point; no new CLI unless operator parity is requested** | Smaller increment; operator commands unchanged |
| Gate | January go/no-go | **9 January, as in §10** | If no-go, EQ is reported as a tested tool with missing integration; writing proceeds from gain/feedback evidence |

Possible conflict (recorded, not silently resolved): specification §8 lists "E2 plus pilot package" for 14-17 December. Under this plan, E2 integration finishes after the break (5-8 January) and the pilot waits for the 9 January gate.

---

## 13. Smallest useful first increment

**E1a (implemented 7 December 2026, uncommitted for Codex review):** `peaking_eq_sos`, `bell_eq_initial_state`, `filter_bell_eq_chunk` and `apply_bell_eq` in `adapters/rendering/dsp.py`, with the §7.1 tests in `tests/unit/test_bell_eq_dsp.py` (127 passed, including 8 regression cases for conversion and coefficient failures added after review). The architecture pin for `rendering.dsp` third-party imports now includes `scipy`. Failing-first: the new test module failed at collection with an ImportError before the kernel existed. It changes no record, storage, packet or loop behaviour, needs no ADR, and can be reviewed in one sitting. It settles the coefficient convention, zero-gain bypass, state carry and edge behaviour that every later increment depends on. Before E2a starts, legacy byte-identity hashes must be captured from the current HEAD.

**E2b (implemented 7 December 2026 from `79799dd`, uncommitted for Codex review):**

- *Records.* New `core/records/equalization.py` (`SetTrackBellEq`, `BellEqSetting`, `TrackEqState`, `ProjectEqState`, `BellEqBounds`, `TrackEqPermission`, `AvailableTrackEq`; imports only `identifiers` and `invariants`). `mix.EqRule` with the single value `rbj_peaking_sos_zero_state_truncated_before_gain`. Trailing fields: `ProjectState.equalization`, `ActionAdmissionPolicy.eq_permissions`, `RendererCapabilities.bell_eq`, `ActionCapabilityView.eq_actions`, `ProcessingSpec.eq_rule`, `RenderPlan.target_eq`, each defaulting to `None` or `()`.
- *Semantics kept.* One absolute bell slot per track (`ProjectEqState` refuses a second entry for a track); a stored `BellEqSetting` has nonzero gain, while `SetTrackBellEq` accepts zero gain because clearing is action handling (E2c); EQ state must match the snapshot's project, revision and known tracks, and each EQ track needs an explicit gain state; a DAW-controlled state cannot carry EQ. Bounds are configurable (positive frequency and Q, ordered endpoints, equal endpoints allowed); there is no minimum musical step and no built-in musical range.
- *Codec.* `OMITTABLE_DEFAULT_FIELDS` now holds exactly those six `(tag, field)` pairs. For each entry the tests show default omission, decoding of the old stored form, byte-stable non-default round trips, refusal of a malformed value, refusal of an explicitly stored default as non-canonical, and that other fields keep the exact field-set rule.
- *Byte identity.* Three more legacy pins (render plan, capability view, DAW state) were captured at `79799dd` before any record edit and are asserted next to the nine E2a pins, which are unchanged. The scratch schema-2 store created before E2a reopened under E2b with equal run ID, initial reference and events.
- *Deliberate test updates.* Five existing exact-shape pins now list the trailing fields explicitly (original fields still exact and required): `test_action_capabilities.py`, `test_processing_spec.py`, `test_processing_state.py` (two), `test_public_contracts.py` (two signature baselines), and the E2a "allowlist is empty" test. The architecture record-import graph and record inventory include `equalization` and `EqRule`.
- *Failing-first.* `test_equalization_records.py` failed at collection with `ModuleNotFoundError` before the module existed.

**Staging adjustment (reported before broadening scope).** `Action.operation` stays `SetTrackGain` only; `Action` refuses `SetTrackBellEq` (a test pins this). Widening the union in E2b would have exposed the following gain-only consumers, which read `operation.gain_db` or construct `SetTrackGain` unconditionally. They are E2c work, with explicit dispatch and refusal, never coercion of EQ into gain:

- core admission: `admission.admit_action` and the metadata `preflight_execution` (also ignores state EQ and `eq_rule`), `admission/daw.py`;
- decision support: the decision-gate objective route (`_current_gain_db`, `value_db`) and `decision_round` (`_unchanged_gain`, advertised gain bounds);
- loop: `loop/transitions.py` (`validate_gain_execution`; `derive_candidate_project_state` builds a `ProjectState` without `equalization`), `loop/references.py` (`_validate_candidate_gain_change`), `loop/daw_transitions.py`, DAW correction;
- records: `coordinator_progress.py` and `coordinator_runtime.py` (gain-specific checks), `daw.py`;
- adapters: `GainMixProcessor` (ignores `RenderPlan.target_eq`), `fl_studio/serialization.py`, the decision-agent response parser (builds `SetTrackGain`) and request packet history (`set_track_gain`).

Exposure until E2c, and the staging boundaries that close it (added 7 December 2026 after Codex reproduced the offline path): an EQ-bearing `ProjectState` can be constructed and stored, but nothing derives or renders one. The DAW path fails closed (DAW plus EQ is refused by the record). Before these boundaries, the offline path accepted an EQ-bearing state in preflight, `GainMixProcessor` returned a `RenderedCandidate` of gain-only audio for a plan with `target_eq`, and candidate derivation silently dropped the previous state's EQ. Three temporary refusals now replace that, each marked in code as a staging boundary that E2c replaces with supported behaviour:

1. `preflight_execution` step 1b returns `PreflightRejected` with the new code `PreflightCode.UNSUPPORTED_EQ_STATE` for any state carrying EQ, on the target or another track. E2c narrows this code to states whose EQ the processing spec cannot render (no `eq_rule`), so the value stays meaningful in stored records.
2. `GainMixProcessor` refuses, as a wiring `ValueError` before any file access, a plan with `target_eq` or a bound workspace state carrying EQ; the tests show that the workspace directory stays empty.
3. `derive_candidate_project_state` raises `ValueError` for a previous state carrying EQ instead of dropping it.

Failing-first: the seven new regressions failed before the checks (preflight returned `MetadataReady`, the processor rendered, derivation returned a state without EQ). EQ records stay constructible and serializable; legacy gain execution is unchanged (a gain-only plan still renders, and the existing preflight, processor and transition tests pass). The two `PreflightCode` enum pins list the new value. No admission, rendering, packet, analyzer or runtime integration was added in E2b.


### E2c - Offline EQ execution (7 December 2026; uncommitted for review)

This supersedes E2b's execution limitations and temporary refusals above. E2d/E2e/E2f are not started. Action now accepts gain or bell EQ; the existing offline coordinator can execute either with scripted decisions. No native EQ or provider-backed offline EQ run is claimed.

Implemented responsibilities:
- Independent EQ permissions/capability intersections; protected tracks, inclusive bounds and no clamping/minimum step.
- Preflight carries the complete target bell/gain chain, requires the EQ rule for requested or retained slots, and checks Nyquist.
- Processor: immutable input -> one bell -> absolute gain -> current linear stem sum. Newly filtered target outputs cite gain_eq_mix_processor@1; gain-only target calculations keep @1 and the unchanged numerical path.
- Derivation/reference checks preserve gain on EQ actions and all EQ on gain actions, replace/clear one slot, preserve non-target state/audio and refuse inconsistent candidates.
- Feedback handles exact unchanged slots without another attempt/render, including after the attempt budget is exhausted. Existing no-change, abstention, budgets, candidate verification and recovery remain in use.
- Objective direction rules refuse EQ. Native DAW admission/gate/coordinates/records/derivation/serialization explicitly remain gain-only. The new durable refusal codes and EQ no-op termination are additive; old enum ordering remains a prefix.
- Existing provider packets refuse EQ capability/state/history until E2d, rather than hide a capability or serialize a bell as fader gain. Prompt and response versions are unchanged; response.py is untouched.

Evidence:
- New tests: test_eq_execution.py, test_eq_loop.py, test_eq_offline_loop.py and test_eq_boundaries.py (50 cases total).
- Initial execution tests: 22 failed, 1 control passed before implementation (Action refused EQ, renderer staging refusal, lost-state derivation). After the numerical/state implementation all 23 passed.
- Initial loop fixture used the wrong renderer field name; corrected that fixture before assessing missing behavior. Then 11 loop cases failed on gain-only coordinator dispatch, with 1 budget control passing. These failures preceded the coordinator changes.
- Complete new test set: 50 passed. These include real synthetic WAV rendering and fresh level analysis; rejection, uncertain/render failure, source immutability and closing/reopening a real SQLite trace. This is persisted-trace reconstruction, not resumed provider-backed offline execution.
- Focused integration plus architecture: 1150 passed. A first broader focused pass exposed a missing SetTrackGain import in the changed DAW suspension check; fixed it. Other failures were explicit enum/architecture inventories or E2b staging tests now replaced by support; legacy byte pins were retained.
- Six deliberately broken temporary source copies were caught: omit the EQ kernel, lose slots on a gain change, ignore EQ permission bounds, ignore unchanged EQ, drop target EQ from the render plan, and hide EQ from the old provider interface. Two initial multiline anchors needed newline normalization for CRLF; only temporary copies were involved, and all six final probes were caught.
- Broad consumer check (99 modules plus architecture): 5241 passed, 4 skipped, 1 outdated termination-count/group baseline failed. Source/test hashes matched at start and end. Updated that test to include the new EQ no-op outcome; no product code changed afterwards. Final affected follow-up: 434 passed. Ruff check/format and git diff --check pass. This is targeted validation, not the full suite. Original output, hashes, retrospective staged-check notes and review-summary.json are retained under study evaluation/eq-e2c-software-review-v001.

Deviations and limits:
- Retain the existing validate_gain_execution public name and private candidate-check name for compatibility; their track-operation validation now covers EQ too. No coordinator_runtime field or record extension was needed: the existing RunRenderRequest already carries the complete plan and before-state artifact references.
- Normalized BellEqSetting is exposed through SetTrackBellEq.setting; inclusive membership through BellEqBounds.contains. These add no stored fields or codec defaults.
- Native/proposal refusal handling is included now because widening Action without it would expose old consumers. The future response/parser expansion is not implemented early.
- No perceptual, resonance-detection or musical-performance claim. Spectral measurements are not wired into the loop until E2e. No full suite, study audio, provider, MIDI, installation, private-reference access or commit.


### E2d implementation clarification (7 December 2026)

The stored ProcessingSpec.eq_rule selects packet 9 / response 5, rather than renderer support plus EQ permissions. This keeps the gain-only comparator on the same interface while permissions determine actual controls. An EQ-only prompt 8 changes the three gain-only wording passages; prompt 7 and legacy request bytes remain unchanged. This supersedes the earlier selection wording in section 5.

E2d implements request projection, operation-specific schema/parser, current slot and history, immutable context recovery from stored RunRequest, and exact exchange replay/provenance checks. Full provider-backed offline runtime restart remains E2f; spectral observation wiring remains E2e. No new run-file option, record field, musical threshold or native EQ support is added.

E2d final verification: 341 passed on the final source/test tree; hashes identical at start and end. The new E2d tests contribute 32 cases. Lint, formatting and whitespace checks pass; no full suite or live operation. Work remains uncommitted for review.


### E2e implementation status (7 December 2026, uncommitted)

Implemented FileBandSpectrumAnalyzer, spectral_range_level_db@1 / relative_band_level_db@1, the 27-job band_spectrum_definitions helper and tested real-WAV routing through the unchanged AnalysisRouter. Narrow private file-analyzer hooks reuse batch validation, capture, frame bounds, clock and identity semantics. Legacy level observation encodings remain pinned. Spectra are calculated once per artifact/frame window per call; no cache survives a call. SciPy import is lazy on actual spectral estimation so the existing level-only startup test remains unchanged. Numerical spectrum/filter algorithms are unchanged.

Section 4.2 Nyquist clarification: a frequency scope above the source Nyquist cannot be represented as a valid core Observation, even when unavailable. The analyzer therefore refuses that job before reading files; a valid lower-band request whose full denominator grid cannot be estimated returns Unavailable. No core contract or denominator is relaxed. ADR-064 records this deviation. Runtime composition remains E2f; this does not introduce a detector or study result.

E2e final verification: 24 new tests; 546 passed in the combined final selected suite, source/test hashes unchanged throughout. Three verified-copy faults caught; lint, format and whitespace checks clean. No full suite, study audio or live operation. Retained evidence is in evaluation/eq-e2e-software-review-v001 under the existing development study. Uncommitted for review; E2f is not started.


### E2f implementation status (7 December 2026, uncommitted)

Implemented the typed OfflineAgentRuntime library entry point. It composes existing audited decisions, the level/band analyzer router, immutable-source renderer, integrity inspection, budgets, verification, acceptance and recovery. No CLI or live operation. request.json and existing SQLite stores freeze the exact request and evidence. Only provider transport, clock and identities are injected.

Necessary design addition: OfflineAgentBinding is a new registered subtype, with explicit null diagnosis policy and canonical local settings. Existing bindings demand an experimental masking policy, so reusing one would require dummy masking preparation or falsely describe the run. The offline source reports every family UNAVAILABLE/no method/no candidates; this is not an all-clear. Core checks retain that meaning and existing P1 checks remain active whenever actual P1 observations are present. The old provider records and optional-field allowlist are unchanged. DAW status handles absent diagnosis references; native runtime ownership is unchanged.

Reopen validates exact stored request/context and audit/proof consistency for inspection, without constructing provider transport or receiving credentials. It does not resume an interrupted offline run, matching existing coordinator semantics. All reopened instances refuse start, including prepared stores. Existing feedback/admission behavior is kept, including follow-up after a rejected proposal. ADR-065 records these decisions and limits.


E2f final verification (7 December 2026): the single full suite passed 9101 tests, skipped 5, with no failures in 557.26 s. All source/test Python hashes are identical at start/end. Four skips are platform-specific; the fifth is the pre-existing wrong-specification shape refused by core. The 23 new runtime tests, focused 343-test run, three caught faults, lint/format (373 files), whitespace checks and unchanged dependency files form the engineering evidence. Documentation only was appended during/after the full run. Retained outputs and review summary are in evaluation/eq-e2f-software-review-v001 under the existing development study. E2c through E2f remain uncommitted for review; no live provider, MIDI, study audio, installation or commit.


E3 drafting update (7 December 2026): the concrete protocol is now a draft at protocols/eq-study-v001/protocol.md under the consolidated study, SHA-256 10beb9cdd24fc7730cdb69af1ba64905e8cddaed019aa664242b20025c802864; not frozen and no variants/calls prepared. It proposes 30 agent runs / at most 90 calls, explicit common headroom provisioning and scoring/presentation conventions. Owner review and a frozen preparation/RNG addendum precede injections. Packet-9 inherited gain-only glossary wording was corrected tests-first while drafting; 139 affected tests pass, legacy byte pins unchanged. The full-suite result above predates this wording-only change.
