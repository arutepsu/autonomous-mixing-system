# HT02 S2 — calibrated two-way production profile (draft for review)

Date: 2026-12-02. Planning only: no implementation, installation, provider call or live command authorized by this document. Extends S1 at c5dafb44bd8dd92f5afa78f5dcc57a193e6d9124. Reuse the current coordinator, signed gain action, journal, import, verification and recovery; no new agent, framework, detector or prompt.

## Evidence and owner range approval

Owner approved proceeding with normalized [0.80, 0.995] after receiving the completed S1 results. This records the approval, not authenticated authorship/time proof. Source evidence: test/development-data/house-mixing-study-v001/live/HT02/calibration-001/ (run ht02cal20261202a, digest 4df14477e9a5dc1f49bae8bd7eeb89d71d6f91076afe2722345965bad59d62a3). Repository verdict H_accepted; independent computation agreed. Twelve primary points visited twice, maximum curve error 2.3941968638752087e-6 dB, maximum stored normalized error 4.470348535789981e-10, repeat difference 0.0 dB. All 49 write replies fresh; planned restoration and final inspect exactly matched the start.

Scope: HT02 Live Calibration v001, insert 5 Bass, Producer Edition v26.1.7 [build 5654], API 45. Start normalized 0.9074999997392297 / 3.03476881980896 dB. This is sampled-point/repeat evidence in one session, not a drift test or continuous-range measurement; between-point conversion relies on H. Staging 0.78 and 1.00 grants no production authority.

## Desired behaviour

Add exactly one literal HT02 profile, selected as ht02-live-calibration-v001, with conversion wire ID fl-mixer-h125-ht02-v1 and core VersionRef fl-mixer-h125-ht02/v1. Profile identity follows the exact project title and insert; the caller cannot choose a different conversion. Starting and target normalized readings must lie exactly in [0.80, 0.995]. Device also checks build and API before writing. Retain the existing curve/readback tolerances unless the design review finds an explicit incompatibility; do not widen them to pass evidence.

Enable requested changes in either direction, at most 3 dB magnitude per operation, further intersected with policy permission and the calibrated target window. From the recorded start a -3 dB cut fits; the upper available boost is approximately +2.418 dB, not +2.5 or +3. Bounds must be recomputed from each current verified state, not fixed to this initial headroom. There is no clamping. Exact restoration is journal-target recovery, not an ordinary gain permission or a boost workaround.

Do not add an arbitrary minimum musical step. A no-op or a target not representably different must not be reported as a successful meaningful write: use the existing no-change/refusal machinery and document the exact behaviour. No change and abstention remain normal model choices.

## Small compatibility design to settle before coding

DawControlProfile is a stored record with positive minimum_cut_db/maximum_cut_db, and daw_gain_bounds currently advertises only the cut interval. Existing codec decoding requires exact field sets. Therefore do not silently append fields to that stored record or reinterpret its cut values as signed limits: historical runs must decode and re-encode unchanged.

Recommend one explicit two-way profile record for HT02, retaining the old record unchanged and sharing the existing gates/controller. Before implementing, Claude should propose the concrete minimal record shape (a small explicit subtype is an option if its validation and encoding stay truthful), signed-bound calculation, and no-op handling. Identify all exact-type consumers. Do not introduce a configurable profile registry, generic capability framework or silent legacy decoder defaults. If a direction minimum is genuinely necessary for the existing control contract, expose and justify it during this design review rather than advertising an unsupported continuous interval.

## Coordinated implementation scope, tests first after design approval

