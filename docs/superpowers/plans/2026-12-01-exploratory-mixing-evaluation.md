# Exploratory gain decisions and controlled evaluation

Date: 2026-12-01. Status: Draft for owner review; planning only.
Source checkpoint: `7b1b2bb`. Existing uncommitted provider-trial research-log entries are preserved.
This revises the direction of the earlier informational-hypothesis integration plan. It does not authorize implementation, provider calls, calibration, installation or live writes.

## 1. Purpose

Let the agent judge whether a reversible Bass gain change is worth trying, including either direction or no change. A musical hypothesis need not be proven before a trial is allowed. Test the judgement afterwards instead of requiring a numerical objective that supplies the answer.

Keep the current project structure, measurement adapters, provider adapter, audit, admission, export, verification, acceptance and recovery machinery. This is a focused proposal/evaluation policy extension, not an LLM agent framework. No new orchestration service, tool planner, registry, confidence threshold, retry system or generic authorization framework.

## 2. What the current results actually mean

- The HT01 -0.25 dB proposal follows an already-approved target 0.25 dB below the measured Bass RMS and a 0.25 dB minimum improvement. It is not evidence that the agent inferred the approximately 3 dB prepared change.
- Trial permissions allowed only a smaller Bass cut. The default calibrated profiles allow cuts of 0.1 to 3 dB, but do not implement general gain increases. These are different limits.
- The current Bass RMS delta guard is +/-1 dB; widening action permission alone would still cause a larger change to be rejected by that guard.
- Informational hypotheses currently cannot justify a proposal at schema, parser or core-gate level. This deliberately blocks the judgement we now want to evaluate.
- AcceptanceCriteria requires at least one target AND one improvement. INITIAL acceptance ends the run as initial success. Emptying those tuples or inventing a dummy target would be incorrect.
- The HT02 continuous metrics respond to the conditions, but the original cutoff produced no candidate and broad hypotheses occur on all conditions. Neither outcome establishes a fault, its cause or the appropriate direction.
- The low-frequency coverage gap remains. More agent freedom does not repair it; additional similar songs do not repair the proposal policy either.

## 3. Policy we propose instead

Introduce one explicit exploratory proposal path. The model may propose a permitted gain adjustment using producer intent and current measured evidence, including uncertain experimental measurements. It may also retain the state or abstain. No outcome is required by the known preparation label.

The rationale must describe expected effects, uncertainty and assumptions, using the existing ActionJustification. It is a recorded explanation, not proof or private chain-of-thought. Do not add a confidence score, require the 25% rule to trigger, require the model to cite a hypothesis, or require a measured improvement before the candidate exists. Current observation references still need to be real and correctly bound; a proposal with no available cited measurement has no evidence to evaluate.

This path does not turn a hypothesis into a diagnosed fault. An explicitly authorized trial may be reasonable while a diagnosis is uncertain. Existing objective-driven proposals remain available for engineering tests, but are not used in the blind-to-condition correction evaluation.

## 4. Smallest honest contract changes

### 4.1 Proposal

Recommend one additive `ProposeExploratoryAction` outcome: action, expected_effect and the existing ActionJustification. Current observation references already live on Decision; do not duplicate them. No mandatory addressed-candidate, hypothesis or objective identifier. This avoids mislabelling exploration as diagnosed-problem correction and avoids manufacturing candidates or objectives.

Offer and gate it only under the explicit exploratory criteria below. Validate the existing state/context/controller/reference bindings and require some available cited evidence. Pass the action to the existing track/scope/permission/range admission. The gate does not judge musical correctness or insist that a scalar proves a gain direction. Existing diagnosis-based and objective-based gates stay unchanged for their original uses.

No new action operation: retain SetTrackGain, its absolute application-gain meaning and the existing budgets. A proposal is not permission to execute outside the run's declared action space.

### 4.2 Technical verification without an artificial musical target

