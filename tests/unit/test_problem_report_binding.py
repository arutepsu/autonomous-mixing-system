"""Cross-record consistency regressions; no waveform/authenticity claims."""

from dataclasses import replace
from datetime import timedelta

import pytest
from test_problem_verification import TaskTransport, create, setup

from autonomous_mixing.core.records.identifiers import RunEventId, VersionRef
from autonomous_mixing.core.records.run import CorrectionAttempt
from autonomous_mixing.core.records.verification import VerificationResult
from autonomous_mixing.core.records.verification_assessment import VerificationAssessment
from autonomous_mixing.drivers.offline_runtime import verification_report_of


@pytest.mark.parametrize("role", ["assessed", "before", "initial"])
def test_report_rejects_crosswired_state(tmp_path, role):
    f, request = setup(tmp_path)
    with create(
        tmp_path, request, f, TaskTransport([("set_track_gain", -1), ("set_track_gain", -2), "no_change"])
    ) as runtime:
        runtime.start()
        request, snapshot = runtime.request, runtime.snapshot
    event = next(
        e
        for e in snapshot.events
        if isinstance(e.payload, VerificationAssessment)
        and e.payload.before is not None
        and e.payload.initial is not None
        and e.payload.before.state.revision != e.payload.initial.state.revision
    )
    bundle = getattr(event.payload, role)
    state = replace(
        bundle.state,
        snapshot=replace(bundle.state.snapshot, captured_at=bundle.state.snapshot.captured_at + timedelta(seconds=1)),
    )
    changed = replace(event.payload, **{role: replace(bundle, state=state)})
    snapshot = replace(
        snapshot, events=tuple(replace(e, payload=changed) if e == event else e for e in snapshot.events)
    )
    with pytest.raises(ValueError):
        verification_report_of(request, snapshot)


@pytest.mark.parametrize(
    "attack",
    [
        "measurements",
        "duplicate_result",
        "duplicate_assessment",
        "duplicate_attempt",
        "validation",
        "acceptance",
        "selected_targets",
    ],
)
def test_report_rejects_crosswired_associations(tmp_path, attack):
    f, request = setup(tmp_path)
    with create(tmp_path, request, f, TaskTransport([("set_track_gain", -1), "no_change"])) as runtime:
        runtime.start()
        request, snapshot = runtime.request, runtime.snapshot
        assert verification_report_of(request, snapshot) == runtime.verification_report
    events = list(snapshot.events)
    if attack.startswith("duplicate"):
        cls = {
            "duplicate_result": VerificationResult,
            "duplicate_assessment": VerificationAssessment,
            "duplicate_attempt": CorrectionAttempt,
        }[attack]
        index = next(i for i, e in enumerate(events) if isinstance(e.payload, cls))
        events.insert(index + 1, replace(events[index], event_id=RunEventId("duplicate")))
        events = [replace(e, sequence=i) for i, e in enumerate(events, 1)]
    elif attack == "acceptance":
        snapshot = replace(snapshot, acceptances=())
    elif attack == "validation":
        index = next(i for i, e in enumerate(events) if isinstance(e.payload, CorrectionAttempt))
        attempt = events[index].payload
        checks = attempt.validation.checks
        validation = replace(attempt.validation, checks=(replace(checks[0], explanation="crosswired"), *checks[1:]))
        events[index] = replace(events[index], payload=replace(attempt, validation=validation))
    elif attack == "selected_targets":
        # A nonempty known selection is required by the record; a different order/set needs a multi-target fixture.
        from autonomous_mixing.core.records.decision import DecisionResponse
        from autonomous_mixing.core.records.run_trace import OperationObserved

        index = next(
            i
            for i, e in enumerate(events)
            if isinstance(e.payload, OperationObserved) and isinstance(e.payload.outcome, DecisionResponse)
        )
        response = events[index].payload.outcome
        from autonomous_mixing.core.records.identifiers import ConditionId

        decision = replace(
            response.decision,
            outcome=replace(response.decision.outcome, target_ids=(ConditionId("not-selected-in-assessment"),)),
        )
        events[index] = replace(
            events[index], payload=replace(events[index].payload, outcome=replace(response, decision=decision))
        )
    else:
        index = next(i for i, e in enumerate(events) if isinstance(e.payload, VerificationAssessment))
        assessment = events[index].payload
        measurements = assessment.measurements
        altered = replace(
            measurements[0], definition=replace(measurements[0].definition, analyzer=VersionRef("other", "1"))
        )
        events[index] = replace(events[index], payload=replace(assessment, measurements=(altered, *measurements[1:])))
    snapshot = replace(snapshot, events=tuple(events))
    with pytest.raises(ValueError):
        verification_report_of(request, snapshot)
