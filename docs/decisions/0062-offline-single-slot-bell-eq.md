# ADR-062 - Offline single-slot bell EQ execution

Date: 7 December 2026. Status: Proposed; E2c implemented and uncommitted for review.

## Context

The calibrated DAW path and offline loop previously executed absolute gain only. E1a supplies a tested cookbook peaking-biquad kernel; E2b adds compatible records but explicitly refuses EQ execution to avoid losing state. This decision enables scripted offline execution through the existing coordinator, not native plugin control or provider-backed EQ decisions.

## Decision

- Action.operation supports SetTrackGain or SetTrackBellEq. Permissions and advertised capabilities distinguish the two. EQ bounds are configured per dimension; intersections are inclusive, disjoint dimensions omit the target, and protected tracks are never advertised. No minimum gain step or inferred musical norm is introduced.
- A bell operation sets one absolute slot on one track. It replaces the slot, never stacks filters. Zero gain clears the slot; there is no stored identity filter. An unchanged slot in feedback mode terminates without rendering, recorded as exploratory_eq_unchanged.
- Preflight requires a declared EQ processing rule for requested or retained EQ and checks centre frequencies against Nyquist. The target plan carries both the complete bell setting and its absolute track gain.
- Rendering rebuilds the target from its immutable input: one causal cookbook bell with zero initial state and truncated tail, then absolute gain, then the existing recipe-ordered linear mix sum. Gain changes preserve the slot. EQ changes preserve gain. Non-target stems are reused with their current processing already rendered.
- Candidate derivation preserves all other gains, slots and fixed inputs. Reference validation rejects changes beyond the requested operation. Existing verification, budgets, artifact integrity and rollback remain responsible for retention or restoration; technical acceptance is no claim of improved balance or audibility.
- Newly filtered target outputs cite autonomous_mixing.gain_eq_mix_processor@1. With no target filter the processor remains autonomous_mixing.gain_mix_processor@1; gain-only encoding and numerical paths remain unchanged.
- Existing objective direction rules are gain-specific and refuse EQ. Native DAW admission, coordinate mapping, gain resolution, gate, derivation and serialization explicitly refuse EQ. No MIDI/device protocol or installed script is changed.
- Before E2d, existing provider packets refuse EQ capabilities/state/history rather than hide them or serialize them as gain. Prompt, response schema and old gain packet meanings are unchanged. Spectral analyzer wiring and an audited provider-backed offline runtime remain E2e/E2f.

## Evidence and limits

New tests exercise metadata admission/preflight, exact synthetic WAV output, replacement/clearing, gain-after-EQ, non-target preservation, feedback/no-op, budgets, rejected and uncertain candidates, and closing/reopening a real SQLite trace. Scripted decisions demonstrate contracts, not model judgement. Fresh level measurements are used; E1b spectral measurements are not wired into the loop in E2c.

Tests compare output to the independently tested E1a kernel; this is integration evidence, not an independent validation of EQ theory. Original source audio remains untouched. DSP tails and zero-state transients retain the E1a limitations. Six faults in temporary source copies test the principal preservation, permission, no-op and provider-boundary protections. Final check counts and the source/test hashes are recorded in the implementation-plan outcome and research log.

No new correction threshold, new agent, general framework, provider call, study-audio processing, native write or scientific success claim follows from this increment. The full suite remains scheduled for the coherent integration checkpoint.
