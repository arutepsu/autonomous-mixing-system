"""The native plugin slot-state port and the structural checks on its responses (ADR-072).

Separate from the fader port ``core.ports.daw``. Obligations on every implementation (contract
docs/superpowers/plans/2026-12-11-p1-peak-slot-state-contract.md; simulated tests demonstrate the intent only):

- record the pending intent durably before dispatch and make at most one write per command;
- an identical retry with the same ``command_id`` never writes again; a different request under it is refused;
- a restore writes back only the journaled start of the command it names;
- everything unknown after dispatch is ``DawPluginWriteUncertain``; exactly-once execution is not claimed.
"""

from typing import Protocol

from autonomous_mixing.core.records.daw_plugin import (
    DawPluginApplyOutcome,
    DawPluginApplyRequest,
    DawPluginInspection,
    DawPluginInspectRequest,
    DawPluginRestoreRequest,
    DawPluginWriteConfirmed,
    DawPluginWriteOffTarget,
    DawPluginWriteRefused,
    DawPluginWriteUncertain,
)
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.results import PortFailure, PortResult, Success


class DawPluginController(Protocol):
    """Inspects, sets and restores one profiled plugin slot state. It must not choose actions or accept audio."""

    def inspect(self, request: DawPluginInspectRequest) -> PortResult[DawPluginInspection]: ...

    def apply(self, request: DawPluginApplyRequest) -> DawPluginApplyOutcome: ...

    def restore(self, request: DawPluginRestoreRequest) -> DawPluginApplyOutcome: ...


def validate_daw_plugin_inspection(request: DawPluginInspectRequest, result: PortResult[DawPluginInspection]) -> None:
    """A ``Success`` answering exactly ``request``, or a ``PortFailure`` (read-only: nothing known)."""
    require_instance(request, DawPluginInspectRequest, "request")
    if isinstance(result, PortFailure):
        return
    if not isinstance(result, Success) or not isinstance(result.value, DawPluginInspection):
        raise ValueError("a plugin inspection response must be Success(DawPluginInspection) or a PortFailure")
    if result.value.request != request:
        raise ValueError("the plugin inspection answers another request")


def validate_daw_plugin_outcome(
    request: DawPluginApplyRequest | DawPluginRestoreRequest, outcome: DawPluginApplyOutcome
) -> None:
    """Written outcomes must start at the request's expected state. With two states this also fixes the end state:
    a confirmed record reads a changed state (its own invariant), which is then the request's target, and an
    off-target record reads the start. Refused and uncertain outcomes are reports and are not judged."""
    require_instance(request, (DawPluginApplyRequest, DawPluginRestoreRequest), "request")
    written = (DawPluginWriteConfirmed, DawPluginWriteOffTarget)
    if not isinstance(outcome, (DawPluginWriteRefused, DawPluginWriteUncertain, *written)):
        raise ValueError(f"unknown plugin apply outcome {outcome!r}")
    if outcome.command_id != request.command_id:
        raise ValueError(f"outcome {outcome.command_id} answers another request than {request.command_id}")
    if not isinstance(outcome, written):
        return
    if outcome.before != request.expected_start:
        raise ValueError("the written plugin outcome does not start where the request expected")