Recommend an additive `ExploratoryCriteria` subtype using the existing criteria ID/version/guards structure, explicitly empty targets and improvements, and nonempty technical guards. Keep ordinary AcceptanceCriteria's requirements and stored field meanings unchanged. Use the criteria type as the run's exploratory-policy declaration; avoid another free-floating policy flag and combinations of redundant mode switches.

Represent target status as not configured/not applicable through an additive typed status, rather than calling an empty target list satisfied or unmet. Update verification references and routing together. The implementation must reject this status for legacy target-based criteria.

Required behavior:

| Stage | Technical result | Behavior |
| --- | --- | --- |
| Initial state | Required applicable guards/inputs available and passing | Continue to a decision; do not finish as initial criteria met |
| Initial state | Guard fails or required evidence unavailable | Stop with a clear technical baseline reason; no exploratory dispatch |
| Candidate | Export/integrity and all applicable guards pass | Retain/commit the candidate as technically accepted, then finish this first trial |
| Candidate | A guard fails | Existing rejection and verified recovery path |
| Candidate | Evidence missing/uncertain | Existing inconclusive/recovery path |
| Decision | No change or abstention | Finish normally, without claiming musical success |

Delta guards still compare to the correct initial/attempt state and may be not applicable before a candidate. A missing candidate guard cannot pass. Reuse existing checks and routes where their meaning fits; add a route/status only where required to avoid a false success claim. Audit all initial and candidate stopping rules, not only assess_verification.

A technical commit means the selected state passed the declared operational checks. It is not an assertion that the mix improved. Output must say technically accepted exploratory candidate and separate it from musical evaluation. Do not silently report candidate_criteria_met as a recovered musical fault.

The first exploratory run ends after one retained candidate. Repeated autonomous refinement needs evidence and a stopping definition later; do not add it now. Rejection recovery and existing hard budgets continue to bound any subsequent decision round.

### 4.3 Compatibility and interface

Additive records/tags preserve old run-store field sets. Existing screened and approved-objective runs keep their behavior. A fresh exploratory run uses a new run ID and explicit declaration; no historical trial is converted.

The new response variant requires a versioned response-schema change; packet and prompt also need new versions. Hypothesis evidence text currently says it is never an action basis in any interface. Update fresh evidence/prompt wording consistently to distinguish informational evidence from explicit permission to explore. Do not change the hypothesis emission rule or rewrite stored reports. Older interfaces stay readable and are not reinterpreted for continuation.

Reuse B2 diagnosis_mode for measurement/diagnosis selection. Keep the distinction between that method selection and the exploratory decision/verification policy. Implementation should choose one strict run-file version for declaring the new criteria/outcome support; do not add a CLI override or a collection of optional flags. Record exact request, response, policy, source and interface identities through the existing audit.

## 5. Action space and guards

For evaluating prepared upward and downward Bass changes, the action space must permit both directions. Use the SAME permitted directions and limits for every neutral case, including balanced controls. Do not derive permission direction or a target from the private condition label.

Recommended development declaration: Bass-only adjustments up to approximately +/-3 dB relative to the starting application gain, with the exact feasible range computed from supported control and signal bounds. This is an engineering test range chosen to cover the nominal preparation size, not a scientific detector threshold or a guarantee of exact recovery. Confirm and freeze the numeric range before the trial. Actual preparation changes may differ from nominal +/-3 dB; evaluate the measured audio instead of claiming exact fader-error ground truth where none was recorded.

Do not keep the old +/-1 dB Bass-RMS guard as an accidental veto on a permitted 3 dB change. Prefer the already-enforced gain permission as the adjustment-size bound; remove that redundant Bass-RMS guard for exploratory evaluation unless the owner has a separate musical reason for it. Keep a declared Master peak ceiling and the existing fresh Kick control guard. Do not add a replacement arbitrary improvement threshold. Fixed values require owner agreement, not post-result tuning.

