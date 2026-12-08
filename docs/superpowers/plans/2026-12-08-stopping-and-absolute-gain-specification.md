# Stopping and absolute gain: narrow clarification specification

Date: 8 December 2026. Status: drafted for Claude implementation review at `2d40bce`. This document authorizes no provider call, study run, MIDI exchange, rendering of study audio, installation, or commit. Implementation is the next reviewed task, not part of drafting this specification. Preserve other contributors' work and the append-only research log.

## 1. Problem and evidence

The post-hoc HT04 audit is in `../test/development-data/house-mixing-study-v001/evaluation/eq-study-v001/decision-audit-v001/AUDIT.md` relative to the repository root. Consult its `exchanges.jsonl` and `verification.json` for the public evidence; no private key or reference audio is needed.

Run `eqs-v001-run-014`, decision 3, describes stopping and “No change to the current state” but requests Pluck application gain 0 dB from a current −1.5 dB. The following packet confirms a +1.5 dB RMS increase. Execution follows the structured action correctly; the public explanation conflicts with that action.

All 79 requests offered no_change and abstain. Fourteen later proposals deliberately repeat existing settings to stop legally. Do not describe those repeats as failures, or claim that stopping was forbidden. This specification addresses one demonstrated semantic inconsistency. It does not explain the initial choice to act, solve spectral reasoning errors, or establish musical improvement.

## 2. Existing contract to preserve

- `set_track_gain.gain_db` is an absolute application gain relative to the fixed offline input, not a change from the current setting and not a normalized fader position.
- The relative gain change is requested absolute gain minus current absolute gain.
- `no_change` keeps the whole current state. An admissible, advertised exact repeat of current gain already ends an exploratory feedback run without another render.
- Zero gain is a legitimate reset to the fixed-input gain. It may raise, lower, or leave the output unchanged, depending on the current gain. It does not clear an existing EQ slot.
- A bell-EQ zero-gain operation clears the bell slot, which is a separate operation. No EQ semantics change is proposed.
- Existing admission, bounds, guards, budgets, recovery and no-op termination reasons remain authoritative.

No new gain bound, minimum change, confidence threshold, mandatory proposal, or permission step is introduced. Do not parse free-text rationale to reject an otherwise valid action. A deliberate reset to zero remains valid even when it reverses an earlier edit.

## 3. Proposed wording and version scope

Add only this clarification to the EQ system text, adjacent to the existing absolute-gain sentence:

> To keep the current state, choose no_change. For set_track_gain, the relative change is gain_db minus current_application_gain_db: setting gain_db to 0 resets application gain to zero and is not a keep-state command unless it is already zero. An exact repeat of the current application gain remains a valid no-movement proposal; do not describe a different absolute setting as no movement.

Use EQ prompt version 9, leaving the legacy prompt 7 SYSTEM/PROMPT literal bytes unchanged. EQ prompt 8 is the historical condition, not a label to reuse for changed wording. The current module builds EQ_SYSTEM from SYSTEM; make the addition only in the EQ branch. Do not alter illustrative example numbers, glossary, packet selection/content, response schema, parser, schema option order, defaults, or any core gate. Packet 9 and response 5 remain unchanged if inspection confirms no content changes are necessary.

Keep the clarification numerical and direction-neutral. The desired behavior is consistent encoding of the chosen intention, not a preference for no_change, a reset, a cut, or a boost. If implementation reveals a contract conflict or requires changes beyond this scope, report it before expanding scope.

Before editing, inspect how prompt identity affects continuation/replay. State precisely which older recorded runs remain readable, which cannot continue through the new builder, and how historical verification remains possible from the recorded source. Do not rewrite frozen requests, old reports, experiment scripts or pins to make historical requests appear newly generated. Historical prompt compatibility behavior is documented, not redesigned here.

## 4. Regression matrix (synthetic fixtures only)

