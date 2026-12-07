# Partial masking reporting — P1 implementation plan (draft for Codex review)

Date: 7 December 2026. Status: draft plan, reviewed 7 December 2026: recommendations D1–D6 approved; B9 and B11/D3 amended after review. No production or test code has been changed. It implements nothing and authorizes no provider call, MIDI, rendering, installation, dataset preparation or commit. Source baseline: d18e36d plus other contributors' uncommitted documentation and thesis edits. Leave those untouched, especially `docs/report/chapters/05`–`08`.

Inputs: `2026-12-07-partial-masking-feedback-implementation-brief.md` (P1 section) and `2026-12-07-masking-feedback-availability-review.md`, checked against the current code. P2 (run-file schema 6, packet @8, runtime assembly) is out of scope. Nothing here wires the new metrics into the owned runtime, the decision packet or any run file.

## 1. What the code does today (facts the plan depends on)

- `adapters/dsp_analysis/directional_analysis.py`:
  - The full experimental catalogue `EXPERIMENTAL_METRICS` (7 metrics) lives here, in the adapter. `_unit()` looks up RAW, QUALIFIED and EXPERIMENTAL units.
  - `_plan()` rejects any metric outside those catalogues ("metric is not in the P1 catalogue") and refuses experimental metrics when the plan has no experimental policy.
  - `_experimental_values(masker, target, fixed, policy, noise, quiet)` computes `experimental_cell_flags` on the frozen cells and the margins `directional_masking_margin_db(masker.thm, target.en)` at those cells. It sets the first matching reason, in this priority order: `n < minimum_cells`, then target silent, then target low energy, then invalid masker, then nonfinite flags or nonfinite margins.
  - Invalid masker = `(masker_low_energy & ~(masker_silent & quiet_floor)) | (masker_silent & ~quiet_floor)`.
  - It returns `(result, audit)`. The audit already persists the policy, digests, frozen `cells`, `cell_count`, the noise reference, baseline sources and every current flag (7 keys, including `quiet_elevation_insufficient`, which current validity does not use).
  - `robust = values > policy.margin_deadband_db`, a strict comparison.
- Evidence versions are chosen per plan in `analyze()`: "4" for the float64 profile, else "3" with an experimental policy, else "2" for exact dual mono, else "1".
  - The payload already contains the full-clip `masker_threshold`, `target_energy`, `masker_energy` (schema ≥3) and the `margin_db` grid (`null` = undefined).
  - It also contains `calls.*_nonzero_samples`, `quiet_floor.q` and `experimental`.
  - One content-addressed file is written per `(pair, interval, masker artifact, target artifact)` group and backs every observation in that group.
- `verify_evidence()` binds the file hash, canonical form, schema/version, specification, analyzer, observation membership, sources, scope, direction, support digest, profile, float provenance and the experimental audit against the manifest and current source hashes.
  - It recomputes no scalar.
  - It currently requires version "4" whenever the profile is float64.
- **Core:** `core/records/analysis.py` `AnalysisEvidenceReference.__post_init__` hard-codes the allowed evidence versions `"1"`–`"4"`. The brief's file list does not mention this.
- **Core:** the diagnosis-subset vocabulary is `core/records/masking_diagnosis.py` `EXPERIMENTAL_DIAGNOSIS_METRICS`. Its 3 entries are consumed by `core/diagnosis/masking.py` and `drivers/agent_runtime.py`. `core/records/masking_measurement.py` holds profile, method and geometry identities but no metric catalogue.
- `core/diagnosis/masking.py` resolves job observations by exact `(metric, scope)` identity. Extra observations with other metric identities can neither satisfy nor make ambiguous a legacy job.
- **Tests:** the helper `tests/unit/test_experimental_masking.py::measure()` defaults to every key of `EXPERIMENTAL_METRICS`.
  - Several tests assert `schema_version == 3`.
  - `test_p1_dual_mono.py` already pins a legacy evidence fixture byte for byte.
  - `masking_support.World` uses a fixed `Clock` and sequential `Tokens`, so evidence bytes are deterministic.
- **Architecture:** `tests/architecture/test_core_records.py` keeps an exact public-name inventory for `masking_measurement`. `tests/architecture/test_adapters.py` keeps exact import edges per `dsp_analysis` module.

## 2. Files and responsibilities