- Core record/gate and advertised bounds: both signs, true target window, absolute application-gain semantics versus change from current, policy intersection, and finite/type validation. Existing profiles remain cut-only with identical old encoding and outcomes.
- Protocol plus identical device copy: closed third conversion, both signed change checks for HT02 only, exact range checks, recomputed target, normal restore support and existing uncertain/replay handling. Wire version and old valid command bytes remain unchanged if feasible; any unavoidable compatibility difference must be surfaced before coding.
- Adapter profile/controller: literal HT02 selection and same-scope checks, a separate authoritative HT02 journal, same restoration/reconciliation and accepted-edit protection. Never reset a journal to escape uncertainty.
- Configuration/runtime: tool schema 2 selects the third name without changing schema-1 meaning; stored profile selection remains authoritative on reopen. No changes to the decision prompt/schema or scientific criteria.
- Codec/architecture inventories: register only the new record(s) required; pin historical record bytes and decoding. Do not rewrite trials or frozen files.
- New short Proposed ADR and index row, implementation outcome and research-log entry. Existing ADRs are not relabelled as accepted automatically.

## Review evidence

Test boosts and cuts through gate, wire builder, real device handler under a simulated host, journal and reopen. Include dynamic bounds at both range ends, +/-3 dB magnitude limits, just-outside values, inward float rounding, malformed values, no-op/sub-resolution behaviour, wrong scope/build/API, duplicate/conflicting IDs, off-target/unknown outcomes and exact rollback after both directions. Accepted edits must remain protected from rollback. Verify old HT01/bridge-test records and command bytes and keep their successful and refusal behaviour pinned. Run focused suites, architecture and appropriate full checks; probes run sequentially outside any test suite and restore source byte-for-byte.

No new dataset is required to implement this control path. Synthetic tests establish contract behaviour, not musical benefit.

## Later live checks and first exploratory run

After implementation review and commit: separately authorize installation and reload, a fresh read-only inspection, then a short predetermined cut and boost check with restoration to the saved start after each. Agree their exact sizes and failure procedure before execution; do not treat these as agent decisions. Lost/uncertain outcomes use the reviewed journal/recovery path and stop further planned operations, never speculative repeated writes. Inspect the records before approving the next operation.

Then prepare a fresh HT02 baseline and exploratory schema-4 run package from this same project. Guard-only criteria, no target or prescribed gain; direction-neutral intent, fresh Kick control and Master plus required dependencies. Proposed first trial is the owner's selected development project, not an assertion that it matches a previously packaged neutral case. Establish the baseline from the actual calibrated project; do not substitute another case's existing stems. Private preparation labels/reference audio stay outside runtime inputs; fader readings are local control provenance, not provider content. All installation/check/run/export/continue authorizations remain separate from this draft.

Technical retention is not fault detection, reference recovery or perceptual improvement. Further dataset evaluation is separate from making the agent/tool loop work.

## Proposed S2 design (Claude, 2026-12-02; for review, not implemented)

Read-only inspection at `c5dafb4` covered:
- `core/records/daw_control.py`: profile, gate codes, change rule, apply request, outcomes;
- `core/admission/daw.py`: resolution, `daw_gain_bounds`, gate, restore gate;
- `core/loop/daw_execution.py`: capability view, `DawNoWrite` and refusal handling;
- `core/records/capabilities.py`, `adapters/decision_agent/request.py`: advertised bounds;
- `adapters/fl_studio/protocol.py`, the device script, `profile.py`, `controller.py`, `serialization.py`, `journal.py`;
- `adapters/journal/record_codec.py`, `drivers/daw_runtime.py`.

Findings that shape the design:
- **Bounds:** the decision packet carries one interval per track (`bounds_db: [min, max]`), and `RendererCapabilities` holds one `GainBounds`.
- **Cut-only rule:** one shared rule, `daw_change_rejection`, decides both the gate and the advertised endpoints, and it refuses every `delta > 0`.
- **Wire:** the protocol is cut-only in exactly two places in `_validate_db`: `DB_CUT_RANGE` and `expected − target > 0.002`.
- **Already direction-neutral:**
  - the read-back, success and reply-consistency checks (`db_miss`, `probe_readback_agrees`, `_applied_consistent`);
  - the outcome records (`achieved_change_db = after − before`);
  - `restore_gain`, which already writes up or down.
