# C2a - owned offline gain-objective runtime implementation plan

Date: 10 December 2026. Status: proposed for review, not implemented or independently approved. Source baseline: 1263a40, C1 committed. Governing draft: 2026-12-10-objective-gain-calculator-c2-spec.md revision 2. This stage builds the audited tool-off composition only. No calculator port/service, packet 10, provider-native tool loop, CLI, native control, paid call, study audio/private data, installation or scope/claim change.

## 1. Decisions fixed for implementation review

1. A separate OfflineObjectiveAgentRuntime owns exactly one configured/approved inclusive full-window single-stem RMS target in offline linear gain-only processing. Keep the existing EQ-only OfflineAgentRuntime and native owners unchanged in behavior.
2. The new stored OfflineObjectiveAgentBinding has a required objective_calculator field, but C2a accepts only explicit null in construction, create and reopen. C2b may widen it only when the complete service/packet/evidence path is implemented. No selected-but-inactive state.
3. Freeze approvals as canonical content-addressed bytes, bind the digest and creation timestamp in local settings, and compare the started trace's unique ObjectiveApprovalSet. Reopen takes no overrides or clock/credential/provider factory and cannot resume/start.
4. Reuse coordinator.run and all existing admission/render/verification/retention/recovery/termination behavior. No C1 call is made. A satisfied initial target ends with zero provider sends; reaching the target later ends after acceptance. Multi-round feedback is demonstrated by a partial improvement that remains unmet.
5. The descriptive source is shared narrowly with the EQ owner. Explicitly recognize the new exact binding type in the existing descriptive-diagnosis branch; do not broaden acceptance to every null-policy binding.

## 2. Exact intended file scope

Add:

- src/autonomous_mixing/drivers/offline_objective_runtime.py: owned lifecycle, strict local settings, approval freeze/reload and real component composition.
- src/autonomous_mixing/drivers/offline_descriptive.py: DescriptiveDiagnosis extracted without semantic changes from the current offline owner; no injected detector or new policy.
- tests/unit/offline_objective_support.py: synthetic WAV/request/approval fixture and scripted non-network transport. Not production tooling or a study dataset.
- tests/unit/test_offline_objective_binding.py: new tag/shape/validation and pre-edit compatibility pins.
- tests/unit/test_offline_objective_agent_runtime.py: actual owned create/start/reopen and refusal/lifecycle tests.

Modify:

- core/records/provider_run.py: add the new subtype and exact RUN_BINDINGS entry; retain every existing type's fields and validation.
- core/records/coordinator_runtime.py: recognize the new offline owner and refuse its DAW session explicitly. No RunRequest field or constructor signature changes.
- core/loop/observation.py: extend only the exact descriptive binding-type check. The required-P1 evidence branch and masking/hypothesis rules remain unchanged; this owner rejects unsupported analysis jobs before effects.
- drivers/offline_runtime.py: import the shared descriptive implementation under the existing local name and remove only its extracted definition/unused imports. No lifecycle/settings/interface changes.
- tests/architecture/test_core_records.py: the new binding public name only; no graph/field/codec permission widening.

Docs: one complete next-unused ADR (currently 0067, recheck), its index row, append-only research log and a dated outcome here. No roadmap/thesis/other contributor edits. Existing closed-set tests may need an intentional extra binding entry; keep their original old-type assertions and explain each revision. If another product file is necessary, identify the concrete dependency before extending this list. No adapter, core port, C1, record codec, prompt, parser, packet, schema, verifier, gate, renderer or coordinator routing edit is planned.

## 3. Stored and public contracts

OfflineObjectiveAgentBinding(ProviderRunBinding), exact required constructor fields in inherited order:

    provider: ProviderRequestIdentity
    prompt: VersionRef
    response_schema: VersionRef
    diagnosis_policy: None
    runtime_settings: str
    objective_calculator: VersionRef | None

C2a validation requires provider identity, prompt/schema record types, diagnosis_policy is None, canonical credential-free runtime_settings using the existing helper, and objective_calculator is None. A string, bool, list/dict, current algorithm VersionRef or unknown VersionRef is refused. No default field, omitted-null encoding, old-field addition or omission-allowlist entry. Codec auto-registration adds one tag; strict field-set and canonical existing behavior stay unchanged. Runtime assembly additionally requires the supported gain interface identities (prompt 7/response 4) and frozen provider configuration.