| Current gain | Response/action | Relative change | Expected behavior when otherwise admissible |
| --- | --- | --- | --- |
| −1.5 dB | no_change | none | Keep entire state; no render |
| −1.5 dB | set gain −1.5 dB | 0 dB | Existing unchanged-gain stop; no render |
| −1.5 dB | set gain 0 dB | +1.5 dB | Valid reset; render change, not a stop |
| +1.5 dB | set gain 0 dB | −1.5 dB | Valid reset; render change, not a stop |
| 0 dB | set gain 0 dB | 0 dB | Existing unchanged-gain stop; no render |
| −1.5 dB | set gain −2.5 dB | −1 dB | Valid additional cut |
| +1.5 dB | set gain +2.5 dB | +1 dB | Valid additional boost |

Use existing scripted coordinator fixtures and current observations, with sufficient budgets and passing synthetic guard data. Include a retained nonzero EQ slot in the no_change and reset cases: both preserve that slot; reset is gain-only, not an EQ clear. Keep a normal abstention control with no render. Check authoritative gain/EQ state, render count and existing termination semantics, not just explanatory strings. Do not create a new persisted outcome.

Where existing tests already cover a row, reuse them or add only the missing assertion. Scripted controls are expected to pass before wording changes: they pin existing behavior, not an alleged engine fix. They demonstrate software semantics, not that an LLM follows instructions. A hypothetical real provider reply is never presented as observed evidence.

## 5. Wording and compatibility checks

1. Capture legacy prompt 7 request bytes and the packet/schema portions of a representative EQ request before edits, using fixed test identities and timestamps. Do not normalize away unexpected differences.
2. Write a complete-request test that fails first because the new clarification is absent. After the edit, verify it is in the actual outgoing system text and that its recorded EQ prompt identity is 9.
3. Verify legacy prompt 7 requests stay byte-identical. Verify the same EQ situation keeps identical packet and output schema bytes; only system text/request hash and local prompt identity change. Do not demand identical full request bytes after the intentional prompt edit.
4. Exercise legitimate zero resets in both directions. Removing zero from the schema or treating every zero as no_change must fail a test. Treating an absolute setting as a delta must also fail a test. These are checks on existing runtime behavior, not proposed production modifications.
5. Update only deliberate version inventories and their explanations. Inspect changes rather than automatically replacing every version number.

Likely files: `adapters/decision_agent/prompt.py`, the smallest appropriate interface/loop test modules (inspect `test_eq_interface.py` and `test_eq_loop.py` first), and version inventory tests only where needed. No runtime, parser, renderer or core-record edits should be necessary. Do not add a framework or a new validator.

## 6. Implementation sequence and review receipt

- Inspect current tests, prompt identities and continuation behavior; report any deviation from this specification.
- Run/add the missing synthetic semantic controls. Record that existing behavior passes.
- Add the outgoing-request wording/identity test and show its intended pre-edit failure.
- Apply the isolated EQ prompt clarification and necessary version-test updates.
- Run the affected interface, loop, prompt-identity/restart tests plus architecture, lint, formatting and whitespace checks. Run one clean full suite if required by repository checks or broader inventory changes; do not repeat it solely for documentation edits. Retain any full-suite log with named failures and record the exact tested tree.
- Document the change and version implications in a short proposed ADR or the applicable existing decision's dated addendum after checking repository conventions. Append a research-log entry without modifying old entries. Preserve unrelated work.
- Leave changes uncommitted for review. Report exact files, staged failure versus passing controls, results, compatibility limits and deviations. No provider, credential, MIDI, installation, study-audio or private-reference step.

## 7. What would count as evidence later

Tests show wording delivery and deterministic semantics only. A model-following claim would require separately specified, fresh proposal-only cases with nonzero current gains, keep-state intentions and legitimate reset intentions, frozen expected semantic answers and an unchanged baseline condition. No such calls are part of this task. HT04 is already observed development evidence and must not become an independent validation set.

This narrow clarification does not make an underspecified musical preference identifiable. Keep the audit's numerical-reading, spectral-normalization and combined-peak findings visible as separate limitations rather than silently bundling fixes into this change.