| File | Change | Responsibility |
| --- | --- | --- |
| `core/records/masking_measurement.py` | add constants only | `P1_PARTIAL_COMPLETION_REPORT = VersionRef("p1.experimental.partial_completion", "1")` and `P1_PARTIAL_METRICS`, an ordered tuple of `(VersionRef, unit)` for the six metrics. No new record type, field or invariant. |
| `core/records/analysis.py` | one-value change | `AnalysisEvidenceReference` also accepts evidence version `"5"`. Nothing else in core changes. |
| `adapters/dsp_analysis/partial_masking.py` (new) | pure helper, NumPy only | `classify_partial(flags, margins, deadband) -> PartialCompletion`, an adapter-local frozen result with per-cell classes and integer counts. No I/O, no records, no DSP kernel. |
| `adapters/dsp_analysis/directional_analysis.py` | extend | Separate `PARTIAL_METRICS` unit map (built from the core tuple), with `_unit` and `_plan` acceptance. Partial values come from the same flags, margins and frozen cells as `_experimental_values`. Adds the schema-5 evidence block, per-group evidence version and schema-5 verification with recomputation. |
| `tests/unit/test_partial_masking.py` (new) | pure helper | Semantics, edge cases and the exhaustive ternary/binary enumeration. |
| `tests/unit/test_partial_masking_analysis.py` (new) | analyzer and evidence | Real analyzer on synthetic WAVs, legacy byte pins, schema 5, verifier tampering, float64 profile, diagnosis non-interference. |
| `tests/architecture/test_core_records.py`, `test_adapters.py` | inventory | Add the three deliberate names, and an edge entry `partial_masking: (set(), {"numpy"})` with a dated comment. |
| `docs/decisions/0059-partial-masking-completion-report.md` (new, Proposed), `docs/decisions/README.md` index, `docs/research/research-log.md` (append), outcome section appended to the brief | docs | Records P1 only. P2 later extends or supersedes it through its own entry. See decision D6. |

Unchanged on purpose: `core/records/masking_diagnosis.py`, `core/diagnosis/masking.py`, `adapters/dsp_analysis/masking_preparation.py`, `analysis_router.py` (it routes by analyzer identity, already sufficient), the analyzer identity `p1_directional_analyzer@1`, every driver, the decision agent, prompt and packet, device and profile code, existing fixtures and all study artifacts.

## 3. Metric identities and evidence format

### Metrics (all `@1`, analyzer `autonomous_mixing.p1_directional_analyzer@1`, requested explicitly)

| Metric | Unit | Value (N = `len(fixed.cells)`, original order) |
| --- | --- | --- |
| `p1.experimental.partial.valid_support_cells` | cells | v |
| `p1.experimental.partial.unknown_support_cells` | cells | u = N − v |
| `p1.experimental.partial.known_robust_cells` | cells | k (valid cells with margin > deadband) |
| `p1.experimental.partial.maximum_possible_robust_cells` | cells | k + u |
| `p1.experimental.partial.robust_fraction_lower` | fraction | k / N; `Unavailable` when N = 0 |
| `p1.experimental.partial.robust_fraction_upper` | fraction | (k + u) / N; `Unavailable` when N = 0 |

N itself remains `p1.experimental.support_cells@1` and is not duplicated. Counts are `MeasuredScalar(float(count), "cells")`, matching the existing support count. Fractions are plain float division using the original N.

For N = 0, the four counts are `0.0` and the fractions are `Unavailable("experimental fixed support has no cells: the completion fraction is undefined")`. They are never NaN.

### Unknown and known classification (mirrors `_experimental_values`, per cell)

`unknown = target_silent | target_low_energy | invalid_masker | nonfinite_flag | ~isfinite(margin)`, with `invalid_masker` exactly as today.

- `quiet_elevation_insufficient` is deliberately not used.
- `known_robust = ~unknown & (margin > deadband)`. Equality is not robust.
- `minimum_cells` is not applied: partial values are descriptive below the legacy minimum, and legacy observations keep their Unavailable result.

### Evidence schema 5 (only for a group whose request includes at least one partial metric)

Schema 5 is the full schema-3 payload (PCM) or schema-4 payload (float64 profile), with every existing field and source metadata unchanged, plus one top-level block:

```json
"partial": {
  "report": ["p1.experimental.partial_completion", "1"],
  "support_digest": "<fixed.digest>",
  "policy_digest": "<policy.digest>",
  "cell_count": N,
  "cell_class": ["robust" | "not_robust" | "unknown", ...],
  "unknown_predicates": {"target_silent": n, "target_low_energy": n, "invalid_masker": n, "nonfinite": n},
  "valid": v, "unknown": u, "known_robust": k, "maximum_possible_robust": k + u,
  "fraction_lower": k / N or null, "fraction_upper": (k + u) / N or null
}
```

