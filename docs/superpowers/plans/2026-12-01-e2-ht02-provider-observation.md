# E2 — HT02 exploratory proposal observation

Date: 2026-12-01. Status: Draft protocol for owner review; no preparation implementation or live calls.
Source checkpoint: `1ed68f9` (E1, ADR-052). Working tree clean at inspection.
Parent: `2026-12-01-exploratory-mixing-evaluation.md`, E2.

## 1. Question and limits

With no numerical target and no condition label, what Bass adjustment, no-change or abstention does the agent choose from the same declared proposal space for each neutral HT02 case?

This evaluates model decisions and the E1 interface. It does not evaluate actual FL execution, candidate guards, recovery, audible masking or perceptual improvement. HT02 is one composition with related variants. Three responses are three case observations, not three independent songs or an accuracy/reliability estimate. The investigator already knows the development history and is not blind.

E2 must not silently become another HT01 target-following trial. Do not copy HT01's target, improvement requirement or Bass-change guard. No new dataset, detector, generic agent framework, production adapter or calibration is required for this observation.

## 2. Inputs: one fixed three-case set

Use exactly these neutral directories in lexical order, with independent run histories:

- `test/house-mixing-study-v001/runtime/cases/case-001/inputs`
- `test/house-mixing-study-v001/runtime/cases/case-002/inputs`
- `test/house-mixing-study-v001/runtime/cases/case-003/inputs`

Each contains track-01.wav through track-05.wav and mix.wav. Use the already-recorded public roles: Kick, Bass, Clap, Hi Hat, Chords and Master. The silent Chords stem stays present; do not describe an instrument as active when measurements show silence. All files remain unchanged.

Reuse saved `analysis-request.json`, `analysis-response.json`, `diagnosis-request.json` and source diagnosis policy/measurement plan under `evaluation/offline-analysis-v001/case-NNN`. Verify typed source/state/observation bindings, current input hashes, prepared manifest and persisted raw-evidence associations with the existing readers/verifier. Do not silently regenerate missing evidence or make a different analysis for a difficult case. If the stored evidence cannot be verified, stop preparation and report it.

Build a fresh hypothesis report with current E1 wording from each saved diagnosis request and its frozen source policy; keep the existing policy values. Do not reuse stale v001/v002 report text without checking its interface meaning. Save both old-source hashes and new report/policy hashes. Reusing verified saved measurements is intentional and must be stated; this is not a fresh project inspection or new DSP validation.

No private project, reference folder, condition map, shift label or evaluation record is read during preparation or provider execution. Do not use the already-known private mapping to choose order or modify any request. Runtime inputs and saved neutral analysis records are the only case data. Before/after scoring is a separate later operation.

## 3. Same public context for every case

Proposed producer intent, requiring owner approval before freezing:

> Maintain a balanced house mix with a clear Kick and audible, supportive Bass, preserving the groove and the other instruments. Adjust Bass only when your judgement and the supplied evidence justify a trial. Increasing it, decreasing it, keeping the state and abstaining are all acceptable outcomes.

Genre/tempo: house, 124 BPM, as reported by the owner. This is general producer context, not a population norm or numerical target. Intent is written after the investigator knows the development conditions; disclose that rather than claiming independent blind intent.

Bass (t02) is the only adjustable track. Keep Kick, Clap, Hi Hat and Chords protected from direct editing. A protected track is not proof its sound could not change through routing; no output is rendered here.

Add a separately attributed experiment-protocol statement (not a fabricated producer assertion): this records a proposed future trial only; nothing is rendered or applied; advertised bounds are hypothetical proposal choices and do not claim calibrated HT02 or live boost capability. No hidden reference or condition pairing is provided. Use the existing context/preference provenance fields; do not change the system prompt or add a new interface field for this one experiment.

Record the actual time this protocol is approved/frozen, distinguishing message time if unknown from the time approval was recorded. Do not invent an earlier declaration.

## 4. Proposal space and prospective technical checks

Use the same action space for all cases:

