# ADR-046 — Objective-driven proposals from producer-approved measured objectives (2026-11-27)

- **Status:** Proposed. Implemented in two increments with regression tests written before the code (Increment 1 core, including two review corrections; Increment 2 driver and decision interface v3), uncommitted for owner review. No provider call, MIDI device, live run or threshold change.
- **Source:** the owner approved on 2026-11-26 an explicit objective-driven proposal path beside the diagnosis-required path ([ADR-045](0045-decision-interface-v2-and-diagnosis-required-proposals.md), policy A). The approval included five amendments: complete-assessment binding, explicit start/continuation/restart, a singular addressed objective, the direction check as a limited assumption, and precise approval provenance. Two Increment 1 review corrections followed on 2026-11-27: a strict validator by default, and an integrity stop before any decision call.
- **Relation:** extends ADR-045 (interface v2 to v3) without editing it. It reuses admission ([ADR-018](0018-explicit-gain-action-admission-policy.md)), budgets, DAW control, export continuation and recovery (ADR-035 to ADR-040), and provenance gating ([ADR-041](0041-provider-run-evidence-gate.md)).

## Context

The HT01 trials had an unmet, operator-declared level target but no diagnosis candidate, so under policy A only abstention or no change was possible. Acting on an explicit producer objective can be legitimate automation, provided it is represented honestly as its own justification basis. It must never be turned into a diagnosis, presented as a masking correction, or used to force a write.

## Decision

1. **Approval record.** `ApprovedObjective` names one target condition of the run's criteria and binds its exact metric, scope, operator, threshold and unit. It names one track, and a direction that must agree with the operator (`le`/`lt` is lower, `ge`/`gt` is higher). It carries a public statement and `declared_by`. That identity and time are recorded declarations, not authenticated proof; when the owner enters them, the owner is acting as producer. Improvement conditions and guards are never approvable. A threshold edit voids the approval.
2. **New outcome type.** `ProposeObjectiveAction(action, expected_effect, objective_id, justification)` sits beside `ProposeAction`. Its type labels the basis in every record. `ProposeAction`, `Situation`, `RunRequest` and `MusicalContext` keep their stored field sets; `Situation` is persisted in run stores, so objective evidence travels separately.
3. **Strict validation.**
   - `validate_decision_response(request, response, approvals=())` rejects every objective-driven proposal that does not name one of the run's approvals.
   - Admission and its preflight and DAW-correction reruns use the explicitly named `validate_gated_decision_response`. It checks references, controller, candidates and track, not approval, because it runs only after the mandatory gate.
4. **Recorded evidence and integrity.**
   - The loop uses the latest recorded `VerificationAssessment` whose assessed state equals the current authoritative state exactly. It uses it only if recomputing the result reproduces the recorded one.
   - No such assessment means the objective is unassessed.
   - Contradictory records stop the run with `runtime_contract_failed` at the start of the round, before diagnosis and before any decision call. Contradictory means: an assessment without its result, two different results under one ID, a non-reproducing result, or a result without the target's check.
5. **Gate.** `ObjectiveNotEstablished` has six reason codes and is recorded, never executed. The proposal reaches `ReadyForAdmission` only when all of these hold:
   - the assessment is bound to the decision's exact state, criteria and full observation records;
   - the target check is FAIL;
   - the proposal cites that check's evidence;
   - the action is on the approved track;
   - the gain moves in the approved direction.
6. **Limited direction assumption.** Lowering a track's gain lowers its measured stem level under simple linear multiplication of the analysed signal. A DAW export with post-fader processing, automation, sidechaining or limiting need not follow this. The check only refuses wrong-way or unchanged proposals; the fresh export and verification decide the actual result.
7. **Eligibility (driver).** An approval is accepted only for single-stem `audio.sample_rms_dbfs@1` or `audio.sample_peak_dbfs@1` targets measured on that track's own stem, and only if it was declared no later than run creation.
8. **Start, continuation and restart.**
   - `run`, `run_daw` and `resume_daw` handle approvals. They are validated before any operation and recorded once as `ObjectiveApprovalSet` after the start check. A continuation or durable restart reloads them from the trace.
   - `DawAgentRuntime.create` freezes the approvals once, before the run store exists, as `objectives/<sha256>.json` in the runtime folder. It records the digest in the binding's runtime settings, but only when approvals exist, so earlier bindings stay byte-identical.
   - `reopen` reloads the frozen file automatically and refuses before any provider or MIDI construction when the file is missing, altered, accompanied by other files, or when the trace does not hold exactly one `ObjectiveApprovalSet` equal to it (missing, duplicate and mismatched records all refuse). It also refuses approval artifacts that exist without a recorded digest.