- `cell_class` is aligned with `experimental.cells`.
- `unknown_predicates` counts overlap. They are labelled as overlapping and are descriptive only, not observations.
- The prepared-plan digest still identifies support and policy only. The algorithm is identified by `report` and the metric identities, and the analyzer version is not changed.

## 4. Compatibility

- **Observations:** legacy-only requests produce identical observations, the same observation-ID sequence and byte-identical evidence. They keep the current versions 1–4. Neither `EXPERIMENTAL_METRICS` nor `summarize()` changes meaning, and `measure()`'s default request stays legacy.
- **Mixed requests:** a group with legacy and partial observations gets schema 5. Legacy observations in it keep exactly the values they would have had alone. Groups in the same request without partial metrics keep 3/4 (decision D2).
- **Stored records:** no new record type or field. `AnalysisEvidenceReference` only gains `"5"`, so existing encodings are unchanged and pinned in a test. Old run stores and evidence files are never rewritten.
- **Verifier on versions 1–4:** behavior unchanged, with two additions:
  - A partial-metric observation backed by a version below 5 is refused.
  - A version below 5 containing a `partial` key is refused.
  - The float rule becomes "float64 profile requires version 4 or 5". For schema 5, PCM against float is distinguished by `doc["profile"]`, as it already is.
- **Diagnosis:** unchanged. Jobs still bind exactly three metrics, and the new identities cannot match them.
- **R5A replay** (`drivers/decision_evidence.py`) calls `verify_evidence` and therefore inherits schema-5 support without edits.

## 5. Tests first, with the failure each must expose

Run every new test before implementation and record its outcome. Controls are expected to pass before and after.

**A. `test_partial_masking.py` (pure helper).** Before: collection fails with `ModuleNotFoundError`.

1. All valid, mixed, one unknown, all unknown (v = k = 0, range [0, N]), N = 0 (zero counts, fractions undefined, no division).
2. Equality: margin exactly equal to the deadband is `not_robust`; the next float up is robust.
3. Masker cases: the silent masker at the quiet floor stays valid even when `masker_low_energy` is set. A silent masker off the floor is unknown, and so is a non-silent low-energy masker.
4. Target silent or low energy is unknown. A nonfinite energy flag, or a nonfinite margin with finite flags, is unknown.
5. `quiet_elevation_insufficient` alone does not create unknown. This pins the deliberate non-use.
6. Exhaustive check, using an oracle written independently in the test: every ternary cell pattern of length 1–6 (1,092 patterns), with every binary completion of the unknown cells (5,460 completions).
   - Conservation: v + u = N and 0 ≤ k ≤ v.
   - Every completion's robust count lies in [k, k + u], and both ends are reached.
   - Fractions use N, never v.
   - This checks the arithmetic only.

**B. `test_partial_masking_analysis.py` (real analyzer, synthetic WAVs from `experimental_world` / `change_source`, temporary stores).**

1. **Legacy pins, controls that must pass now.** Pin the evidence SHA-256 and observation tuples captured before any edit for:
   - a legacy-only experimental request (schema 3);
   - the float64 profile (schema 4);
   - a raw-only request;
   - a codec encoding of a version-3 `AnalysisEvidenceReference`.
2. **Core:** `AnalysisEvidenceReference(schema=…@5)` constructs, while `@6` is refused. Before: `ValueError("unsupported analysis evidence schema")`.
3. **Catalogue separation:** the six identities and units match section 3. The partial catalogue and `EXPERIMENTAL_DIAGNOSIS_METRICS` do not overlap, and the latter is still the original three entries. Before: `ImportError`.
4. **All valid:** partial metrics give u = 0 and v = N, and k equals the legacy `robust_exceedance_cells`. Before: `PortFailure(UNSUPPORTED, "metric is not in the P1 catalogue")`.
5. **Cut transition:** lowering the masker amplitude pushes some frozen cells below the energy floor.
   - Legacy robust count, run, median and fractions stay `Unavailable` with today's reason.
   - Partial metrics are finite, with u > 0 and v + u = N.
   - The support count still equals the frozen N.
6. **Boost transition:** a target or masker raise that keeps or restores validity. Assert only the actual measured values; assume no gain-to-metric monotonicity.
7. **Edge cases:** below the legacy minimum, partial counts are present while legacy metrics are unavailable. For a silent world (N = 0), counts are zero and fractions are unavailable.
8. **Non-interference:** the same request with and without partial definitions gives identical legacy results. `core.diagnosis.masking` gives the same result or candidates on both observation sets.
9. **Schema 5 evidence:**
   - The group with partial metrics has version 5 and a `partial` block equal to the helper's result.
   - A mixed file cannot equal the legacy file byte for byte, because `observations` gains the partial entries and `schema` and `partial` differ. Compare in three parts against the legacy-only run of the same world:
     - every payload key other than `schema`, `observations` and `partial` is equal;
     - the legacy entries in `observations` are equal, in the same order and with the same IDs;
     - the additions are exactly the requested partial entries plus the `partial` block, and the schema version is 5.
   - Byte-exact pins (B1) apply only to legacy-only requests.
   - On the float64 profile, version 5 keeps `analysis_transform` and `analysis_sha256`.
   - A legacy-only group in the same request keeps 3.
