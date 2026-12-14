"""A locally rejected decision call stays a fail-closed, inspectable terminal fact; synthetic temporary WAVs only."""

import socket
from dataclasses import replace

import pytest
from test_offline_agent_runtime import Transport, create, setup

from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceRejected
from autonomous_mixing.core.records.identifiers import RunEventId
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.run_trace import DispatchIntent, OperationKind, OperationObserved
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime


def oversized(tmp_path, monkeypatch):
    """The real packet bound refuses construction before any exchange is stored or sent."""
    monkeypatch.setattr(socket.socket, "connect", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network")))
    f, r = setup(tmp_path)
    t = Transport(["no_change"])
    t.config = replace(t.config, max_request_bytes=1)
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    return t, report


def test_locally_rejected_call_is_recorded_without_dispatch_and_reopens_for_inspection(tmp_path, monkeypatch):
    t, report = oversized(tmp_path, monkeypatch)
    assert t.calls == []
    assert report.final_run.usage.render_calls == 0
    assert report.final_run.final_project_state is FinalProjectState.UNCHANGED
    payloads = [e.payload for e in report.trace.events]
    assert sum(isinstance(p, DecisionEvidenceRejected) for p in payloads) == 1
    assert not any(isinstance(p, OperationObserved) and p.operation is OperationKind.DECIDE for p in payloads)
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.evidence.verify_run(runtime.snapshot) is None
        assert runtime.classification == "finished"
        with pytest.raises(ValueError):
            runtime.start()
    assert t.calls == []


def _rebuilt(snapshot, events):
    """Same events in a new order, renumbered; inserted copies get their own fresh event IDs."""
    seen, out = set(), []
    for i, event in enumerate(events, start=1):
        if event.event_id in seen:  # inserted copy: fresh ID, predecessor's time and usage keep the trace monotone
            event = replace(
                event,
                event_id=RunEventId(f"{event.event_id.value}-copy-{i}"),
                created_at=out[-1].created_at,
                usage=out[-1].usage,
            )
        seen.add(event.event_id)
        out.append(replace(event, sequence=i))
    return replace(snapshot, events=tuple(out))


def test_rejection_cannot_stand_in_for_a_missing_duplicate_or_resent_call(tmp_path, monkeypatch):
    oversized(tmp_path, monkeypatch)
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        snapshot = runtime.snapshot
        events = list(snapshot.events)
        index = next(i for i, e in enumerate(events) if isinstance(e.payload, DecisionEvidenceRejected))
        intent = next(
            e for e in events if isinstance(e.payload, DispatchIntent) and e.payload.operation is OperationKind.DECIDE
        )
        verify = runtime.evidence.verify_run
        assert verify(_rebuilt(snapshot, events)) is None  # control: renumbering alone changes nothing
        # The rejection without its decision intent.
        assert verify(_rebuilt(snapshot, [e for e in events if e is not intent])) is not None
        # The same call rejected twice.
        assert verify(_rebuilt(snapshot, [*events[: index + 1], events[index], *events[index + 1 :]])) is not None
        # A decision dispatched again after its rejection would be a resend, never inspectable as finished.
        assert verify(_rebuilt(snapshot, [*events[: index + 1], intent, *events[index + 1 :]])) is not None
        # A decision result observed for a rejected call contradicts the fail-closed record.
        observed = replace(intent, payload=OperationObserved(intent.event_id, OperationKind.DECIDE, _failure()))
        assert verify(_rebuilt(snapshot, [*events[: index + 1], observed, *events[index + 1 :]])) is not None


def _failure():
    from autonomous_mixing.core.records.results import PortFailure, PortFailureCode

    return PortFailure(PortFailureCode.INVALID_INPUT, "synthetic", False)
