"""Target-bound verification over metadata fixtures, never musical thresholds."""

from dataclasses import replace

import pytest
import test_verification_assessment as f

from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId, VerificationResultId
from autonomous_mixing.core.records.observation import Unavailable
from autonomous_mixing.core.records.verification import (
    BoundProblemFeedbackCriteria,
    TargetProgressBinding,
    Verdict,
)
from autonomous_mixing.core.records.verification_assessment import TargetedVerificationAssessment
from autonomous_mixing.core.verification.assessment import assess_verification


def criteria():
    return BoundProblemFeedbackCriteria(
        CriteriaId("bound"),
        "2",
        (f.target("a", threshold=10), f.target("b", threshold=10)),
        (f.improvement("ia", metric="a"), f.improvement("ib", metric="b")),
        (f.delta("ga", maximum=100, metric="a"), f.delta("gb", maximum=100, metric="b")),
        (
            TargetProgressBinding(ConditionId("a"), (ConditionId("ia"),), (ConditionId("ga"),)),
            TargetProgressBinding(ConditionId("b"), (ConditionId("ib"),), (ConditionId("gb"),)),
        ),
    )


def assessment(before, after, selected=("a",)):
    c = criteria()
    return TargetedVerificationAssessment(
        VerificationResultId("v"),
        f.ATTEMPT,
        c,
        f.bindings(c),
        f._bundle(f.CANDIDATE_STATE, dict(zip(("a", "b"), after))),
        f._bundle(f.BEFORE_STATE, dict(zip(("a", "b"), before))),
        f._bundle(f.INITIAL_STATE, {"a": 0, "b": 0}),
        tuple(ConditionId(s) for s in selected),
    )


@pytest.mark.parametrize(
    "before,after,selected,verdict",
    [
        ((0, 0), (1, 0), ("a",), Verdict.ACCEPTED),
        ((9.5, 0), (10, 0), ("a",), Verdict.ACCEPTED),
        ((0, 0), (0, 2), ("a",), Verdict.REJECTED),
        ((0, 0), (-1, 2), ("a",), Verdict.REJECTED),
        ((0, 0), (1, 0), ("a", "b"), Verdict.REJECTED),
        ((10, 0), (10, 2), ("a",), Verdict.REJECTED),
    ],
)
def test_selected_target_progress(before, after, selected, verdict):
    request = assessment(before, after, selected)
    assert assess_verification(request).verdict is verdict
    assert decode(encode(request)) == request


@pytest.mark.parametrize("change", ["missing", "duplicate", "unknown", "wrong_metric", "unprotected"])
def test_bad_associations_are_refused(change):
    c = criteria()
    bindings = c.target_bindings
    if change == "missing":
        bindings = bindings[:1]
    elif change == "duplicate":
        bindings = (bindings[0], bindings[0])
    elif change == "unknown":
        bindings = (replace(bindings[0], improvement_ids=(ConditionId("missing"),)), bindings[1])
    elif change == "wrong_metric":
        bindings = (replace(bindings[0], improvement_ids=(ConditionId("ib"),)), bindings[1])
    else:
        bindings = (replace(bindings[0], protection_ids=()), bindings[1])
    with pytest.raises(ValueError):
        replace(c, target_bindings=bindings)


def test_nonselected_satisfied_target_is_protected():
    request = assessment((0, 10), (1, 9))
    guards = (request.criteria.guards[0], replace(request.criteria.guards[1], maximum_absolute_delta=f._scalar(0)))
    request = replace(request, criteria=replace(request.criteria, guards=guards))
    assert assess_verification(request).verdict is Verdict.REJECTED


def test_required_unknown_evidence_is_not_success():
    request = assessment((0, 0), (1, 0))
    changed = replace(request.assessed.observations[0], result=Unavailable("fixture domain lost"))
    request = replace(
        request, assessed=replace(request.assessed, observations=(changed, *request.assessed.observations[1:]))
    )
    assert assess_verification(request).verdict is Verdict.INCONCLUSIVE


def test_legacy_record_bytes_and_global_semantics_are_unchanged():
    from autonomous_mixing.core.records.verification import ProblemFeedbackCriteria
    from autonomous_mixing.core.records.verification_assessment import VerificationAssessment

    request = assessment((0, 0), (0, 2))
    old = ProblemFeedbackCriteria(
        CriteriaId("legacy"),
        "1",
        request.criteria.targets,
        (request.criteria.improvements[1],),
        request.criteria.guards,
    )
    request = VerificationAssessment(
        request.result_id, request.mode, old, f.bindings(old), request.assessed, request.before, request.initial
    )
    assert assess_verification(request).verdict is Verdict.ACCEPTED
    encoded = encode(old)
    assert encode(decode(encoded)) == encoded


@pytest.mark.parametrize("selected", [(), ("unknown",), ("a", "a")])
def test_missing_unknown_or_duplicate_selected_targets_are_refused(selected):
    request = assessment((0, 0), (1, 1))
    with pytest.raises(ValueError):
        replace(request, selected_target_ids=tuple(ConditionId(s) for s in selected))