10. **Restart:** `world.make().verify_evidence(response)` passes on a new analyzer instance.
11. **Tampering.** Rewrite canonically, re-hash and replace the reference so that the semantic check, not the hash check, catches each case. Each edit must contradict what is recomputed from the rest of the file:
    - partial counts, denominator, `cell_class` or `report`;
    - a stored current flag or `margin_db` value that disagrees with its recomputation;
    - a persisted energy value changed far enough to flip a recomputed flag or class, for example pushing a valid target cell below the energy floor, while the stored flags and block are left unchanged;
    - `experimental.cells` or support digest;
    - source hash against the state;
    - the observation's value or unit, which is not in the file.
    - Also: a partial observation pointed at version-3 evidence, and a version-3 file with an injected `partial` block.
    - Each must raise `ValueError` naming the relevant reason.
    - Scope: this checks internal consistency, not authenticity. A coordinated rewrite of the arrays, flags, block and observations, or an energy edit that stays on the same side of every threshold, can pass, and no test claims otherwise. Recomputation uses the pinned noise reference and quiet floor that the verifier already checks. No waveform reanalysis is added.
12. **Failure paths stay failures:** a changed sample geometry, a missing manifest or an unreadable source still returns `PortFailure` with no partial values and no evidence. No provider or MIDI object is constructed, which follows by construction because no driver is involved.

**Deliberate faults after green**, each reverted:
- (a) divide by v instead of N → A6 fails;
- (b) upper count = k, treating unknown as not robust → A6 fails;
- (c) drop the quiet-floor exception → A3 fails;
- (d) `>=` deadband → A2 fails;
- (e) verifier trusts stored counts without recomputation → B11 fails.

Record which tests caught each fault.

## 6. Implementation sequence

1. **Baseline.**
   - Run `git status --short` and keep the list.
   - Run `uv run --no-sync pytest -q tests/unit/test_experimental_masking.py tests/unit/test_directional_analysis.py tests/unit/test_r5a_analysis_evidence.py tests/unit/test_float_analysis_ingress.py tests/unit/test_p1_dual_mono.py tests/architecture`, which must be green.
   - Capture the B1 pins with a throwaway scratchpad script and paste the values into the test.
2. **Tests.** Write A and B, run them, and record failures (A collection error; B2–B12 failing for the stated reasons; B1 passing).
3. **Core.** Add the constants and the `"5"` allowlist value, then update the core-records inventory. B2/B3 should go green.
4. **Helper.** Add `partial_masking.py` and its edge entry. A goes green.
5. **Analyzer.** In `directional_analysis.py`, in this order:
   - add the `PARTIAL_METRICS` map and extend `_unit` and the experimental-policy check in `_plan`;
   - have `_experimental_values` also return the `PartialCompletion` computed from the flags and margins it already has;
   - map it to observations only for requested partial metrics;
   - choose the version per group (5 if any member metric is partial) and add the `partial` block in `_evidence_payload` only then;
   - update the top docstring (one paragraph).
   - B4–B9 should go green.
6. **Verifier, schema 5 only.**
   - Require an experimental policy and the `report` identity.
   - Rebuild the flags at the frozen cells with `experimental_cell_flags` from the persisted `masker_energy`, `target_energy`, `masker_threshold`, `calls.*_nonzero_samples`, the already-verified noise reference, Q and the manifest policy.
   - Rebuild the margins with `directional_masking_margin_db` from the persisted T_A and E_B, and compare them with the persisted `margin_db` and `current_flags` (decision D3).
   - Recompute `classify_partial`, compare it with the block, then compare every partial observation's `MeasuredScalar` or `Unavailable` and its unit.
   - Add the two cross-version refusals and the float rule "4 or 5". B10–B11 should go green.
7. **Docs.** Write ADR-059 (Proposed, P1 scope), the index line, a research-log append and an outcome/deviation section appended to the brief.
8. **Verify.** Run the faults from section 5, the commands below and `git diff --stat`, which should show only the files in section 2. Leave everything uncommitted.

Verification commands:

