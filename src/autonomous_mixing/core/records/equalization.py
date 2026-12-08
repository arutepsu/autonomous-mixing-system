"""Bell (peaking) EQ records: operation, stored setting, per-project state, bounds and permissions (bounded-EQ plan E2b).

One absolute bell slot per track. ``SetTrackBellEq`` is a requested absolute setting of that slot and may carry zero
gain, which later action handling (E2c) interprets as clearing the slot; a stored ``BellEqSetting`` always has nonzero
gain, so "no EQ" has exactly one representation (no entry, or ``ProjectState.equalization is None``). Records validate
types, finiteness, positive centre frequency and Q only: Nyquist, the configured envelope and execution checks belong
to admission and preflight. Bounds are configuration, not scientifically established ranges, and no minimum step,
quantization or prescribed correction is implied. Native DAW EQ is out of scope (E4).

The Action operation union includes EQ from E2c; gain-only device/provider paths explicitly refuse it.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.identifiers import ProjectId, Revision, TrackId
from autonomous_mixing.core.records.invariants import require_finite, require_instance, require_tuple_of


def _require_positive(value: float, field: str) -> float:
    result = require_finite(value, field)
    if not result > 0.0:
        raise ValueError(f"{field} must be positive, got {value!r}")
    return result


@dataclass(frozen=True)
class SetTrackBellEq:
    """Set a track's single bell slot to an absolute setting; zero gain requests clearing (handled from E2c)."""

    track_id: TrackId
    centre_frequency_hz: float
    gain_db: float
    q: float

    def __post_init__(self) -> None:
        require_instance(self.track_id, TrackId, "SetTrackBellEq.track_id")
        _require_positive(self.centre_frequency_hz, "SetTrackBellEq.centre_frequency_hz")
        require_finite(self.gain_db, "SetTrackBellEq.gain_db")
        _require_positive(self.q, "SetTrackBellEq.q")

    @property
    def setting(self) -> "BellEqSetting | None":
        """The normalized slot: zero gain clears rather than storing an identity filter."""
        return None if self.gain_db == 0 else BellEqSetting(self.centre_frequency_hz, self.gain_db, self.q)


@dataclass(frozen=True)
class BellEqSetting:
    """A stored bell setting (Cookbook peakingEQ parameters); gain is nonzero because zero gain is no EQ."""

    centre_frequency_hz: float
    gain_db: float
    q: float

    def __post_init__(self) -> None:
        _require_positive(self.centre_frequency_hz, "BellEqSetting.centre_frequency_hz")
        if require_finite(self.gain_db, "BellEqSetting.gain_db") == 0.0:
            raise ValueError("BellEqSetting.gain_db must be nonzero: zero gain is represented by no EQ entry")
        _require_positive(self.q, "BellEqSetting.q")


@dataclass(frozen=True)
class TrackEqState:
    """The single bell slot of one track."""

    track_id: TrackId
    setting: BellEqSetting

    def __post_init__(self) -> None:
        require_instance(self.track_id, TrackId, "TrackEqState.track_id")
        require_instance(self.setting, BellEqSetting, "TrackEqState.setting")


@dataclass(frozen=True)
class ProjectEqState:
    """EQ settings of one project state: at least one track, each at most once (one slot, never stacked).

    A state without any EQ is ``ProjectState.equalization is None``, never an empty ``ProjectEqState``.
    """

    project_id: ProjectId
    revision: Revision
    tracks: tuple[TrackEqState, ...]

    def __post_init__(self) -> None:
        require_instance(self.project_id, ProjectId, "ProjectEqState.project_id")
        require_instance(self.revision, Revision, "ProjectEqState.revision")
        require_tuple_of(self.tracks, TrackEqState, "ProjectEqState.tracks", nonempty=True, distinct=False)
        ids = [track.track_id for track in self.tracks]
        if len(set(ids)) != len(ids):
            raise ValueError("ProjectEqState.tracks must hold at most one bell slot per track")

    @property
    def track_ids(self) -> frozenset[TrackId]:
        return frozenset(track.track_id for track in self.tracks)


@dataclass(frozen=True)
class BellEqBounds:
    """Inclusive configured ranges for centre frequency (Hz), gain (dB) and Q; equal endpoints permit one value.

    Values are kept exactly as supplied. No default, step or scientifically motivated range is implied, and the gain
    range may include zero (later read as a clearing request).
    """

    minimum_hz: float
    maximum_hz: float
    minimum_db: float
    maximum_db: float
    minimum_q: float
    maximum_q: float

    def __post_init__(self) -> None:
        low_hz = _require_positive(self.minimum_hz, "BellEqBounds.minimum_hz")
        high_hz = require_finite(self.maximum_hz, "BellEqBounds.maximum_hz")
        low_db = require_finite(self.minimum_db, "BellEqBounds.minimum_db")
        high_db = require_finite(self.maximum_db, "BellEqBounds.maximum_db")
        low_q = _require_positive(self.minimum_q, "BellEqBounds.minimum_q")
        high_q = require_finite(self.maximum_q, "BellEqBounds.maximum_q")
        for name, low, high in (("hz", low_hz, high_hz), ("db", low_db, high_db), ("q", low_q, high_q)):
            if low > high:
                raise ValueError(f"BellEqBounds.minimum_{name} {low} exceeds maximum_{name} {high}")

    def contains(self, operation: SetTrackBellEq) -> bool:
        """Exact inclusive parameter membership; no repair or minimum step."""
        return (
            self.minimum_hz <= operation.centre_frequency_hz <= self.maximum_hz
            and self.minimum_db <= operation.gain_db <= self.maximum_db
            and self.minimum_q <= operation.q <= self.maximum_q
        )


@dataclass(frozen=True)
class TrackEqPermission:
    """Configured bell-EQ ranges for one track."""

    track_id: TrackId
    bounds: BellEqBounds

    def __post_init__(self) -> None:
        require_instance(self.track_id, TrackId, "TrackEqPermission.track_id")
        require_instance(self.bounds, BellEqBounds, "TrackEqPermission.bounds")


@dataclass(frozen=True)
class AvailableTrackEq:
    """One potential ``SetTrackBellEq`` target and its available ranges; not an action with an identity."""

    track_id: TrackId
    bounds: BellEqBounds

    def __post_init__(self) -> None:
        require_instance(self.track_id, TrackId, "AvailableTrackEq.track_id")
        require_instance(self.bounds, BellEqBounds, "AvailableTrackEq.bounds")