9. **Decision interface v3.** Packet, prompt and response schema are `@3`.
   - The packet lists `approved_objectives`, each with its recorded status (`unmet`, `met` or `unassessed`) and evidence aliases. The status is reported, not decided; the gate re-checks it.
   - `decision_options` lists `proposal_bases` and an availability block for `propose_objective_action` with its eligible objectives and factual reasons (`no_approved_objective`, `objective_not_unmet`, `no_gain_control_for_objective_track`).
   - The per-call schema offers `propose_objective_action` only when an objective is eligible. It has a singular `addressed_objective` string enum, track and evidence enums, and `minItems: 1` on `evidence_refs`.
   - The parser requires one condition alias of an approved objective and is otherwise as strict as before.
   - The decision port and the evidence port receive the call's objective evidence as an optional argument. Provenance re-verification recomputes that evidence from the trace prefix.
   - v1 and v2 records stay readable with their labels and are never revalidated.
   - The prompt and glossary describe both proposal options consistently: each has its own availability, availability is not a recommendation, exhausted budgets do not change availability, and an unmet target is a basis only as a listed unmet approved objective. (Corrected 2026-11-29, before any commit or live use of version 3: sentences left from version 2 told the model to abstain whenever `propose_action` was unavailable and that an unmet target is never a basis.)
10. **Run file and labelling.**
    - Run-file schema 2 requires an explicit `objective_approvals` list, which may be empty. Schema 1 refuses the key.
    - The CLI outcome adds: "objective-driven engineering action toward a producer-approved measured objective: not a masking correction, not a diagnosed-problem correction and not evidence of perceptual improvement".

## Proposed FR-06 wording (for owner review; `requirements.md` is not edited)

> FR-06: The AI agent receives structured measurements, problem candidates, producer intent (including producer-approved measured objectives, whose identity and timestamp are recorded declarations) and iteration history. It returns one of the following:
> - a structured correction proposal that addresses supplied problem candidates;
> - an explicitly labelled objective-driven engineering proposal that addresses one approved objective, shown unmet by a deterministic, recorded assessment of the current state;
> - an explicit no-action or insufficient-evidence outcome with a reason.
>
> An objective-driven proposal is never presented as a diagnosed-problem correction, a masking correction or a perceptual improvement.

## Consequences

- A run with approvals may act without a diagnosis candidate, but only toward an unmet, exactly approved, single-stem level objective. Admission, budgets (including a zero-write budget), verification and recovery apply unchanged.
- The same target both motivates and verifies the action. Results are objective-driven engineering outcomes, counted separately from diagnosis-driven ones, and never masking corrections or perceptual claims.
- Runs without approvals, and all earlier runs, behave exactly as before. Their bindings, traces and stores are unchanged and readable; v1 and v2 runs cannot be continued by this code.

## Evidence

Deterministic tests only, using simulated FL and provider transports on synthetic WAVs:

- `tests/unit/test_objective_proposals.py`: records, validation, gate, integrity distinction;
- `tests/unit/test_objective_daw_loop.py`: write, export, accept or restore; blocks; no decision call on contradictory evidence; durable restart; intermediate acceptance;
- `tests/unit/test_objective_interface.py`: packet, schema and parser v3;
- `tests/unit/test_objective_runtime.py`: freezing, reload refusals before transports, eligibility, run file, labelled outcome after reopen and continuation.

## Open questions

- Whether the provider's structured-output mode accepts the v3 per-call schema, and whether a model uses `propose_objective_action` appropriately. Both need separately authorized live calls.
- Approval provenance is declarative. Authenticated producer sign-off is out of scope.
- The HT01 fresh-Kick verification limitation recorded in the trial plan still applies to any corrective trial.