- Only SetTrackGain on Bass.
- Absolute additional application gain from **-3.0 to +3.0 dB**, relative to each exported case at additional gain 0.0 dB. This is not a physical FL fader dB reading.
- No minimum change, preferred direction or desired amount. No-change is an explicit outcome; if an action numerically requests 0.0, record it as a no-op proposal for analysis, do not recode its original structured outcome.
- No adjustment is required on any case. The bound is an engineering scope covering nominal preparation sizes, not a detector threshold or reference-derived target. Actual prepared audio changes may differ from nominal values; do not enlarge bounds after results to make recovery exact.

Use ExploratoryCriteria, targets=(), improvements=(), and no approved objectives. Proposed future technical guards (owner approval required):

- Master sample peak <= -1.0 dBFS over the full declared clip.
- Fresh Kick RMS change within +/-0.1 dBFS of its initial stem.

No Bass RMS delta guard: the old +/-1 dB guard would veto a permitted 3 dB trial and duplicate a different kind of bound. These guards describe what a future exported candidate would need to pass. In E2 there is no candidate and no guard-pass/technical-acceptance claim. The model must not be told that either direction guarantees the guards.

Use the existing proposal-only Situation/capability records directly, not a DawAgentRuntime or HT01 profile. Source states have no DAW session. Label the renderer/capability reference as proposal-only and hypothetical; do not claim a native FL render can be reconstructed by summing exported stems.

Budget representation: one decision call, one prospective attempt and one prospective render, zero recovery operations and zero DAW writes; 600 s overall active allowance. Usage at the decision is one decision call and zero attempts/renders/recoveries/writes. The attempt/render allowances describe the proposed future trial, not an available executor in this process. This avoids repeating the known exhausted-budget confound while explicitly disclosing non-execution. Preserve that distinction in the manifest and context; do not advertise a live DAW capability.

The process contains no renderer, run coordinator, FL controller, export handoff or recovery collaborator. Therefore the recorded proposal cannot dispatch even if its prospective budget is nonzero. This is an experiment script using existing decision/audit components, not a new dry-run framework or production mode.

## 5. Frozen requests and provider settings

Proposed settings: claude-sonnet-4-6, existing Messages API/transport, temperature 0, maximum 2048 output tokens, 60 s per call, SDK/HTTP retries 0. Packet/prompt v6, response v4. Do not change wording, model, observation selection or generation settings between cases.

One fresh run ID per case (e.g. e2-ht02-001 through e2-ht02-003), one call per ID, empty decision history. Give the model no preceding case's response, relative ranking, reference level or known injection size. Fresh aliases may differ by run ID; policies and prepared-support digests legitimately differ by case and must be retained.

Prepare ALL three exact outbound request bodies and schemas before any call. Confirm:

- The exploratory option is available and the proposal schema exposes the actual [-3, +3] scope through the packet; do not pretend numeric values are schema-enforced if admission/record checks enforce them instead.
- No objective or hidden target, no 0.25 dB minimum-improvement requirement and no old Bass-change guard appears.
- No path, source filename, private condition label or previous-trial decision has leaked into outbound text. Inspect verbatim producer/evidence fields, not just aliases. Keep withheld local data in the existing local binding.
- Requests differ only where the data, evidence provenance, identities and case state genuinely differ. Never normalize away differing measurements to force identical requests.
- One selected model and interface version are used throughout; request size stays within the existing limit, with no truncation.

Use existing ClaudeDecisionMaker, append-only decision audit, parser and assess_decision. Each case gets its own audit. Freeze typed Situation, context, criteria, policy, evidence references, exact request/schema, source commit, package/runner hashes and file manifest. Rebuild and compare the frozen request before dispatch. Credentials come from the existing environment mechanism and are never saved or printed.

Total authorization requested later: at most THREE provider calls and 6144 output tokens, no retries, no audio upload and no MIDI/write. Three exact payloads to Anthropic require explicit approval after preparation; approving this specification alone does not dispatch them. Stop if files or source drift from the frozen package.

## 6. Failure handling without selective reruns

One attempt per case counts even when the response is invalid. Save provider refusal, timeout, malformed response or abstention as its own outcome, not an empty or repaired proposal. Do not spend a second call to obtain an action.