- **FL journal:** profiles are stored as plain `asdict` dictionaries without a type tag. `load_profile` builds exactly `DawControlProfile` and requires an exact round trip.
- **Run-store codec:** it registers every public dataclass in `core.records` under its own tag and requires exact field sets.

### D1 Profile record

One explicit subtype in `core/records/daw_control.py`, beside the existing record, following the `DawControlledRoutingDeclaration` precedent (ADR-047):

```python
@dataclass(frozen=True)
class DawTwoWayControlProfile(DawControlProfile):
    """A calibrated profile that also permits boosts (ADR-055). The inherited cut limits keep their meaning;
    the boost limits are separate, positive magnitudes. Existing DawControlProfile records are unchanged."""

    minimum_boost_db: float
    maximum_boost_db: float

    def __post_init__(self) -> None:
        super().__post_init__()
        low = require_finite(self.minimum_boost_db, "DawTwoWayControlProfile.minimum_boost_db")
        high = require_finite(self.maximum_boost_db, "DawTwoWayControlProfile.maximum_boost_db")
        if not 0 < low <= high:
            raise ValueError("DawTwoWayControlProfile boost limits must satisfy 0 < minimum_boost_db <= maximum_boost_db")
```

**The HT02 literal**, in `adapters/fl_studio/profile.py`:
- build `Producer Edition v26.1.7 [build 5654]` / 45, title `HT02 Live Calibration v001`, insert 5 `Bass`;
- conversion `VersionRef("fl-mixer-h125-ht02", "v1")`;
- `normalized_range` `DawRange(0.80, 0.995)`, `fader_db_range` `DawRange(h_db(0.80), h_db(0.995))`;
- cut limits 0.1 / 3.0 and boost limits 0.1 / 3.0;
- tolerances 0.001 / 0.05 / 0.05 / 0.001, as HT01.

**Why a subtype and not new fields or signed limits:**
- old stored profiles keep their exact fields, tag and meaning;
- the class itself is the declaration of two-way capability, with no flag;
- dataclass equality compares exact classes, so a two-way profile can never equal or replace a cut-only one.

**Consumers:**
- **Exact-type** (each needs a deliberate change or check):
  - the run-store codec: new tag `daw_control.DawTwoWayControlProfile`, automatic;
  - `serialization.load_profile`: dispatch by exact key set (D5);
  - `profile.is_supported_profile` and `same_calibrated_scope`: equality, so cut-only and two-way never match;
  - the architecture inventory in `tests/architecture/test_core_records.py`.
- **Accept the subtype unchanged** through `require_instance`: `DawInspectRequest`, `DawApplyRequest`, `gate_daw_restore`, the `daw_correction`, `daw_export` and `daw_recovery` records, the controller and the runtime.
- **The two shared rules that branch on the subtype:** `daw_change_rejection` and `daw_gain_bounds`.

### D2 Bounds from the current verified state

`daw_change_rejection(delta, target, start, profile)`, with `profile` a `DawTwoWayControlProfile`:
- **`delta < 0`:** the existing cut rule (`minimum_cut ≤ −delta ≤ maximum_cut`, code `cut_out_of_bounds`).
- **`delta > 0`:** `minimum_boost ≤ delta ≤ maximum_boost`, new code `boost_out_of_bounds`.
- **`0 < |delta| <` the direction's minimum:** new code `change_below_minimum` (D3).
- **Then** the existing start-range and target-range checks, unchanged.

Cut-only profiles keep `gain_increase_unsupported` and every current outcome.

`daw_gain_bounds`, with `c` the application gain of the confirmed fader (the existing expression), computes one window per direction:
- **cuts:** `[max(perm.min, c − max_cut, floor), min(perm.max, c − min_cut, ceiling)]`;
- **boosts:** `[max(perm.min, c + min_boost, floor), min(perm.max, c + max_boost, ceiling)]`.

