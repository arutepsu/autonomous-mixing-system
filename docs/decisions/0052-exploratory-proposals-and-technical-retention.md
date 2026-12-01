# ADR-052 — Exploratory proposals and technical retention, E1 (2026-12-01)

- **Status:** Proposed. E1 implemented with tests first and reviewed. E2, E3 and E4 are not started. No provider call, MIDI device, installation, dataset change or live run.
- **Source:** `../superpowers/plans/2026-12-01-exploratory-mixing-evaluation.md`, sections 3 to 6 (E1); owner authorization of E1 only.
- **Relation:** intentionally revises, for explicitly exploratory runs only, ADR-046 (every action needs a diagnosed problem or an approved objective), ADR-049/050 (a hypothesis informs no action) and ADR-051 (the fixed hypothesis label). Earlier evidence and record meanings stay. Concerns FR-05 to FR-10 and SR-07/SR-08; no requirement text or status changes.

## Decision

1. **Proposal.** `ProposeExploratoryAction` holds an action, an expected effect and the existing `ActionJustification`. It names no candidate, hypothesis or objective; its evidence is the decision's own observation references.
2. **Criteria type as the declaration.** `ExploratoryCriteria` extends `AcceptanceCriteria` with empty targets and improvements and at least one technical guard, under its own codec tag. The type is the only exploratory flag. Ordinary criteria still need a target and an improvement, and no objective can be approved without a target.
3. **Target status.** `TargetStatus.NOT_CONFIGURED` belongs to exploratory criteria and only to them, in both directions; an empty target list is neither satisfied nor unmet.
4. **Gate.** An exploratory proposal outside an exploratory run is a structurally invalid response. Inside one, at least one cited observation must be available; otherwise the additive `ExploratoryBlocked` ends the run as `insufficient_evidence`. The gate judges no direction, size or musical choice and needs no hypothesis, positive diagnosis or minimum change. The diagnosis and objective gates are unchanged, so a hypothesis still justifies no diagnosis-based action. Protection, permission, bounds, preflight and budgets apply as before; nothing is clamped or substituted.
5. **Initial routing.** Passing guards lead to the existing baseline-readiness check and then to a decision, never to an initial success. A failing guard ends the run as `initial_guard_failed` before diagnosis and decision (`FINISH_INITIAL_GUARD_FAILED`). Unavailable guards and comparison baselines keep their existing reasons.
6. **Candidate routing.** Passing guards commit the candidate and end the run with `exploratory_candidate_retained` and the new run outcome `technically_accepted`. That outcome needs a verified, known final state and the time limit exactly as `succeeded` does, but is never `succeeded`. Failed guards restore and allow a bounded later round; unavailable evidence is inconclusive; both use the existing recovery. One retained trial ends the run.
7. **Interface.** Packet and prompt v6 and response schema v4 add the option, its variant and consistent wording: a hypothesis is not by itself an action basis, and uncertain measurements may inform a trial in an exploratory run. `no_justified_action` is defined across all three proposal routes and says that availability does not require a proposal. The variant is offered only with exploratory criteria, an available observation and an advertised control. Runs recorded under earlier interfaces stay readable and are not continued. New hypothesis reports say "informational only: not a diagnosed fault and not by itself an action basis or permission"; the emission rule and method version are unchanged and stored reports are not rewritten.
8. **Run file.** Schema 4 requires `diagnosis_mode` and exploratory criteria and takes no `objective_approvals`; schemas 1 to 3 refuse exploratory criteria. There is no flag or command-line option.
9. **Output.** "TECHNICALLY ACCEPTED: technically accepted exploratory candidate", with "no claim that the mix improved" and a label naming the trial as neither a diagnosed fault nor an approved objective.

## Consequences

- A decision maker can try a reversible change under uncertainty without an invented target. Whether a trial is musically better is evaluated outside the runtime and is not known from its record.
- `succeeded` and `technically_accepted` must not be pooled in an evaluation.
- If a screened run under exploratory criteria also has a diagnosed candidate, the existing diagnosis-based proposal stays available. Its retention is technical too, because these criteria can establish nothing else.
- Guards are the producer's declaration. A Bass-level guard narrower than the permitted change would veto it; the plan recommends not declaring one for the evaluation. E1 fixes no numeric range or guard.
- The calibrated DAW profiles stay cut-only. A boost proposed there is recorded as made and refused without a write. Both directions are tested with labelled simulated capabilities on the offline renderer; that is no evidence of live boost support (E3).

## Evidence and limits

`tests/unit/test_exploratory_core.py` and `tests/unit/test_exploratory_interface.py` (119 tests): records and byte-for-byte old encodings, verification, routing, gate, loop, real renders in both directions, packet, schema, parser, the owned DAW runtime with reopening, and `main`. Synthetic files and simulated transports only. This is contract behavior: no model judgement, reliability, fault detection or perceptual effect is established.