```powershell
uv run --no-sync pytest -q tests/unit/test_partial_masking.py tests/unit/test_partial_masking_analysis.py tests/unit/test_experimental_masking.py tests/unit/test_directional_analysis.py tests/unit/test_r5a_analysis_evidence.py tests/unit/test_float_analysis_ingress.py tests/unit/test_p1_dual_mono.py tests/unit/test_masking_diagnosis.py tests/unit/test_experimental_masking_diagnosis.py tests/unit/test_analysis_router.py tests/architecture
```

```powershell
uv run --no-sync ruff check src/autonomous_mixing/adapters/dsp_analysis src/autonomous_mixing/core/records tests/unit/test_partial_masking.py tests/unit/test_partial_masking_analysis.py tests/architecture
```

```powershell
uv run --no-sync ruff format --check src/autonomous_mixing/adapters/dsp_analysis/partial_masking.py src/autonomous_mixing/adapters/dsp_analysis/directional_analysis.py src/autonomous_mixing/core/records/masking_measurement.py src/autonomous_mixing/core/records/analysis.py tests/unit/test_partial_masking.py tests/unit/test_partial_masking_analysis.py
```

No full suite for P1. The brief places one clean full suite after P2. Do not format the whole project.

## 7. Deviations from the brief, contradictions and open decisions

**Deviations needed by the code:**

1. `core/records/analysis.py` must change by one allowed value (`"5"`), or no schema-5 reference can be constructed. The brief's P1 file list omits it.
2. The brief places the constants "alongside the existing experimental vocabulary" in `masking_measurement.py`. That vocabulary actually lives in the adapter (`EXPERIMENTAL_METRICS`) and in `masking_diagnosis.py` (the diagnosis subset). The plan still puts the new catalogue in `masking_measurement.py`, as constants only, so that P2's decision-agent adapter can import the identities without an adapter-to-adapter edge. The adapter's unit map is derived from it.
3. The current verifier rule "float ingress requires schema-four evidence" must become "4 or 5". Schema 5 means "the 3/4 payload plus a `partial` block". The version number no longer distinguishes PCM from float64 by itself; `doc["profile"]` does, as already checked.
4. "Eligibility transition" in brief test 4 is read as a validity transition (cells leaving the energy screen). A change in dist10 call eligibility or sample geometry is already refused before measurement and stays a failure, per B12.

**Decisions for Codex review (recommendation first):**

- **D1, helper as its own module.** Recommendation: yes. It is shared by `analyze` and `verify_evidence`, needs the exhaustive test without I/O and has a NumPy-only edge. The alternative is a private function inside `directional_analysis.py`, which is smaller, but it would grow a 756-line module and make A6 depend on analyzer imports.
- **D2, choose the evidence version per evidence group, not per request.** Recommendation: per group. Only files that actually back a partial observation change, which is the strictest reading of "only requests selecting supplemental metrics".
- **D3, verifier strength.** Recommendation: recompute the flags and margins at the frozen cells from the persisted arrays. The brief's minimum, recomputing only from persisted flags, would let a consistent tampering of flags, block and observation pass, so B11's "changed flags" case would be hollow. The extra cost is pure arithmetic on persisted data, with no audio read, applied to schema 5 only. Legacy verification is not extended. Accepted with a narrowed claim (review, 7 December 2026): this verifies the internal consistency of the stored arrays, flags, margins, classes, counts and observations against the pinned noise reference and quiet floor. It does not verify authenticity: a coordinated rewrite, or an energy change that flips no threshold, is not detectable without reanalysing the audio, and P1 does not add that.
- **D4, evidence contents.** Should the block keep per-cell `cell_class` and the overlapping `unknown_predicates` counts? Recommendation: keep both for audit readability; both are recomputed and checked. The minimal alternative stores only the counts.
- **D5, unavailable wording.** The N = 0 fraction reason wording above is a proposal. No other new `Unavailable` text is introduced.
- **D6, ADR timing.** CLAUDE.md requires an ADR for the new evidence schema and identities. Recommendation: ADR-059 (Proposed) now, limited to P1, and P2 adds its own amendment entry or ADR. The brief's documentation section sits after P2, which could be read as "one ADR at the end".

**Not contradictions, but limits to keep visible:**

- A partial range is a combinatorial completion of an experimental classification. It is not confidence, probability, audibility or a balance target.
- The run metric stays legacy-only, and no persistence bounds are added.
- HT02 diagnostics (639–731 of 3,685) are not a test oracle and are not used in unit tests.
- An optional read-only cross-check of the new helper against the frozen HT02 evidence may be reported afterwards as a diagnostic, never as validation or a tuning target.