Here `floor` and `ceiling` are the existing absolute window of `fader_db_range`. Each window then gets the existing endpoint-consistency step (gate arithmetic, inward bisection, never widened).
- **Cut-only profiles:** compute only the cut window, so results stay byte-identical.
- **Two-way, one window empty:** advertise the other only.
- **Two-way, both non-empty:** advertise one `GainBounds(cut_low, boost_high)`. This interval contains the gap `(c − 0.1, c + 0.1)` and the current value `c` (D3).

Nothing is clamped. Bounds follow each confirmed state.

**Example from the calibration start (c = 0 dB):** cuts down to about −3.0 dB (floor −3.035 at 0.80, capped by the 3.0 dB limit), boosts up to about +2.418 dB (0.995), intersected with the run's permission.

### D3 No-op and sub-resolution

- **`value == c` (delta exactly 0):** the existing `DawNoWrite`, unchanged. Nothing is dispatched; feedback `daw_no_write`; no correction is reported.
- **`0 < |delta| < 0.1`:** `DawApplyRejected(change_below_minimum)` before dispatch. Feedback is recorded as a refusal and nothing is written or reported as a correction. Cut-only profiles keep `cut_out_of_bounds` for small cuts.
- **The 0.1 dB minimum is a control-verification limit, not a musical step:**
  - a write counts as successful when the achieved change is within ±0.05 dB of the request, so a request of 0.05 dB or less could be confirmed without the fader moving; 0.1 dB is twice that tolerance;
  - over [0.80, 0.995], 0.1 dB moves the fader by approximately 0.0035 normalized or more (about 0.00349 for +0.1 dB from 0.80; corrected after review, no exact lower bound claimed), safely above the device's rule of more than 0.002, which is twice the start tolerance;
  - it is the existing `minimum_cut_db` of both calibrated profiles, mirrored for boosts.
- **Consequence:** with |delta| ≥ 0.1 dB the target is always representably different. The device's 0.002 rule stays as a backstop.

**The trade-off for owner decision:** the packet's single interval cannot show the gap, so the advertised hull contains values that are refused.
- **(a) Recommended:** advertise the hull and refuse gap values before dispatch with `change_below_minimum`. State the rule in the run's separately attributed protocol statement in the run file, for example "changes smaller than 0.1 dB in either direction are not executed". That is context data, not a prompt or schema change, and prompt 7's "no unsupplied minimum step" is then satisfied because the minimum is supplied.
- **(b)** Extend the packet with a minimum magnitude. This is an interface version change, outside this scope.
- **(c)** Advertise only one direction per run. This contradicts the direction-neutral design.

The plan's wording "advertising an unsupported continuous interval" applies to (a) unless the protocol statement discloses the gap. With (a), the run's report must count a gap refusal as a refusal, not a choice.

### D4 Protocol and device

**In `protocol.py`** (device copy byte-identical):
- `HT02_CONVERSION_ID = "fl-mixer-h125-ht02-v1"`, `HT02_CONVERSION_PLAN = HT02_PLAN_ID`, `HT02_CONVERSION_RANGE = HT02_RANGE` compared exactly;
- `HT02_CONVERSION_SCOPE` with title, insert, build and API;
- `DB_CHANGE_MAGNITUDE = (0.1, 3.0)` for two-way conversions only;
- `conversion_for_scope`, `conversion_scope`, `conversion_admits` and the range lookups in `_validate_db` and `_validate_restore` each gain an HT02 branch;
- in `_validate_db`, for HT02 only: `0.1 ≤ |change| ≤ 3.0` (rounded as now) and `|expected − target| > 0.002`. The existing conversions keep `DB_CUT_RANGE` and `expected − target > 0.002` literally.

**What stays the same:** wire version 1, every existing command's bytes, `set_gain_db_command` (the conversion still follows from title and insert), and `restore_gain` semantics.

**Device script: no code change.** Its dB path already selects the conversion from title and insert, checks build and the scope's API, checks the start range and curve, and judges the landing and miss sign-neutrally. Only the reinstalled protocol copy changes.