OfflineObjectiveAgentRuntime.create is keyword-only with this parameter list:

    request, roots, directory, provider_config, api_key, limits,
    max_audit_record_bytes, clock, identities, objective_approvals,
    objective_calculator=None, provider_transport_factory=None

objective_approvals must be a nonempty immutable tuple containing exactly one ApprovedObjective, not a coerced arbitrary iterable. request is an unbound RunRequest. No request/renderer/analyzer/diagnosis/decision maker/evidence/calculator factory is injectable. Clock and identities are the existing typed seams; provider_transport_factory substitutes only transport, not reasoning or the loop. Validate a nonempty credential string, but never read .env in this library or write the credential to disk.

Other public lifecycle:

- reopen(directory), class method, no optional mode/provider/approval arguments.
- start(), close(), __enter__(), __exit__().
- request, directory and objectives expose the frozen request/path/approval tuple; snapshot and classification follow the existing offline owner's semantics (not_started, finished, interrupted_offline).

Strict canonical settings keys, no others:

    schema                         integer 1 (not bool)
    roots                          nonempty string-to-string object
    max_file_bytes                 positive processing limit
    max_decoded_bytes              positive processing limit
    max_audit_record_bytes         positive integer
    created_at_utc                 canonical timezone-aware UTC ISO text
    objective_approvals_sha256      lowercase SHA-256 of exact frozen bytes

Validate keys/types, reconstruct canonical settings and compare exactly on reopen; refuse noncanonical text/duplicate/unknown fields and invalid dates/hashes. Creation timestamp is the first validated clock reading used for approval chronology, not the audio-export time. On reopen compare declarations with this recorded timestamp. Local creation metadata/digest are not authentication of the producer or files and never enter the public packet.

## 4. Creation and assembly sequence

A. Check typed inputs, unbound request, callable clock/identity sources, provider configuration, credential, limits, roots and disabled selection. Read/validate one clock reading with its UTC timestamp. Do not generate IDs, open a provider transport or allocate a run directory for malformed configuration.

B. Reuse validate_objective_approvals for exact approval/target/snapshot equality. Require exactly one target and one equal approval, RMS@1/dBFS with LE/GE, one full-band own-stem source, full declared source time range, original approval time <= recorded creation time. Require target application-gain state and valid declared processing; no DAW, EQ state/permissions/capability/rule, exploratory criteria, P1/partial jobs or unsupported analyzer. Configure only the existing FileAudioAnalyzer level jobs in this increment; all criteria's analysis jobs remain required by RunRequest. Current values and musical justification are not guessed here. This checks declared support, not physical file authenticity or future guard outcomes. Do not add a minimum step or restrict the action to the central formula.

C. Require all current/fixed-input/output root keys using existing RunRequest/root contracts. Use existing state-integrity inspector at start for real source validation; do not reimplement file-hash checks in the creator. Validate all dependency setup before creating stores or any provider transport.

D. Serialize approvals with the existing canonical codec, hash the exact UTF-8 bytes, form settings and the new binding, and replace only provider_binding on the request. Create the run directory exclusively; freeze objectives/<digest>.json and request.json exclusively, then real run/audit stores. Partial filesystem/store assembly failure closes every acquired handle and leaves the create-only directory as evidence; no silent cleanup/retry/resume or credential persistence.

E. Assemble an existing real acceptance/trace journal, decision audit, ConfiguredDecisionEvidenceSource with no EQ/coverage/calculator context, and retain immutable approvals/settings. On create, trace is empty and initial reference equals request.initial_state. On reopen, require the exact owner type, supported identities/settings, no selected calculator, correct stores/run IDs, exact frozen approvals, initial reference, unique request when started, unique matching approval set when started, and verify_run on recorded exchanges. Empty unstarted trace permits zero request/approval events; nonempty partial startup missing required evidence is refused, not repaired. Distinguish an empty prepared run from an interrupted started run.

F. start is one-shot. It checks empty history/acceptances, constructs real analyzer/renderer/inspector, the shared descriptive source and the deferred provider transport/Claude adapter, and calls coordinator.run(..., objectives=self.objectives). Provider transport creation occurs at start, so an initially satisfied target can have a constructed transport but zero sends. Preserve existing exchange persistence before send and close on all lifecycle paths. close is idempotent and resource ownership is explicit. Reopened instances cannot start, including prepared or interrupted runs.

Reopen may open the current audit adapter with write capability. Do not promise OS read-only access or unchanged SQLite file bytes; assert no provider construction, no automatic resend and no logical trace/audit additions. Do not generalize this limitation into an unrelated storage refactor.


