"""One native plugin slot's on/off state: profile, inspection, apply/restore requests and outcomes (ADR-072).

Separate from the fader contract in ``daw_control``: no dB, normalized position, conversion or cut. Core knows only
the two states; the mapping to DAW raw values belongs to the adapter profile. A confirmed outcome confirms only the
state the DAW reported back, never routing, controller output, the project or audio.
"""

import re
from dataclasses import dataclass
from enum import Enum

from autonomous_mixing.core.records.daw_control import DawBuild
from autonomous_mixing.core.records.identifiers import ExecutionId, VersionRef
from autonomous_mixing.core.records.invariants import require_instance, require_text

_COMMAND_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")


def _require_int(value: object, field: str, minimum: int) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be a built-in int of at least {minimum}")
    return value


def _require_command_id(value: object, field: str) -> str:
    if not isinstance(value, str) or not _COMMAND_ID.fullmatch(value):
        raise ValueError(f"{field} must be 8-64 characters of A-Z, a-z, 0-9, '_' or '-'")
    return value


def _require_bool(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be a bool, got {value!r}")
    return value


def _optional_state(value: object, field: str) -> None:
    if value is not None:
        require_instance(value, PluginSlotState, field)


class PluginSlotState(Enum):
    ACTIVE = "active"
    MUTED = "muted"


@dataclass(frozen=True)
class DawPluginSlotProfile:
    """Declared scope of one slot-state write path: build, project title, insert, zero-based slot, plugin identity.

    Configuration supplied by the adapter; a declaration, not proof that the open project matches it.
    """

    reference: VersionRef
    build: DawBuild
    project_title: str
    insert_index: int
    insert_name: str
    slot_index: int
    plugin_name: str
    parameter_count: int
    event_name: str

    def __post_init__(self) -> None:
        require_instance(self.reference, VersionRef, "DawPluginSlotProfile.reference")
        require_instance(self.build, DawBuild, "DawPluginSlotProfile.build")
        require_text(self.project_title, "DawPluginSlotProfile.project_title")
        _require_int(self.insert_index, "DawPluginSlotProfile.insert_index", 1)
        require_text(self.insert_name, "DawPluginSlotProfile.insert_name")
        _require_int(self.slot_index, "DawPluginSlotProfile.slot_index", 0)
        require_text(self.plugin_name, "DawPluginSlotProfile.plugin_name")
        _require_int(self.parameter_count, "DawPluginSlotProfile.parameter_count", 1)
        require_text(self.event_name, "DawPluginSlotProfile.event_name")


@dataclass(frozen=True)
class DawPluginInspectRequest:
    profile: DawPluginSlotProfile

    def __post_init__(self) -> None:
        require_instance(self.profile, DawPluginSlotProfile, "DawPluginInspectRequest.profile")


@dataclass(frozen=True)
class DawPluginInspection:
    """Observed identity and slot state. ``state`` is present only when build, project, insert and plugin match;
    it may still be ``None`` then (the DAW reported a value outside the profile's known states)."""

    request: DawPluginInspectRequest
    build: DawBuild
    project_title: str
    insert_index: int
    insert_name: str | None
    plugin_name: str | None
    state: PluginSlotState | None

    def __post_init__(self) -> None:
        require_instance(self.request, DawPluginInspectRequest, "DawPluginInspection.request")
        require_instance(self.build, DawBuild, "DawPluginInspection.build")
        if not isinstance(self.project_title, str):
            raise ValueError("DawPluginInspection.project_title must be a str")
        _require_int(self.insert_index, "DawPluginInspection.insert_index", 1)
        for name in ("insert_name", "plugin_name"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"DawPluginInspection.{name} must be a str or None")
        _optional_state(self.state, "DawPluginInspection.state")
        if self.state is not None and not self.matches_profile:
            raise ValueError("DawPluginInspection.state requires a matching build, project, insert and plugin")

    @property
    def matches_profile(self) -> bool:
        p = self.request.profile
        return (self.build, self.project_title, self.insert_index, self.insert_name, self.plugin_name) == (
            p.build,
            p.project_title,
            p.insert_index,
            p.insert_name,
            p.plugin_name,
        )


def _check_request(record, name: str) -> None:
    require_instance(record.execution_id, ExecutionId, f"{name}.execution_id")
    _require_command_id(record.command_id, f"{name}.command_id")
    require_instance(record.profile, DawPluginSlotProfile, f"{name}.profile")
    require_instance(record.inspection, DawPluginInspection, f"{name}.inspection")
    require_instance(record.target, PluginSlotState, f"{name}.target")
    if record.inspection.request != DawPluginInspectRequest(record.profile):
        raise ValueError(f"{name}.inspection answers another profile")
    if record.inspection.state is None:
        raise ValueError(f"{name} needs an inspected known state")
    if record.target == record.inspection.state:
        raise ValueError(f"{name}.target must differ from the inspected state")


@dataclass(frozen=True)
class DawPluginApplyRequest:
    """Set the profile's slot to ``target`` from the freshly inspected state. ``command_id`` is reused on retry."""

    execution_id: ExecutionId
    command_id: str
    profile: DawPluginSlotProfile
    inspection: DawPluginInspection
    target: PluginSlotState

    def __post_init__(self) -> None:
        _check_request(self, "DawPluginApplyRequest")

    @property
    def expected_start(self) -> PluginSlotState:
        return self.inspection.state


@dataclass(frozen=True)
class DawPluginRestoreRequest:
    """Write back the recorded start of the applying command ``restores``. That ``target`` is that recorded start is
    the journal's check; core checks only structure and that the slot is to change."""

    execution_id: ExecutionId
    command_id: str
    restores: str
    profile: DawPluginSlotProfile
    inspection: DawPluginInspection
    target: PluginSlotState

    def __post_init__(self) -> None:
        _check_request(self, "DawPluginRestoreRequest")
        _require_command_id(self.restores, "DawPluginRestoreRequest.restores")
        if self.restores == self.command_id:
            raise ValueError("DawPluginRestoreRequest.restores must name another command")

    @property
    def expected_start(self) -> PluginSlotState:
        return self.inspection.state


class DawPluginRefusalCode(Enum):
    """Pre-write refusals; nothing was written."""

    IDENTITY_MISMATCH = "identity_mismatch"
    UNSUPPORTED_BUILD = "unsupported_build"
    TRANSPORT_PLAYING = "transport_playing"
    EDIT_UNAVAILABLE = "edit_unavailable"
    DRIFT = "drift"
    UNKNOWN_START = "unknown_start"
    UNSUPPORTED = "unsupported"
    DUPLICATE_ID_CONFLICT = "duplicate_id_conflict"
    API_TOO_OLD = "api_too_old"
    UNAVAILABLE = "unavailable"  # failed before the pending intent was recorded; afterwards it is uncertain


class DawPluginUncertainReason(Enum):
    TIMEOUT = "timeout"
    INVALID_REPLY = "invalid_reply"
    READBACK_UNKNOWN = "readback_unknown"
    EXCEPTION_AFTER_WRITE = "exception_after_write"
    DISPATCH_INTERRUPTED = "dispatch_interrupted"
    PENDING_UNRESOLVED = "pending_unresolved"


@dataclass(frozen=True)
class DawPluginWriteRefused:
    command_id: str
    code: DawPluginRefusalCode
    explanation: str
    observed: PluginSlotState | None

    def __post_init__(self) -> None:
        _require_command_id(self.command_id, "DawPluginWriteRefused.command_id")
        require_instance(self.code, DawPluginRefusalCode, "DawPluginWriteRefused.code")
        require_text(self.explanation, "DawPluginWriteRefused.explanation")
        _optional_state(self.observed, "DawPluginWriteRefused.observed")


def _check_written(record, name: str) -> None:
    _require_command_id(record.command_id, f"{name}.command_id")
    require_instance(record.before, PluginSlotState, f"{name}.before")
    require_instance(record.after, PluginSlotState, f"{name}.after")
    _require_bool(record.replayed, f"{name}.replayed")


@dataclass(frozen=True)
class DawPluginWriteConfirmed:
    """The DAW reads the slot in the other state after the single write. ``replayed``: recorded result returned
    again for an identical retry."""

    command_id: str
    before: PluginSlotState
    after: PluginSlotState
    replayed: bool

    def __post_init__(self) -> None:
        _check_written(self, "DawPluginWriteConfirmed")
        if self.after == self.before:
            raise ValueError("DawPluginWriteConfirmed must read a changed state")


@dataclass(frozen=True)
class DawPluginWriteOffTarget:
    """A known write whose read-back still shows the starting state (no effect observed)."""

    command_id: str
    before: PluginSlotState
    after: PluginSlotState
    replayed: bool

    def __post_init__(self) -> None:
        _check_written(self, "DawPluginWriteOffTarget")
        if self.after != self.before:
            raise ValueError("DawPluginWriteOffTarget reads the starting state")


@dataclass(frozen=True)
class DawPluginWriteUncertain:
    """The effect is not established; unresolved until reconciled."""

    command_id: str
    reason: DawPluginUncertainReason
    before: PluginSlotState | None
    after: PluginSlotState | None
    explanation: str

    def __post_init__(self) -> None:
        _require_command_id(self.command_id, "DawPluginWriteUncertain.command_id")
        require_instance(self.reason, DawPluginUncertainReason, "DawPluginWriteUncertain.reason")
        _optional_state(self.before, "DawPluginWriteUncertain.before")
        _optional_state(self.after, "DawPluginWriteUncertain.after")
        require_text(self.explanation, "DawPluginWriteUncertain.explanation")


DawPluginApplyOutcome = (
    DawPluginWriteRefused | DawPluginWriteConfirmed | DawPluginWriteOffTarget | DawPluginWriteUncertain
)
