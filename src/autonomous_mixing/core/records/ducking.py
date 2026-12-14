"""Kick-controlled Bass band ducking records: profile, operation, stored setting, state, bounds, permissions (ADR-074).

One ducking slot per target track, driven by one distinct control track. ``SetTrackDucking`` requests an absolute
depth; zero (also -0.0) means "off" and is never stored, so "no ducking" has exactly one representation (no entry, or
``ProjectState.ducking is None``). Depth is a non-negative cut magnitude in dB. The profile (band, detector, times,
absolute threshold) is bound before a run; the agent chooses depth only. Records validate types, finiteness, sign and
self-routing only. Configured bounds, pair permissions, Nyquist and artifact checks belong to admission and
preflight; no value here is a validated musical norm.

D1 step 1: ``Action`` does not yet accept ``SetTrackDucking``; admission and rendering add explicit handling first.
"""

from dataclasses import dataclass
from enum import Enum

from autonomous_mixing.core.records.artifacts import ArtifactKind, AudioArtifact
from autonomous_mixing.core.records.identifiers import ProjectId, Revision, TrackId
from autonomous_mixing.core.records.invariants import require_finite, require_instance, require_text, require_tuple_of


def _require_positive(value: float, field: str) -> float:
    result = require_finite(value, field)
    if not result > 0.0:
        raise ValueError(f"{field} must be positive, got {value!r}")
    return result


def _require_non_negative(value: float, field: str) -> float:
    result = require_finite(value, field)
    if result < 0.0:
        raise ValueError(f"{field} must be non-negative, got {value!r}")
    return result


def _require_pair(target: TrackId, control: TrackId, owner: str) -> None:
    require_instance(target, TrackId, f"{owner}.target_track_id")
    require_instance(control, TrackId, f"{owner}.control_track_id")
    if target == control:
        raise ValueError(f"{owner} cannot route a track to itself")


class DuckingDetector(Enum):
    """The detector contract of the D0 kernel (dynamic-EQ plan §10)."""

    TRAILING_RMS_GATE_ONE_POLE_V1 = "trailing-rms-gate-one-pole@1"


@dataclass(frozen=True)
class DuckingProfile:
    """Run-bound ducking settings the agent cannot change: bell band, detector, times and absolute threshold."""

    profile_id: str
    detector: DuckingDetector
    centre_frequency_hz: float
    q: float
    detector_window_s: float
    attack_s: float
    release_s: float
    threshold_dbfs: float

    def __post_init__(self) -> None:
        require_text(self.profile_id, "DuckingProfile.profile_id")
        require_instance(self.detector, DuckingDetector, "DuckingProfile.detector")
        _require_positive(self.centre_frequency_hz, "DuckingProfile.centre_frequency_hz")
        _require_positive(self.q, "DuckingProfile.q")
        _require_positive(self.detector_window_s, "DuckingProfile.detector_window_s")
        _require_non_negative(self.attack_s, "DuckingProfile.attack_s")
        _require_non_negative(self.release_s, "DuckingProfile.release_s")
        require_finite(self.threshold_dbfs, "DuckingProfile.threshold_dbfs")


@dataclass(frozen=True)
class SetTrackDucking:
    """Set the target's ducking slot to an absolute depth driven by the control track; zero requests clearing."""

    target_track_id: TrackId
    control_track_id: TrackId
    depth_db: float

    def __post_init__(self) -> None:
        _require_pair(self.target_track_id, self.control_track_id, "SetTrackDucking")
        _require_non_negative(self.depth_db, "SetTrackDucking.depth_db")

    @property
    def setting(self) -> "DuckingSetting | None":
        """The normalized slot: zero depth clears rather than storing an identity effect."""
        return None if self.depth_db == 0 else DuckingSetting(self.control_track_id, self.depth_db)


@dataclass(frozen=True)
class DuckingSetting:
    """A stored ducking setting: control track and a positive maximum cut in dB."""

    control_track_id: TrackId
    depth_db: float

    def __post_init__(self) -> None:
        require_instance(self.control_track_id, TrackId, "DuckingSetting.control_track_id")
        _require_positive(self.depth_db, "DuckingSetting.depth_db")


@dataclass(frozen=True)
class TrackDuckingState:
    """The single ducking slot of one target track."""

    target_track_id: TrackId
    setting: DuckingSetting

    def __post_init__(self) -> None:
        require_instance(self.setting, DuckingSetting, "TrackDuckingState.setting")
        _require_pair(self.target_track_id, self.setting.control_track_id, "TrackDuckingState")