Audit scope: the existing public port has read(call), not enumeration. Verify all trace-referenced exchanges and retain the adapter's own stored-row validation. Do not add a private-SQL/database reader or claim complete absence of unrelated/orphan exchange rows. Reopened runs remain non-startable; a forensic enumeration interface is outside C2a.

## 5. Synthetic fixtures and failing-first tests

Capture representative old base/DAW/hypothesis/offline-EQ binding and nested RunRequest codec byte hashes before editing product code. Preserve fixed IDs/timestamps/root text so raw hashes are meaningful; no normalized digests hiding changes. Also pin a legacy gain request/body/packet and an EQ request/body/packet with fixed synthetic Situation/context. Literal pre-edit controls should pass before the change; new module/record tests fail at collection before implementation. Retain actual red output, not a fictional per-test red count.

New record/owner tests cover:

1. Exact new required field order, frozen dataclass, null policy/selection, malformed settings/credential keys and canonical new tag round trip. Missing/extra fields refuse. Old type shapes/bytes remain pinned. Wrong owner, future mode/version, DAW session and foreign policy are refused explicitly.
2. Create freezes request, canonical approvals, digest and creation time without provider construction or trace events. Future/changed/different/multiple/absent approvals and malformed timestamp/roots/resources/modes/target/source geometry/analyzers refuse before run allocation. No injected alternate component or .env access.
3. Single valid correction uses an actual objective proposal, real synthetic audio render/levels/verification and durable acceptance. Exact sent request uses prompt 7/packet 6/response 4, no calculation section, no EQ actions and one actual unmet approved objective. No diagnosed candidate or masking method is invented.
4. Initial target already met: INITIAL_CRITERIA_MET, zero provider sends, zero render, no acceptance edit. Do not count this as model restraint. Separate initial guard failure/inconclusive paths remain unchanged.
5. Multi-round path: first scripted partial correction passes guards and minimum improvement while still missing the target; it is retained, fresh audio is measured and the next request contains actual new gain/observations/history/objective evidence. A second target-reaching correction is accepted and ends the run; no third no_change send is expected. Use synthetic criteria with margin sufficient to avoid assuming exact floating equality, not production/default musical thresholds. Assert per-call request/trace/audit agreement and two retained corrections.
6. Overshoot/opposite guard rejection or source/render failure follows existing offline restoration/reconciliation and authority rules; no fake acceptance. Wrong-direction, wrong-track, invalid answer, abstention/no_change, attempt/decision/render/time/cancellation limits exercise existing outcomes without new policy. No native export handoff is introduced.
7. Reopen empty/finished/interrupted; missing or changed request/approval file, extra approval file, changed digest/time/mode, wrong owner/store ID, duplicate/mismatched/missing trace request or approval set, missing/changed/incomplete trace-referenced audit exchange. Unknown current interface refuses. Inspect logical data, close all handles and show no provider factory/send and no resume/resend. Hashes detect ordinary inconsistency, not coordinated malicious rewriting/authentication.
8. Failed assembly/start closes acquired resources; start twice/after close/reopened start refuses. A failed create cannot be retried into the same directory silently. Credential sentinel absent from every persisted file.
9. Current offline-EQ runtime still requires its EQ rule and retains its exact old behavior; existing native objective tests/command bytes, C1 old-byte pins and architecture remain unchanged. A monkeypatched C1 function that raises must never be reached by C2a; calculator information is absent from every outgoing request.

Tests use only synthetic temporary WAVs, real existing internal components and a scripted transport with sockets blocked/API environment unset. Keep provider response fixtures labelled as scripted. Do not open or modify development-study audio, private maps/references, journals or frozen packages to create tests.

## 6. Implementation order and verification

