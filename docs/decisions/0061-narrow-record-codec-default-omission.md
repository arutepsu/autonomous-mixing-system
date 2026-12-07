# ADR-061 — Narrow record-codec default omission for allowlisted trailing fields

Date: 7 December 2026. Status: Proposed. This is increment E2a of the bounded-EQ plan (`docs/superpowers/plans/2026-12-07-bounded-eq-implementation-plan.md`, §2.6, decision D1). It was implemented tests-first; focused checks pass, and it is uncommitted for review. There was no provider call, MIDI, rendering, installation, study audio or EQ record.

## Context

The journal's record codec (ADR-039) requires a stored record to carry exactly its class's init fields. The bounded-EQ extension will add trailing optional fields to existing records (`ProjectState`, `ActionAdmissionPolicy`, `RendererCapabilities`, `ActionCapabilityView`, `ProcessingSpec`, `RenderPlan`). Under the exact rule, every existing run store, decision exchange and DAW run file would stop decoding, and every gain-only record would change its canonical bytes and fingerprints.

The alternative is a run-store schema 3 and new run-file schemas without migration, following the ADR-041 precedent. That makes all existing stores unreadable, which conflicts with preserving old stored forms.

## Decision

1. **Allowlist.** `adapters.journal.record_codec.OMITTABLE_DEFAULT_FIELDS` is an explicit `frozenset` of `(record tag, field)` pairs. Only listed fields are affected. There is no general rule that accepts missing defaulted fields.
2. **Eligibility.** At import, each entry must name a registered record dataclass and one of its init fields. That field must have a declared default (not a `default_factory`) of exactly `None` or `()`. Anything else is a `ValueError` at import.
3. **Encode.** A listed field holding exactly its declared default is omitted: `None` is matched by identity, and `()` only as an empty built-in tuple, never by truthiness. Any other value is encoded as usual. A record that does not use a new field therefore keeps its byte-identical canonical form.
4. **Decode.**
   - A listed field may be absent, and the record's constructor then applies the declared default and reruns its `__post_init__` validation.
   - Unknown fields, missing unlisted fields (including unlisted fields that have defaults) and missing required fields are refused as before.
   - A listed field stored **explicitly** with its default is refused as non-canonical, so each record has exactly one stored form, and `dumps(encode(decode(text))) == text` keeps holding.
5. **Scope of this ADR.** The production allowlist is **empty** in E2a. The mechanism is exercised with test-local records registered only during a test. Each later entry, starting with the EQ fields in E2b, is added in its own reviewed increment that names the field and shows its byte-identity pins.

## Consequences

- **Byte identity:** existing gain-only encodings are unchanged. SHA-256 pins of nine representative records were captured with the unmodified codec at `9275b8a` and are asserted in `tests/unit/test_record_codec_compatibility.py`. The records are state, policy, renderer capabilities, processing spec, recipe, criteria, run request, accepted reference and action.
- **Existing stores:** a schema-2 run store created with the unmodified code reopened unchanged after the edit, with fingerprints verified and records equal. That store was a scratch check, not a committed fixture. The existing store, nested-data and run-recording tests pass.
- **Old readers and new data:** a reader older than this ADR refuses a stored record that **uses** a new field (its field set differs). That is the intended direction: older code must not silently drop new state.
- **Codec semantics:** the codec is no longer purely structural for listed fields; for them, absence carries meaning. The allowlist is therefore a reviewed, versioned part of the storage contract.
- **No migration or schema bump:** stores keep `SCHEMA_VERSION = 2`.
- **Unchanged parts:** run-file and packet formats are unchanged by this ADR.

## Limitations

- The pins cover representative constants from the recording-contract tests, not every record type in the registry. The existing real-trace round-trip test covers canonical stability more broadly.
- Defaults other than `None` and `()` are deliberately unsupported. A field needing another default needs a new decision.
- Equality of decoded records is unaffected, because a filled default equals the in-memory default exactly.

## Addendum, 7 December 2026: first allowlist entries (bounded-EQ increment E2b)

This ADR is still Proposed; this addendum records the first reviewed entries, as decision 5 requires, and changes no decision above. `OMITTABLE_DEFAULT_FIELDS` now holds exactly six pairs: `project.ProjectState.equalization`, `admission.ActionAdmissionPolicy.eq_permissions`, `capabilities.RendererCapabilities.bell_eq`, `capabilities.ActionCapabilityView.eq_actions`, `mix.ProcessingSpec.eq_rule` and `rendering.RenderPlan.target_eq`, each a trailing field with default `None` or `()`.

- Three further legacy pins (render plan, action capability view, DAW-controlled state) were captured with the code at `79799dd` before any record edit and are asserted in `tests/unit/test_equalization_records.py`. The nine E2a pins are unchanged and still pass.
- Per entry, tests show omission of the default, decoding of the old stored form, byte-stable round trips of non-default values, refusal of malformed values and of explicitly stored defaults, and that other fields keep the exact rule.
- The scratch schema-2 store from E2a reopened under E2b with equal records.
- Store schema, run-file and packet formats are still unchanged. The consequence "old readers refuse records that use a new field" now applies to these six fields.