@dataclass(frozen=True)
class ProjectDuckingState:
    """Ducking slots of one project state: at least one target, each at most once.

    A state without ducking is ``ProjectState.ducking is None``, never an empty ``ProjectDuckingState``.
    """

    project_id: ProjectId
    revision: Revision
    tracks: tuple[TrackDuckingState, ...]

    def __post_init__(self) -> None:
        require_instance(self.project_id, ProjectId, "ProjectDuckingState.project_id")
        require_instance(self.revision, Revision, "ProjectDuckingState.revision")
        require_tuple_of(self.tracks, TrackDuckingState, "ProjectDuckingState.tracks", nonempty=True, distinct=False)
        targets = [track.target_track_id for track in self.tracks]
        if len(set(targets)) != len(targets):
            raise ValueError("ProjectDuckingState.tracks must hold at most one ducking slot per target track")

    @property
    def target_track_ids(self) -> frozenset[TrackId]:
        return frozenset(track.target_track_id for track in self.tracks)

    @property
    def track_ids(self) -> frozenset[TrackId]:
        """Targets and their control tracks."""
        return self.target_track_ids | frozenset(track.setting.control_track_id for track in self.tracks)


@dataclass(frozen=True)
class DuckingDepthBounds:
    """Inclusive configured depth range in dB; non-negative, equal endpoints permit one value, zero means clearing."""

    minimum_db: float
    maximum_db: float

    def __post_init__(self) -> None:
        low = _require_non_negative(self.minimum_db, "DuckingDepthBounds.minimum_db")
        high = require_finite(self.maximum_db, "DuckingDepthBounds.maximum_db")
        if low > high:
            raise ValueError(f"DuckingDepthBounds.minimum_db {low} exceeds maximum_db {high}")

    def contains(self, operation: SetTrackDucking) -> bool:
        """Exact inclusive membership of the requested depth; no repair or minimum step."""
        return self.minimum_db <= operation.depth_db <= self.maximum_db


@dataclass(frozen=True)
class TrackDuckingPermission:
    """The one permitted control-to-target pair, its bound profile and depth range."""

    target_track_id: TrackId
    control_track_id: TrackId
    profile: DuckingProfile
    bounds: DuckingDepthBounds

    def __post_init__(self) -> None:
        _require_pair(self.target_track_id, self.control_track_id, "TrackDuckingPermission")
        require_instance(self.profile, DuckingProfile, "TrackDuckingPermission.profile")
        require_instance(self.bounds, DuckingDepthBounds, "TrackDuckingPermission.bounds")


@dataclass(frozen=True)
class AvailableTrackDucking:
    """One potential ``SetTrackDucking`` target, its control, profile and available depth; not an action."""

    target_track_id: TrackId
    control_track_id: TrackId
    profile: DuckingProfile
    bounds: DuckingDepthBounds

    def __post_init__(self) -> None:
        _require_pair(self.target_track_id, self.control_track_id, "AvailableTrackDucking")
        require_instance(self.profile, DuckingProfile, "AvailableTrackDucking.profile")
        require_instance(self.bounds, DuckingDepthBounds, "AvailableTrackDucking.bounds")


@dataclass(frozen=True)
class ProcessingControlEvidence:
    """Fixed exported-input tap, not current-control audio or a reconstructed native FL link."""

    control_input: AudioArtifact
    observed_revision: Revision
    profile: DuckingProfile
    gate_sha256: str
    envelope_sha256: str
    tap: str = "fixed_input_before_additional_processing"

    def __post_init__(self):
        require_instance(self.control_input, AudioArtifact, "processing control input")
        require_instance(self.observed_revision, Revision, "observed state revision")
        require_instance(self.profile, DuckingProfile, "processing profile")
        if self.control_input.kind is not ArtifactKind.STEM or len(self.control_input.source_track_ids) != 1:
            raise ValueError("processing control is one bound stem")
        if self.tap != "fixed_input_before_additional_processing":
            raise ValueError("unsupported processing control tap")
        for value in (self.gate_sha256, self.envelope_sha256):
            if not isinstance(value, str) or len(value) != 64 or set(value) - set("0123456789abcdef"):
                raise ValueError("processing gate/envelope needs a SHA-256 digest")