1. Record status/instructions and pre-change source/tests/lock hashes; preserve unrelated changes. Capture old byte pins and add new tests first, retaining collection/red evidence.
2. Add the exact binding/tag and narrow RunRequest and descriptive-loop type recognition. Confirm no inherited policy validator accidentally requires an experimental masking policy. Add architecture inventory only for the new name.
3. Extract the descriptive helper without changing its report text/order/IDs. Add the owner with strict settings, creation-time/approval freezing, exact reopen and one-shot lifecycle, using existing coordinator and real adapters. No C1 or C2b service import.
4. Run new tests plus existing offline runtime, approved objective, decision exchange/evidence, run store/recording/restart, coordinator/routing and architecture suites. Diagnose named failures; do not weaken routing to force a desired call count.
5. In throwaway copies test faults: allow non-null selection; forget descriptive binding recognition; omit approvals from coordinator.run; trust modified approval file; skip trace approval comparison; reuse current time instead of creation time; ignore incomplete exchange; let reopened instance start; bypass one-shot start; turn an already-met target into a provider decision. Each has a named catching test. Restore-copy hashes and shared source hashes are checked; never mutate the shared source for probes.
6. Write a complete next-unused ADR, index row, append-only log and dated outcome; inspect explicit diff scope. Format only named files. Run lint/format/whitespace and all architecture checks, then one isolated full suite on final source/tests. Retain complete command/log, failures/skips, exit/timing and raw source/test/lock before/after hashes. If source/tests change, the final passing suite must cover them.
7. Leave implementation uncommitted for review. No installation, live call, provider-native tool usage, C2b implementation or study preparation follows from a green suite. An authorized commit uses a concrete file list and leaves mixed unrelated research-log work alone unless separately agreed.

## 7. Definition of done

A reviewed, tested, audited offline gain-objective owner exists with its selection explicitly null, frozen approved goals and unchanged legacy packet/decision/execution behavior. Real synthetic end-to-end software paths include initial completion, partial-improvement feedback, target completion, rejection and provider-free reopen/no resend. Old owners/bytes and architecture boundaries hold. No evidence is claimed about a model following arithmetic or improving a mix.

C2b remains a separate plan/review: read-only port/fixed driver implementation, selectable algorithm, new packet, parser/evidence reprojection and prospective tool comparison. Final task/claim choice, deterministic executed study baseline, listening evaluation, other effects and native EQ remain outside this stage.

## Outcome (10 December 2026, C2a implemented for review, uncommitted)

C2a was implemented tests-first within the planned file scope: the binding, RunRequest refusal and observation recognition; the descriptive extraction; the runtime; the support and two test modules; one architecture inventory name; ADR-067, its index row and a research-log entry. There is no C1 call or import, no C2b port, service or packet, and no prompt, packet, schema, codec, gate, renderer or routing change. Prompt 7 / packet 6 / schema 4 are preserved.

Evidence is in test/development-data/house-mixing-study-v001/evaluation/objective-runtime-c2a-review-v001:

- Failing-first collection output.
- 15 pre-edit compatibility pins. One pin was rebuilt on a fixed fixture because written WAVs carry a libsndfile PEAK-chunk time; it was recomputed against HEAD source.
- 100 C2a tests and 1,301 affected/architecture tests passing.
- Eleven throwaway-copy fault probes, all caught. Three were caught only incidentally at first and are now caught by specific-message tests.
- Lint, format and whitespace checks clean; working-copy line endings preserved.

Deviations:

- A module-level `check_recorded_approvals` function is public for the fabricated-trace test.
- The interruption test uses a BaseException stop, because the coordinator closes Exceptions as terminal records.
- The compatibility pin was rebuilt as described above.

Full suite: not achieved. The isolated run hit a full C: drive (Errno 28, about 589 MB free), so its log is truncated and its result invalid. Source and test pins were unchanged afterwards. The full suite must be rerun after disk space is freed, before this outcome can be called complete.

## Outcome addendum (11 December 2026, after Codex review)

This addendum supersedes the earlier outcome's "Full suite: not achieved" line. The Codex review (objective-runtime-c2a-codex-review-v001) found four creation-time gaps:

- an EQ-capable renderer was accepted;
- a missing target gain state was accepted;
- extra jobs were checked by analyzer identity only;
- oversized declared frame counts raised a raw OverflowError.

Its regressions were promoted into the repository tests and failed first. All four were then fixed in the runtime only: explicit capability refusal, a required gain state never defaulted, the static level-job contract checked for every job, and overflow becoming a ValueError without a clamp. A band-limited-target coverage test was added.

Results:

- 108 C2a tests, 1,309 affected/architecture tests and Codex's 6 supplemental tests pass.
- 15 throwaway-copy faults are all caught.
- Lint, format and whitespace are clean.
- One clean isolated full suite on the final source: **9,314 passed, 5 skipped**, exit 0, with 484 pins identical before and after.

Evidence: objective-runtime-c2a-fix-v001. The disk-full attempt is preserved as invalid. Uncommitted; C2b not started.
