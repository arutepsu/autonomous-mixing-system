# ADR-067: Owned audited offline gain-objective runtime (C2a)

Date: 10 December 2026. Status: Proposed; C2a implemented for review, uncommitted.

## Context

ADR-066 added a pure objective gain calculator (C1) without a call site. C2 (spec revision 2, `docs/superpowers/plans/2026-12-10-objective-gain-calculator-c2-spec.md`) splits integration. C2a, this ADR, adds an owner that can run one producer-approved objective offline with the existing gain interface. C2b, deferred, will add calculator selection, a read-only port and a new packet. The existing offline owner (ADR-065) requires EQ and accepts no approvals. The DAW owner accepts approvals but controls FL Studio. Neither can run an approved offline gain objective without broadening its stored meaning.

## Decision

Add a separate stored owner tag, `core.records.provider_run.OfflineObjectiveAgentBinding`, and a separate driver, `drivers/offline_objective_runtime.OfflineObjectiveAgentRuntime`. The tag is additive: `OfflineAgentBinding` and every existing tag, request and packet keep their bytes. Fifteen pre-edit hashes are asserted literally, covering:

- five bindings;
- two nested RunRequests;
- the gain and EQ request records, bodies, packets and version identities.

The binding fields, all required, are `provider`, `prompt`, `response_schema`, `diagnosis_policy` (None only), `runtime_settings` and `objective_calculator`. In C2a `objective_calculator` must be an explicit None. The constructor, the codec decode, `create` and `reopen` refuse every non-null value, including the C1 identity itself, strings, booleans and containers. No selected-but-unimplemented state can be stored. `RunRequest` admits the tag only by exact type and refuses a DAW session for it. `core.loop.observation` recognises it explicitly as a descriptive-only owner, next to `OfflineAgentBinding`. A null policy is not treated as descriptive for any other binding.

The runtime reuses the real `FileAudioAnalyzer` (level jobs only), `FileRunRenderer`, `FileStateIntegrityInspector`, `ClaudeDecisionMaker`, `coordinator.run(..., objectives=approvals)`, the SQLite run journal and the decision-exchange audit store. Only the provider transport, clock and identities are injectable. Diagnosis is the shared `drivers/offline_descriptive.DescriptiveDiagnosis`, extracted unchanged from the ADR-065 owner: every family is unavailable, with no method and no candidates. The interface is the unchanged gain pair: prompt 7, packet 6, response schema 4. No calculation is computed, sent or imported, and C1 is never called.

## Creation, freezing and reopening

`create` validates everything before any directory, store, file or transport effect:

- request type and provider binding;
- credential, roots, limits and audit-record bound;
- clock and identities.

It then takes the first validated clock reading as the creation time. Next it validates the approvals, which must be a tuple of exactly one `ApprovedObjective` that:

- equals the request's single plain `AcceptanceCriteria` target; exploratory criteria are refused;
- uses `audio.sample_rms_dbfs@1` with LE or GE in dBFS;
- is measured on its own track's stem only, over the full band and the full source time range;
- has a gain permission and a recorded current application gain state, which is never defaulted to 0 dB;
- is declared no later than the creation time.

EQ rules, permissions, state and renderer bell-EQ capability are refused, as are DAW sessions. Every analysis and measurement job must satisfy the FileAudioAnalyzer's static level-job contract: the level analyzer identity, sample RMS or peak, dBFS, full band, exactly one source whose contributors equal the selector's tracks. Creation therefore refuses unsupported jobs instead of the analyzer failing after the run is allocated. Source-duration arithmetic that is unrepresentable (overflow or non-finite) is a ValueError, not clamped and not bounded by an invented limit.

`runtime_settings` schema 1 holds exactly seven keys: `schema`, `roots`, `max_file_bytes`, `max_decoded_bytes`, `max_audit_record_bytes`, `created_at_utc` (canonical UTC ISO text) and `objective_approvals_sha256`. The approvals are frozen create-only as `objectives/<sha256>.json` in canonical codec bytes. The credential is never persisted. The transport is constructed only by `start` on a created instance. `start` is one-shot, and `close` is idempotent.

`reopen(directory)` takes no other argument and is inspection-only. It requires:

- the exact owner type, a null selection and exact settings;
- the recorded creation time;
- a frozen approval file that is the only file in its folder, with exact name and digest and canonical bytes;
- approvals that revalidate against the recorded creation time, not the current clock;
- for a started trace: exactly one `ObjectiveApprovalSet` equal to the frozen approvals, and a unique recorded request equal to the frozen request;
- `verify_run`, which checks trace-referenced exchanges through the audit adapter's stored-row checks.

Reopened instances never construct a transport and cannot start. Interrupted runs, including an incomplete provider exchange, are never resumed or resent. This ADR does not claim complete orphan detection in the audit store or operating-system-level read-only database access.

## Consequences

An initially satisfied target ends with `INITIAL_CRITERIA_MET` and zero provider sends or renders. An accepted target-reaching correction ends with `CANDIDATE_CRITERIA_MET`. Feedback is exercised by an accepted partial improvement that remains unmet, followed by a target-reaching correction. Rejections restore the last accepted reference. Gate refusals, invalid replies and normal stops render nothing.

All of this is synthetic software evidence: deterministic sines in temporary folders and a scripted non-network transport. It is not model behaviour, a musical result or calibration. Existing coordinator routing, gates, admission, verification and recovery are unchanged. A coordinator-handled `Exception` is closed as a terminal record, so only a process-level stop leaves an `interrupted_offline` trace.

C2b remains a separate plan and review: calculator selection, the read-only port and fixed driver calculator, the new packet and per-call reprojection. The final musical-versus-technical task and claim choice is still pending owner and supervisor agreement.

## Validation

Pins were captured before production edits. The new tests failed first at collection.

A Codex review on 11 December 2026 (objective-runtime-c2a-codex-review-v001) found four creation-time gaps:

- an EQ-capable renderer was accepted;
- a missing target gain state was accepted;
- only the analyzer identity was checked for extra jobs;
- a raw OverflowError escaped from oversized declared frame counts.

Its regressions were promoted into the repository tests and failed first; the fixes followed. 108 synthetic C2a tests now pass, along with 1,309 affected and architecture tests.

Fifteen named fault probes ran in throwaway copies (eleven original, four for the review fixes), and each is caught by its named test. Three initially passed incidentally, because another layer refused (a missing clock, a non-empty store, the trace comparison). The tests were tightened to require the specific refusal, and a not-started digest test was added.

Evidence lives under `test/development-data/house-mixing-study-v001/evaluation/`:

- `objective-runtime-c2a-review-v001`: the original implementation, including an invalid disk-full suite attempt.
- `objective-runtime-c2a-codex-review-v001`: the review findings.
- `objective-runtime-c2a-fix-v001`: the fixes, probes and the final full suite.

The dated outcome is in the C2a implementation plan.