**Rounding at the range ends:** `h_inverse(h_db(0.80)) == 0.80` and `h_inverse(h_db(0.995)) == 0.995` exactly. HT01's 0.92 comes back 2.2e-16 high, which is why exact HT01 endpoints are fragile. The adapter computes `observed.db + delta`, which can differ from core's target by an ulp. A test must drive the advertised maximum boost and the maximum cut from the S0 start through gate, wire builder and device. If the builder refuses by an ulp, the declared `fader_db_range` is narrowed inward by the minimum number of ulps, never widened.

### D5 Compatibility

- **Run-store codec:** an automatic new tag. Pinned tests: an encoded HT01 and bridge-test profile from a stored run decodes and re-encodes byte-identically; the two-way profile round-trips under its own tag. The architecture inventory gains the class.
- **FL journal (`serialization.load_profile`):** dispatch by exact key set. Base keys give `DawControlProfile`; base keys plus `{minimum_boost_db, maximum_boost_db}` give `DawTwoWayControlProfile`; anything else is refused. The round-trip check stays. Old journal rows decode unchanged, with no default values.
- **Profile selection (`profile.py`):** `HT02_PROFILE = "ht02-live-calibration-v001"`, `PROFILE_NAMES` gains it, plus `ht02_calibrated_profile` and its branches in `supported_profile` and `is_supported_profile`. `make_apply_command` is unchanged and sends the signed `requested_change_db`.
- **Tool configuration (`daw_runtime.py`):** schema 2 accepts the third name through `PROFILE_NAMES`. Schema 1 still always means the bridge-test profile.
- **Reopening a stored run:** it still refuses a recorded profile unequal to the selected one; exact class equality makes this cover the subtype.
- **Journal:** a new HT02 FL journal with its own path and session key. The existing `incompatible_scope` check refuses mixing it with HT01 or bridge-test journals in either direction.
- **No change** to the decision prompt, packet, schema, criteria, budgets or recovery logic.

### D6 Tests first

- **Record:** subtype validation (non-finite, zero, inverted, bool and type errors); cut-only profiles' fields, equality and codec bytes unchanged.
- **Change rule and gate:**
  - boosts and cuts at exactly 0.1 and 3.0 dB, and just outside (next float);
  - `change_below_minimum` for ±0.05 dB and ±(0.1 − ulp);
  - `DawNoWrite` at exactly `c`;
  - start and target range at 0.80 and 0.995 and just outside;
  - drift, wrong scope, build or API, conversion block, unresolved operation;
  - a cut-only profile still refuses every boost with `gain_increase_unsupported`.
- **Bounds:**
  - both windows from the S0 start;
  - permission covering only cuts, only boosts, or neither;
  - start at each range end, where one window is empty;
  - the boost window limited by the ceiling, not 3.0;
  - inward bisection at rounded endpoints;
  - cut-only bounds byte-identical to today's on pinned cases.
- **Wire and device:**
  - signed `set_gain_db` through the real device handler on a simulated host, both directions;
  - the maximum advertised boost and cut from the S0 start;
  - `bounds` refusal outside the magnitudes;
  - HT01 and bridge-test commands byte-identical and still cut-only;
  - wrong conversion or scope, and build/API refusal before the setter;
  - duplicate and conflicting IDs; off-target (`applied_off_target`) and uncertain-after-setter outcomes; replay.
- **Controller, journal and reopen:**
  - apply, then journal row, then reopen with exact profile decoding;
  - exact restoration after a boost and after a cut;
  - restoration after an uncertain write via reconciliation;
  - an accepted edit is never restored;
  - mixing an HT02 journal with HT01 is refused in both directions.
- **Runtime:** tool schema 2 selects the HT02 profile; a stored run refuses a different selection; an exploratory schema-4 run with simulated FL completes a boost, a cut, a no-op and a gap refusal.

Mutation checks in a throwaway copy:
- the boost branch accepting any delta;
- the gap not refused;
- the cut-only branch accepting boosts;
- the HT02 magnitude rule applied to HT01;
- key-set dispatch defaulting to the base profile;
- the hull spanning an empty window.

