# ADR-055 — HT02 two-way calibrated DAW profile (2026-12-02)

- **Status:** Proposed. Implemented tests first; uncommitted for review. Nothing installed or run live.
- **Source:** owner approval of the S2 design with gap option (a), `docs/superpowers/plans/2026-12-02-ht02-production-profile-plan.md`; calibration run `ht02cal20261202a` (verdict `H_accepted` at the sampled points) and the owner's range approval [0.80, 0.995].
- **Relation:** extends ADR-044 (exactly two literal profiles) to three, one of them two-way. ADR-030/031/032 are unchanged; restoration semantics are unchanged. No requirement text or status changes.

## Context

The HT02 exploratory trial lets the agent choose a boost, a cut, no change or abstention. Every layer was cut-only:
- the profile record;
- the shared change rule `daw_change_rejection`, which refused any increase;
- the advertised bounds;
- the wire rule `DB_CUT_RANGE`.

`DawControlProfile` is a stored record, decoded by the run-store codec and by the FL journal with exact field sets. Historical records must keep their bytes and meaning. The decision packet carries one interval per track.

## Decision

1. **Record.** `DawTwoWayControlProfile`, a subtype of `DawControlProfile`, adds `minimum_boost_db` and `maximum_boost_db` (0 < min ≤ max).
   - The inherited cut limits keep their meaning.
   - The class is the declaration of two-way capability; there is no flag.
   - Exact-class equality keeps it apart from every cut-only profile, including in journal-scope checks.
2. **Change rule.** For a two-way profile, `daw_change_rejection` checks a boost against the boost limits and a cut against the cut limits.
   - A non-zero change smaller than the direction's minimum is `change_below_minimum`; a too-large boost is `boost_out_of_bounds`.
   - The start-range and target-range checks are unchanged.
   - Cut-only profiles keep every outcome, including `gain_increase_unsupported`.
3. **Bounds.** `daw_gain_bounds` computes, from the confirmed state, a cut window and, for a two-way profile, a boost window.
   - Each is intersected with the permission, its magnitude limits and the calibrated dB window, and made consistent with the gate as before.
   - If both windows are non-empty, the advertised bounds are their hull. The hull contains the current gain and the refused gap of changes under 0.1 dB.
   - Cut-only results are byte-identical to before (pinned).
4. **No-op.**
   - An exact 0.0 change is the existing `DawNoWrite`.
   - A change with 0 < |change| < 0.1 dB is refused before dispatch, recorded as a refusal and never reported as a correction.
   - The 0.1 dB minimum is a verification limit, not a musical step. It is twice the 0.05 dB success tolerance, and over [0.80, 0.995] it moves the fader by approximately 0.0035 normalized or more (about 0.00349 for a +0.1 dB change from 0.80), safely above the device's 0.002 rule. No exact lower bound is claimed.
   - The run's separately attributed protocol statement discloses it (owner-approved option (a)); the decision interface is unchanged.
5. **Profile.** `ht02-live-calibration-v001`: title `HT02 Live Calibration v001`, insert 5 `Bass`, build 5654 / API 45, conversion `fl-mixer-h125-ht02`/`v1`, normalized [0.80, 0.995] compared exactly, cuts and boosts 0.1–3 dB, tolerances as HT01.
6. **Wire.** A third conversion, `fl-mixer-h125-ht02-v1`, follows from the exact title and insert.
   - For it alone, `set_gain_db` accepts |change| in [0.1, 3.0] dB and a fader move of more than 0.002 normalized in either direction.
   - The existing conversions keep `DB_CUT_RANGE` literally.
   - The wire version and existing command bytes are unchanged (pinned).
   - The device script needs no code change: its dB path already ignores direction. Only its protocol copy changes.
7. **Compatibility.**
   - The run-store codec gives the subtype its own tag automatically.
   - The FL-journal profile loader chooses the record by exact key set and refuses any other set, without defaults.
   - Tool schema 2 accepts the third name and schema 1 is unchanged.
   - Stored runs still refuse a different selection.
   - HT02 uses its own FL journal; mixing journals is refused by the existing scope check.

## Consequences

- An agent proposal inside the advertised hull but under 0.1 dB from the current gain is refused, not executed. A run's report must count it as a refusal, not a choice.
- From the calibration start, the advertised range is about −3.0 to +2.418 dB. It follows each confirmed state and shrinks near the range ends.
- **Calibration evidence:** sampled points and their repeat visits in one session. Values between points rely on the curve H, and long-term stability is not measured.
- **Installation:** the installed device protocol copy differs from the repository until a separately authorized reinstallation.

## Evidence and limits

- **Tests:** `tests/unit/test_ht02_two_way_profile.py` has 83 tests. They cover the record, encodings pinned before the change, the change rule, the bounds, the wire limits and pinned old command bytes. They also run the real device handler on a simulated host in both directions, the advertised end points and exactly +/-0.1 dB and +/-3 dB (from starts where each fits) through gate, wire and device, values just outside those limits, and the controller with a journal closed and reopened, replay, lost reply, exact restoration after a boost and after a cut, journal-scope separation and tool selection.
- **Superseded tests:** four existing tests were revised deliberately: the two-profile list, the gate-code list, the protocol snapshot pin, and S1's "no production conversion".
- **Mutation checks:** seven broken copies, all caught. One mutant (an unknown key set loaded as cut-only) proved equivalent, because the record constructor already refuses extra keys; a stronger variant was caught.
- **Limits:** simulated only. It shows contract behaviour, not live boost behaviour or musical benefit. A live cut and boost check with restoration needs separate authorization.


### 2026-12-02 — Final inventory correction and full verification

Added DawTwoWayControlProfile to the public-record architecture inventory. All 278 architecture tests passed (52.04 s). One subsequent isolated full suite passed 8,385 tests, 4 skipped, no failures (628.33 s); all source/test/device Python hashes matched before and after the run. Both tests that failed in the previous full run passed here. The earlier subprocess-lock failure remains unexplained, not silently discarded. Complete named test output and source snapshot are under test/development-data/house-mixing-study-v001/live/HT02/s2-review-002; the earlier failed run stays under s2-review-001. No production code change, installation or live operation in this correction. Everything remains uncommitted.