Existing device set_gain_db and core profile/gate contracts are cut-only. Restoration can move back up, but is not a general boost API and must not be used as one. Bidirectional control needs a focused, reviewed extension of those existing paths: preserve conversion agreement, exact scope/build checks, command identity, journal lineage and recovery. No new adapter or generic parameter framework. Existing conversion evidence may inform the extension, but it does not by itself establish tested positive-write behavior.

HT02 has no production calibrated scope. Record its real title, Bass insert/name, build, routing, start and supported range before a separately authorized validation. Do not reuse HT01's title/profile or widen it silently. This is physical binding/control work, not a rule restricting the model's reasoning.

Until that work is ready, provider-only observation may expose BOTH directions as hypothetical choices clearly marked non-executable. Never present the existing cut-only live profile as bidirectional capability, and do not execute a clamp, a smaller substitute or a different-direction action silently. Preserve the proposed action in the audit even if it is outside executable capability.

## 6. Reviewable increments — no extra infrastructure

### E1 — proposal and technical acceptance, tested on simulated components

Implement the exploratory outcome/criteria/status, full schema/prompt/parser/gate integration and initial/candidate stopping behavior together. No dummy target and no global relaxation of existing criteria. Preserve budget, integrity, exact references and recovery. Cover the new policy through the existing runtime composition with labelled transports and synthetic WAVs. Expose one explicit run declaration only after the whole path works. No device installation or actual provider call.

Tests first: no target leak; no automatic initial success; available evidence with uncertain hypotheses can support an exploratory proposal; no candidate is required; either direction accepted within declared simulated capability; no-change/abstention remain valid; guards determine only technical retention; invalid references/protected tracks/out-of-range actions still refuse; rejection restores; accepted authority remains authoritative; restart/audit/old records preserve their meanings.

### E2 — observe choices on the existing HT01/HT02 cases

Freeze one direction-neutral producer intent and one action space. Suggested intent for owner review: "Maintain a balanced house mix with a clear Kick and audible, supportive Bass. Adjust Bass only when your judgement and the supplied evidence justify it; either direction, no change or abstention is acceptable."

Use the existing neutrally packaged cases, separate run IDs/history per case, same model/settings and no reference-derived runtime target or objective. Do not force a hypothesis to trigger or a proposal to appear. A request still needs truthful measurements/limitations. Permit at most one call per case for the first demonstration, with a pre-agreed total; no automatic retries or selective reruns. This is a provider-only observation, not an execution trial or model-reliability estimate.

Evaluate the model's chosen direction/magnitude, unnecessary changes on balanced controls, use of evidence and uncertainty. Compare all outcomes, including abstentions. Review before changing control code solely to enable an action the current model never chooses.

### E3 — bidirectional existing control path and HT02 live scope

Extend and test the existing gain-write operation and profile declaration in both directions. Review its dependency on shared/frozen protocol files before editing; any device change, install/reload and live validation is separately authorized. Establish HT02's own tested scope and range. Do not hide a missing boost path behind manual intervention or a restoration request.

Reuse the established calibration/check procedure with the smallest necessary symmetric validation, exact restoration and persistent uncertainty handling. Do not repeat unrelated architecture work. Test simulated positive/negative writes, boundaries, drift, reply loss/replay, exact recovery and cross-scope refusal. Existing cut-only profiles/commands keep their original interpretation.

### E4 — execute and evaluate a small controlled case set

After the existing paths support the declared space, run one bounded proposal/export/verification cycle per selected neutral case. Use the matching saved project and current baseline, preserve manual export workflow, and export Bass, Kick control and Master. The operator may need to know which project to open; never send that private condition mapping to the model. Record that the investigator is not blind.

A passing candidate is retained technically; a failing one follows existing recovery. After records are frozen, evaluate against the private reference outside runtime. No extra live operation follows from an evaluation score.

## 7. Evaluation: use the dataset for the intended question

Separate engineering tests with prescribed objectives (such as the old 0.25 dB trial) from exploratory correction tests. Do not pool their success rates.

For each exploratory case record:

