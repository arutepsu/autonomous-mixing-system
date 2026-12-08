# ADR-065: Owned audited offline gain/EQ runtime

Date: 7 December 2026. Status: Proposed; E2f implementation under review.

## Decision

Add the typed library entry point OfflineAgentRuntime.create/start/reopen/close. Compose the existing coordinator, FileRunRenderer, FileStateIntegrityInspector, level/spectral AnalysisRouter, ClaudeDecisionMaker, ConfiguredDecisionEvidenceSource and SQLite acceptance/trace and decision-audit stores. Only clock, identities and provider transport are injectable. There is one decision agent; no new planner or agent framework. No CLI, native EQ, reference features or live study call is introduced.

Creation freezes an exact RunRequest in request.json, before the run or any provider transport exists. The additive OfflineAgentBinding tag records provider identity, conditional prompt/response identity and canonical local roots/resource settings. No credential is stored. Existing provider bindings, record fields and omission allowlist are unchanged. The new binding cannot own a DAW session.

The initial owned offline composition is descriptive-only. Its binding explicitly stores diagnosis_policy null. All three problem families receive UNAVAILABLE rows with no method and a statement that no fault-diagnosis method is configured; this is neither a failed masking analysis nor an all-clear. No dummy P1 calibration/preparation is created to satisfy a provider record. The core accepts no diagnosed candidate or asserted method under this binding. The agent remains free to propose bounded exploration using current measurements, or keep/abstain. Existing screened/hypothesis bindings retain their frozen policy checks.

P1 provenance lookup now runs when a response actually contains P1 metrics, in both the coordinator and replay verifier. It still requires their exact frozen plan and stored associations. The offline runtime routes only its explicitly supported level and band-spectrum analyzer identities. Spectral observations do not become diagnoses or new acceptance criteria.

## Execution and restart

Start creates the configured provider transport once, then runs the existing budget/admission/render/verify/accept/recover loop. Gains and EQ use absolute replacing state, immutable-source rendering, fresh spectral observations and actual recorded history. No amount is prescribed and no new musical minimum is added. Rejected proposals retain the existing follow-up policy.

Reopen needs no credential and constructs no provider transport. It compares request.json with the trace's unique recorded RunRequest, validates store ownership, reconstructs the exact context/configuration and verifies the stored provider exchanges. Successful reopening is for inspection only. The existing offline coordinator does not resume interrupted runs; finished, prepared and interrupted reopened instances all refuse start. Missing or inconsistent evidence is refused and database handles close on assembly failure. These are consistency checks, not authentication or waveform reanalysis.

## Design adjustments

The plan named only a new driver, but existing provider bindings require an experimental masking policy. A separate owned binding is necessary to state the actual descriptive-only composition truthfully and to freeze settings for replay. This adds one registered record type and a closed-set entry, not optional fields on existing records. DAW status can display its absent diagnosis references without dereferencing a nonexistent policy; DAW runtime ownership is unchanged and does not accept this type.

## Validation and limits

Synthetic WAV tests use a scripted non-network provider transport. They exercise audited EQ replacement, clearing, later gain, spectral/history feedback, normal stops, bad replies, guard rejection, no-op, budgets, configuration failures, corrupted input, frozen record round-trips, restart without resend, changed/missing audit evidence and resource release. No claim follows about model reasoning, correction accuracy, audible improvement, native plugin equivalence or dataset performance. A separately frozen study protocol and live provider authorization are still required.