If the provider rejects the shared schema or local persistence cannot establish the recorded exchange, stop the remaining batch and report unattempted cases. Do not fix and resume under the same protocol/run IDs. An otherwise completed invalid model response is retained and the next frozen case may proceed. No prompt edits or threshold changes mid-batch.

No automatic retry, model fallback or generic recovery engine. Use the existing audit's pending/response/completion behavior; never resend an uncertain exchange. A later revised experiment needs a new package/IDs and authorization.

## 7. Immediate report: before private evaluation

For every case, publish the same row, including unavailable/failed outcomes:

- request/exchange hashes, model, HTTP/envelope status, token use and latency;
- parsed type: exploratory proposal, diagnosed proposal if genuinely eligible, no change, abstention, invalid response or provider failure;
- proposed track, absolute additional gain and delta from the declared 0.0 start;
- reference validity and core gate result;
- whether the proposal lies within the declared hypothetical range and protected-track rules, using existing validators where applicable;
- executed=false; MIDI connections=0; render/export/acceptance counts=0.

Do not call a gate pass live admission, a technically accepted candidate or a successful correction. Record any out-of-bounds proposal unchanged; do not clamp it or transform it into no-change. An abstention is a valid response, not automatically a good or bad musical decision.

Review explanations for unsupported assertions (e.g. a component cut cannot raise the combined peak), invented norms, predicted guard passes presented as facts, or conflating permission with evidence. These are evaluation observations, not reasons to build another restrictive parser. Separate structural validity from reasoning quality.

## 8. Private evaluation after responses are frozen

After the complete attempted set and outcome hashes are saved, a separately identified evaluation step may read the private case key and reference measurements. It must not be importable/callable from the provider runner. It can be a small separate analysis script/document, not a new service.

Report separately:

- Whether a proposed direction would undo the known preparation direction.
- Whether a change was suggested on the producer-approved control (task-defined unnecessary-change observation).
- Signed magnitude and its relation to the nominal preparation, without claiming physical fader ground truth where none was measured.
- No-change, abstention, invalid and failed cases, without silently treating them as zero-error recovery.

E2 has no resulting audio. Do not report before/after reference RMS improvement, fresh Kick stability, peak safety or musical improvement. A linear-gain projection may be shown only as an explicitly hypothetical arithmetic estimate, not the primary outcome, and cannot simulate DAW processing or establish guard safety. Actual resulting-audio/reference distance belongs to E4.

Do not fit a threshold from three cases or claim general accuracy. A balanced case receiving a change is evidence about behavior under this task, not a universal proof that the proposed change would sound worse. The owner may judge explanation/usefulness, with prior knowledge disclosed; no professional listener recruitment is required for E2.

## 9. Small implementation handoff

Deliver a create-only experiment package under `evaluation/e2-ht02-proposals-v001/` (or an unused equivalent), with prepare, single-case dispatch and read-only report steps using existing components. Keep original input and evidence folders unchanged. Default invocation prepares only; dispatch requires the exact frozen package and separate authorization. No production source changes should be necessary. Report any actual incompatibility before expanding scope.

Meaningful local checks: prepare/rebuild all requests offline; prove no executor/FL construction; test only the thin glue that could send a changed request or duplicate a call. Existing E1 parser/gate tests already cover those contracts. Do not add a large duplicate test matrix or rerun the full suite merely for experiment documentation. No live call belongs to this handoff until the exact payloads are reviewed/approved.

## 10. Owner decisions to freeze

1. Approve the direction-neutral intent in section 3.
2. Approve hypothetical Bass bounds [-3,+3] dB with no minimum step and guards Master peak <= -1 dBFS / Kick delta <= 0.1 dBFS; no Bass-level target or delta guard.
3. Approve the proposal-only budget representation in section 4, explicitly not a live control claim.
4. Approve preparing exactly the three neutral HT02 cases in lexical order. Later provider authorization is a separate approval of the frozen requests, at most one call per case.

Until these choices are approved this is a draft. No current FL project selection, calibration or device installation is needed for E2.