- Proposal outcome: gain up, gain down, no change or abstention; actual absolute application gain and delta from the start.
- Whether a change was suggested on the producer-approved balanced control. Report this as a task-defined unnecessary-change measure, not a universal perceptual false-positive rate.
- Direction relative to the privately recorded preparation, evaluated afterwards. A known injection identifies what changed; it does not guarantee that the current public evidence can reveal it.
- Before/after distance to the reference Bass stem RMS, using matching export settings and time interval. Report signed and absolute error; an improvement means closer on THIS level measure, not automatically a better mix. Do not substitute nominal +/-3 dB or exported RMS differences for an unrecorded physical fader reading.
- Master peak, fresh Kick change, actual execution/recovery result and resource use. Distinguish invalid responses, permitted abstentions, technical refusals and musically poor proposals.
- Descriptive model measurements and their coverage. Per-case frozen supports may differ; do not interpret their fractions as a paired same-support comparison. A paired report requires the reviewed common-support procedure.
- Producer judgement after the result is frozen, with knowledge and any listening/level-matching procedure disclosed. No professional listeners are required for an engineering thesis; one producer's judgement is limited evidence and must be labelled accordingly.

Runtime must not read the reference, nominal shift, private case key or evaluation result. Balanced controls can be neutral input cases; the agent is not given their status or a second reference alongside them. No cross-case decision history that reveals the private pairing.

HT01 and HT02 are related development compositions, not six independent songs just because each has variants. Their similar construction is useful for a controlled check and weak for generalisation. Use them now to establish whether the revised experiment is meaningful. Add a few genuinely different arrangements/sounds later under a frozen preparation protocol; do not require a large corpus before this test or tune the rule until known cases pass.

## 8. Proposed decisions

1. Authorize an explicit exploratory gain-proposal policy; uncertain measurements may inform action without proving a fault. Keep ordinary diagnosis/objective routes unchanged.
2. Replace forced level targets/minimum improvement with guard-only technical verification for THIS policy. Technical retention is not musical acceptance.
3. Evaluate both directions with the same permissions for all conditions; approximately +/-3 dB is a proposed test scope, subject to supported control and owner approval. Do not retain the old 1 dB RMS-change veto accidentally.
4. Implement E1 first, then observe E2 before the focused E3 live-control extension. No new dataset is required immediately.

No numerical detector threshold change is proposed. No current live run is launched or authorized by this draft. The earlier HT01 write-trial preparation is paused; the owner reports HT02 is open, but its exact currently open variant/scope has not been established here. An implementation ADR must record the intentional revision to ADR-046/049/050/051 before code, keeping prior evidence and record meanings intact.

## 9. E1 outcome (2026-12-01; uncommitted)

Implemented as in sections 4.1 to 4.3 and the E1 increment; ADR-052 records the decisions. E2, E3 and E4 are not started, and no numeric range or guard value was fixed. Choices and deviations:

- **Run file.** Schema 4 is the one declaration: exploratory criteria and `diagnosis_mode`, no approvals. The criteria type and the schema number must agree.
- **Run outcome.** Besides the termination reasons `exploratory_candidate_retained` and `initial_guard_failed`, a new run outcome `technically_accepted` was needed: the existing `succeeded` would have stored a success claim. It has the same verified-state and time-limit conditions.
- **Gate record.** `EvidenceBlocked` needs candidate identifiers, so an unsupported exploratory proposal has its own additive `ExploratoryBlocked`.
- **Evidence wording.** The limitation in new hypothesis reports changed with the interface (section 4.3); no stored report was rewritten and the rule is unchanged.
- **Diagnosed route.** A diagnosis-based proposal stays possible in an exploratory run, with its own gate unchanged; its retention is technical.
- **Directions.** Both gain directions are tested with labelled simulated capabilities on the offline renderer and real synthetic files; the DAW path is tested with a cut and with a refused boost.

No contract contradiction was found. The Bass-level guard noted in section 5 is a declaration for E2 and later, not code.
