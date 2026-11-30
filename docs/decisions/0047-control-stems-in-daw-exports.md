# ADR-047 — Control stems in DAW exports (2026-11-30)

- **Status:** Proposed. Implemented with tests written first, uncommitted for owner review. No provider call, MIDI device, live run, export or threshold change.
- **Source:** the owner approved the extension on 2026-11-30 with four clarifications: Kick is the only control stem for now and is never labelled Bass-dependent; one shared required-output calculation; a change beyond the 0.1 dB guard must reject the candidate and use the existing recovery; identical bytes are reported, not refused.
- **Relation:** extends [ADR-033](0033-daw-export-handoff-and-verified-import.md) and [ADR-035](0035-coordinator-daw-execution-path.md) to [ADR-037](0037-coordinator-daw-continuation.md) without editing them. It addresses the fresh-Kick limitation listed in [ADR-046](0046-objective-driven-proposals.md).

## Context

An export replaced exactly the target stem, the declared dependents and the master; every other member was retained. A guard on an unrelated stem therefore compared the retained baseline file with itself. Its delta was always 0 and it could not fail. HT01's Kick guard is such a guard. Declaring Kick as a dependent would request the export, but would record a routing claim the operator does not make.

## Decision

1. **Record.** `DawControlledRoutingDeclaration` is a frozen subclass of `DawRoutingDeclaration` with one more field, `control_track_ids`. Control tracks are nonempty, distinct, not declared dependents and not the bound track. `DawRoutingDeclaration` and its stored form are unchanged, and it stays the record for sessions without controls. A subclass is used because stored records are encoded by exact class and exact field set.
2. **Meaning.** A control track is re-exported only to check that it stayed unchanged. It is not a dependency.
3. **One calculation.** `daw_required_outputs(target, routing)` lists the required exports in order: target stem, dependent stems, control stems, master. Output-ID allocation, the preflight and plan, import coverage and the driver's baseline preflight all use it. The receipt and candidate take their replacements from the covered outputs.
4. **Candidate state.** The fresh control artifact replaces the previous one, so the existing analysis, guards, acceptance, rollback and later rounds use one coherent set. Verification rules and thresholds are unchanged. An accepted control is replaced again in the next round; a guard with the initial baseline still compares with the initial stem.
5. **Refusals.** The session needs exactly one current stem per control track, checked before any decision. A retained group or second mix containing a control track is refused, because it would keep outdated audio beside the fresh stem. Dependents keep their existing rule.
6. **Protection.** Producer protection blocks actions on a track, not its export.
7. **Identical bytes.** `daw_identical_control_tracks` derives from the recorded import which control files equal the files they replace. The CLI outcome reports it. Equality is compatible with a fresh export and does not prove that one occurred. It decides nothing. No stored record is added for it.
8. **Operator text.** The instructions mark a control stem as not edited and not a declared dependency. `daw status` lists the control tracks of a pending export. The decision packet, prompt and schemas do not change.

## Alternatives rejected

- Declaring Kick as a dependent: a false routing claim.
- An evidence-only second import: a parallel pipeline, and the state would still hold the old file.
- A new field on `DawRoutingDeclaration`: earlier run stores could no longer be decoded.
- Removing the guard: loses a check the owner declared.

## Consequences

- With a control declared, a Kick change beyond the declared guard rejects the candidate and restores the fader.
- The operator exports one more file per control and round.
- Existing sessions and recorded runs behave and decode as before. A control needs a new run file.
- A control without a criterion that measures it is checked for format only.

## Evidence

`tests/unit/test_daw_control_stems.py`: simulated FL and provider transports and synthetic WAVs only. With only the record and helpers added, 23 of its tests failed (one because the test itself compared generated identifiers); the rest pin existing behavior or the record. All recorded run and audit records of HT01 trials 001 to 003 decode from copies and re-encode byte-identically; the originals' hashes are unchanged.

## Open questions

- The check shows that the exported control stayed within its guard. It does not show that routing is independent, that the operator exported afresh, or that stems that were not re-exported are unchanged.
- The fader grid inferred from earlier readings is a hypothesis, not a calibration result.
- Two identical exports establish repeatability for those exports only, not general determinism.
- Saving and re-exporting a project establishes an operator-declared baseline, not authentication of the complete project.
