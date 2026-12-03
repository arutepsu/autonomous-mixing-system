# ADR-056 — HT02 v002 two-way calibrated DAW profile (2026-12-03)

- **Status:** Proposed. Implemented tests first; uncommitted for review. Nothing installed, reloaded or run live.
- **Source:** W2 of `docs/superpowers/plans/2026-12-02-ht02-wide-range-calibration-and-case-sessions.md`. Calibration run `ht02v2cal20261203a` of plan `ht02-mixer-cal-v2` (W1, commit 0ec7697): repository evaluator verdict `H_accepted`, max |H − read-back| 2.39e-6 dB at the 15 primary points, repeat difference 0.0 dB, exact restoration; independently recomputed. Owner approval of normalized [0.58, 0.995]. Evidence: study `live/HT02/calibration-v002-001`.
- **Relation:** applies ADR-055's two-way design to a second HT02 scope, and extends ADR-044/ADR-055 from three literal profiles to four. ADR-055 itself is unchanged: its record, change rule, bounds, gap disclosure and journal rules apply as written. ADR-030/031/032 and the restoration semantics are unchanged. No requirement text or status changes.

## Context

The Bass-down case project reads normalized 0.695875, below the HT02 v1 range [0.80, 0.995]. The owner saved it separately under the new title `HT02 Live Calibration v002`; W1 calibrated that title over the wider interval. The v1 title, profile, conversion and stored runs must keep their meaning. The closed title-to-conversion mapping must never offer two conversions for one title and insert.

## Decision

1. **Conversion.** Add a fourth wire conversion, `fl-mixer-h125-ht02-v2` (plan `ht02-mixer-cal-v2`).
   - Scope: exactly title `HT02 Live Calibration v002`, insert 5 `Bass`, build 5654 / API 45.
   - Range: [0.58, 0.995], compared exactly.
   - It is selected only by that exact title and insert, so the caller never chooses it.
   - It is two-way with the same magnitude limits as HT02 v1 (`DB_CHANGE_MAGNITUDE`, 0.1–3 dB). The validator treats the two HT02 conversions alike through `TWO_WAY_CONVERSIONS`.
   - The HT02 v1 conversion's ID, scope and range, and all existing command bytes, are unchanged (pinned).
2. **Profile.** Add the literal `DawTwoWayControlProfile` `ht02-live-calibration-v002`, appended to `PROFILE_NAMES` after the existing three.
   - Its conversion reference is `fl-mixer-h125-ht02`/`v2`.
   - Ranges are normalized [0.58, 0.995] and the corresponding H dB values.
   - Cut and boost limits, tolerances, no-op behaviour, the sub-minimum refusal and the recovery rules equal the v1 profile's. Only the title, conversion and ranges differ.
3. **Selection.** Tool schema 2 accepts the new name, because it already validates against `PROFILE_NAMES`. Schema 1 and the default selection are unchanged.
4. **No other change.** There is no record redesign, gate relaxation, prompt, packet or decision-schema change, new threshold, or guard change. The device script needs no code change; only its protocol copy changes.

## Consequences

- From the Bass-down start, the advertised range is the full −3 to +3 dB. It follows each confirmed state and shrinks near 0.58 and 0.995. As under ADR-055, the hull contains the refused gap of changes under 0.1 dB, which the run's protocol statement must disclose.
- The two HT02 profiles never share a scope. Equality, journal-scope checks and blocked-conversion keys all separate them. A journal holding HT02 v1 writes refuses a v002 controller, and the reverse.
- **Calibration evidence:** sampled points and their repeat visits in one session. Values between points rely on the curve H, and long-term stability is not measured.
- **Installation:** the installed device protocol copy differs from the repository until a separately authorized reinstallation and owner reload.
- **Case sessions:** the per-case session journals of the specification are not implemented here. Each trial's package must still declare its journal authority.

## Evidence and limits

- **Tests:** `tests/unit/test_ht02_v2_two_way_profile.py` covers:
  - the declaration, exact selection and altered declarations;
  - scope separation from v1, and both stored forms;
  - the change rule in both directions, sub-minimum, out-of-bounds, range ends and out-of-range starts;
  - advertised bounds and the windows at each range end;
  - the wire scope and limits, including that no conversion can be chosen for the other title, and restoration ranges;
  - the device handler on a simulated host, including exactly ±0.1 and ±3 dB through gate, wire and device, values just outside those limits, and build/API refusal;
  - the controller with exact restoration after ±3 and ±0.1 dB, a journal closed and reopened with replay, and a lost reply that blocks further writes;
  - journal/profile separation in both directions, and schema-2 selection.
- **Pins captured before the change:** the HT02 v1 profile encodings, HT02 v1 bounds and HT02 v1 command bytes. Earlier pins (cut-only encodings, bounds, command bytes) still pass unchanged.
- **Superseded tests:** three tests were revised deliberately: S2's "exactly three profiles" (the first three names keep their order), W1's "the v2 plan grants no production write" (the plan's staging points still grant nothing), and the protocol snapshot pin.
- **Mutation checks:** five broken copies, all caught: v2 cut-only on the wire, v2 range narrowed, the v002 title mapped to the v1 conversion, the v2 profile reusing the v1 conversion reference, and the v2 profile unsupported.
- **Limits:** simulated only. These tests show contract behaviour, not live boost or recovery behaviour, and not musical benefit.
