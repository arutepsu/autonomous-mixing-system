"""Objective evidence for the decision gate (ADR-046, Proposed): the recorded assessment of the current state.

The loop does not judge a second time whether an approved objective is unmet. It reads the recorded
``VerificationAssessment`` events whose assessed state equals the current authoritative state exactly (not only by
revision) and recomputes each result with the same verification rules. Two situations differ:

- **missing**: no assessment of this state is recorded. Each approval gets an unassessed ``ObjectiveEvidence`` and the
  gate refuses any objective-driven proposal (``UNASSESSED``).
- **contradictory**: an assessment without its recorded result, two different results under one ID, a recorded result
  that does not reproduce, or one without the approved target's check. This is an integrity failure
  (``ObjectiveEvidenceContradiction``); the round checks it before any decision call, so nothing is sent.

Binding the selected assessment to the decision's state, criteria and observations is the gate's check.
"""

from autonomous_mixing.core.records.coordinator_progress import RuntimeProgress
from autonomous_mixing.core.records.objectives import ObjectiveEvidence, ObjectiveEvidenceContradiction
from autonomous_mixing.core.records.project import ProjectState
from autonomous_mixing.core.records.verification import VerificationResult
from autonomous_mixing.core.records.verification_assessment import VerificationAssessment
from autonomous_mixing.core.verification.assessment import assess_verification


def _reproduced_assessment(
    payloads: list, state: ProjectState
) -> tuple[VerificationAssessment, VerificationResult] | None:
    results: dict = {}
    for payload in payloads:
        if isinstance(payload, VerificationResult):
            earlier = results.setdefault(payload.validation_result_id, payload)
            if earlier != payload:
                raise ObjectiveEvidenceContradiction(
                    f"two different verification results are recorded under {payload.validation_result_id}"
                )
    latest = None
    for payload in payloads:
        if not isinstance(payload, VerificationAssessment) or payload.assessed.state != state:
            continue
        recorded = results.get(payload.result_id)
        if recorded is None:
            raise ObjectiveEvidenceContradiction(f"the assessment {payload.result_id} of the current state has no "
                                                 "recorded result")  # fmt: skip
        if assess_verification(payload) != recorded:
            raise ObjectiveEvidenceContradiction(f"the recorded result {payload.result_id} does not reproduce from "
                                                 "its recorded assessment")  # fmt: skip
        latest = (payload, recorded)
    return latest


def objective_evidence(progress: RuntimeProgress, state: ProjectState) -> tuple[ObjectiveEvidence, ...]:
    """One record per approved objective: the reproduced latest assessment of ``state``, or unassessed if none exists.

    Raises ``ObjectiveEvidenceContradiction`` for contradictory recorded evidence. Runs without approvals read nothing.
    """
    return objective_evidence_at([event.payload for event in progress.known], progress.objectives, state)


def objective_evidence_at(payloads, approvals, state: ProjectState) -> tuple[ObjectiveEvidence, ...]:
    """The same selection over an explicit trace prefix (``payloads``) and ``approvals``: the loop uses its acknowledged
    events; read-only provenance checks use the prefix before a recorded decision call, so both see the same records."""
    if not approvals:
        return ()
    found = _reproduced_assessment(list(payloads), state)
    evidence = []
    for approval in approvals:
        if found is None:
            evidence.append(ObjectiveEvidence(approval, None, None))
        elif any(c.condition_id == approval.condition_id for c in found[1].checks):
            evidence.append(ObjectiveEvidence(approval, *found))
        else:
            raise ObjectiveEvidenceContradiction(
                f"the recorded result {found[1].validation_result_id} has no check of approved objective "
                f"{approval.condition_id}"
            )
    return tuple(evidence)