### Affected files

- **Source:** `core/records/daw_control.py` (subtype, two gate codes, `daw_change_rejection`); `core/admission/daw.py` (per-direction windows in `daw_gain_bounds`; gate docstrings); `adapters/fl_studio/protocol.py` and `device/fl_studio/thesis_bridge_v2/thesis_bridge_protocol.py` (HT02 conversion); `adapters/fl_studio/profile.py`; `adapters/fl_studio/serialization.py`. `drivers/daw_runtime.py` probably only needs a docstring change, because names come from `PROFILE_NAMES`.
- **Tests:** new `tests/unit/test_ht02_two_way_profile.py`; `tests/architecture/test_core_records.py` inventory; the pinned protocol snapshot in `tests/unit/test_fl_runtime_restore_protocol.py`.
- **Docs:** `docs/decisions/0055-ht02-two-way-calibrated-profile.md` (Proposed, extends ADR-044 to three literal profiles and one two-way subtype) with its index row; this plan; the research log.

**Not changed:** the device script's code, controller logic, journal logic, recovery, decision interface, criteria and budgets.

### Owner decisions before implementation

1. The subtype record of D1.
2. The 0.1 dB minimum per direction as a verification limit (D3).
3. Trade-off (a), (b) or (c) for the gap; (a) recommended, with the disclosure wording in the run's protocol statement.
4. Narrowing `fader_db_range` inward by ulps only if the endpoint test requires it.

## Implementation outcome (2026-12-02; uncommitted, for review)

The owner approved the design with gap option (a). Implemented tests first as proposed; decisions are recorded in ADR-055 (Proposed). Nothing was installed or run live.

**Changes:**
- `DawTwoWayControlProfile` subtype;
- gate codes `boost_out_of_bounds` and `change_below_minimum`;
- the two-way branch of `daw_change_rejection`;
- per-direction windows and their hull in `daw_gain_bounds`;
- the protocol conversion `fl-mixer-h125-ht02-v1`, with `DB_CHANGE_MAGNITUDE` and a `conversion_range` helper (device copy identical; no device-script code change);
- `ht02_calibrated_profile` as the third name;
- key-set dispatch in `serialization.load_profile`.

The endpoint test passed without narrowing `fader_db_range`: the advertised maximum boost and maximum cut from the start pass gate, wire builder and device.

**Tests:**
- `tests/unit/test_ht02_two_way_profile.py`: 83 tests. After review: explicit +/-0.1 and +/-3 dB cases through gate, wire builder and device from starts where each fits (fader at exactly 2.0 dB, and 4.0 dB for -3 dB), values just outside them refused at the gate, and a reopen test that closes and reopens the journal database.
- Pinned from the committed code before the change: profile encodings (codec and FL journal), cut-only bounds and three existing command byte strings.
- Revised deliberately:
  - the two-profile name test, now the first two names;
  - the public gate-code list;
  - the protocol snapshot (`61d0dd01…`);
  - S1's "no production conversion", now "the calibration plan itself grants no production write".

**Mutation checks:** seven broken copies, all caught (one equivalent mutant explained in ADR-055).

**Gap disclosure:** the run's protocol statement must state that changes under 0.1 dB in either direction are not executed. That wording belongs to the S3 run package and its owner approval.


### 2026-12-02 — Final inventory correction and full verification

Added DawTwoWayControlProfile to the public-record architecture inventory. All 278 architecture tests passed (52.04 s). One subsequent isolated full suite passed 8,385 tests, 4 skipped, no failures (628.33 s); all source/test/device Python hashes matched before and after the run. Both tests that failed in the previous full run passed here. The earlier subprocess-lock failure remains unexplained, not silently discarded. Complete named test output and source snapshot are under test/development-data/house-mixing-study-v001/live/HT02/s2-review-002; the earlier failed run stays under s2-review-001. No production code change, installation or live operation in this correction. Everything remains uncommitted.
