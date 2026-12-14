"""Project tracks, snapshots, artifact checkpoints, gain processing state, DAW parameter state and composite state.

``DawParameterState`` (ADR-034 Option A; ADR-035) is the explicit DAW parameter state of DAW-controlled tracks. It is
separate from ``TrackGainState`` (fixed-input gain, ADR-019), which the DAW path never writes.
"""

from dataclasses import dataclass
from datetime import datetime

from autonomous_mixing.core.records.artifacts import ArtifactKind, AudioArtifact
from autonomous_mixing.core.records.daw_binding import DawFaderReading, DawTrackBinding
from autonomous_mixing.core.records.ducking import ProjectDuckingState
from autonomous_mixing.core.records.equalization import ProjectEqState
from autonomous_mixing.core.records.identifiers import ArtifactId, CheckpointId, ProjectId, Revision, TrackId
from autonomous_mixing.core.records.invariants import (
    require_finite,
    require_instance,
    require_text,
    require_tuple_of,
    require_utc,
)


@dataclass(frozen=True)
class Track:
    """A track with stable identity. Musical roles are declared in MusicalContext, never derived from the name."""

    track_id: TrackId
    name: str

    def __post_init__(self) -> None:
        require_instance(self.track_id, TrackId, "Track.track_id")
        require_text(self.name, "Track.name")


@dataclass(frozen=True)
class ProjectSnapshot:
    project_id: ProjectId
    revision: Revision
    captured_at: datetime
    tracks: tuple[Track, ...]

    def __post_init__(self) -> None:
        require_instance(self.project_id, ProjectId, "ProjectSnapshot.project_id")
        require_instance(self.revision, Revision, "ProjectSnapshot.revision")
        require_utc(self.captured_at, "ProjectSnapshot.captured_at")
        require_tuple_of(self.tracks, Track, "ProjectSnapshot.tracks", nonempty=True, distinct=False)
        ids = [track.track_id for track in self.tracks]
        if len(set(ids)) != len(ids):
            raise ValueError("ProjectSnapshot.tracks must have unique track IDs")

    @property
    def track_ids(self) -> frozenset[TrackId]:
        return frozenset(track.track_id for track in self.tracks)

    def require_known_tracks(self, track_ids: tuple[TrackId, ...] | frozenset[TrackId], field: str) -> None:
        unknown = sorted(str(t) for t in set(track_ids) - self.track_ids)
        if unknown:
            raise ValueError(f"{field} references tracks not in project {self.project_id}: {', '.join(unknown)}")


def _require_unique_artifacts(artifacts: tuple[AudioArtifact, ...], field: str, *, nonempty: bool) -> None:
    require_tuple_of(artifacts, AudioArtifact, field, nonempty=nonempty, distinct=False)
    ids = [artifact.artifact_id for artifact in artifacts]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{field} must have unique artifact IDs")


@dataclass(frozen=True)
class ArtifactCheckpoint:
    """Artifact membership of one project state (stems, groups and/or mixes).

    ``revision`` identifies the represented project state. Member artifacts keep their own
    production revisions, which may be earlier than the state revision. A checkpoint may
    describe a candidate or an accepted state; its existence alone does not establish
    acceptance. Complete project coverage is not required, and one artifact per track is not
    assumed.
    """

    checkpoint_id: CheckpointId
    project_id: ProjectId
    revision: Revision
    artifacts: tuple[AudioArtifact, ...]

    def __post_init__(self) -> None:
        require_instance(self.checkpoint_id, CheckpointId, "ArtifactCheckpoint.checkpoint_id")
        require_instance(self.project_id, ProjectId, "ArtifactCheckpoint.project_id")
        require_instance(self.revision, Revision, "ArtifactCheckpoint.revision")
        _require_unique_artifacts(self.artifacts, "ArtifactCheckpoint.artifacts", nonempty=True)
        for artifact in self.artifacts:
            if artifact.project_id != self.project_id:
                raise ValueError(
                    f"checkpoint artifact {artifact.artifact_id} belongs to project {artifact.project_id}, "
                    f"not {self.project_id}"
                )

    @property
    def artifact_ids(self) -> frozenset[ArtifactId]:
        return frozenset(artifact.artifact_id for artifact in self.artifacts)

    @property
    def known_revisions(self) -> frozenset[Revision]:
        """Revisions visible in this membership: the state revision and every member's production revision.

        Local collision detection only; it knows nothing about fixed baselines or unseen history.
        """
        return frozenset({self.revision, *(artifact.revision for artifact in self.artifacts)})

    def artifact_for(self, artifact_id: ArtifactId) -> AudioArtifact | None:
        """Return the recorded member with this ID, or ``None`` if it is not a member."""
        for artifact in self.artifacts:
            if artifact.artifact_id == artifact_id:
                return artifact
        return None

    def validate_against(self, snapshot: ProjectSnapshot) -> None:
        """Require the represented state to be the snapshot's project state and known tracks only."""
        if self.project_id != snapshot.project_id:
            raise ValueError(f"checkpoint project {self.project_id} does not match snapshot {snapshot.project_id}")
        if self.revision != snapshot.revision:
            raise ValueError(f"checkpoint state revision {self.revision} does not match snapshot {snapshot.revision}")
        for artifact in self.artifacts:
            snapshot.require_known_tracks(artifact.source_track_ids, f"checkpoint artifact {artifact.artifact_id}")


@dataclass(frozen=True)
class TrackGainState:
    """Absolute additional gain (dB) for one track relative to its fixed input stem. No default or bounds."""

    track_id: TrackId
    input_artifact: AudioArtifact
    gain_db: float

    def __post_init__(self) -> None:
        require_instance(self.track_id, TrackId, "TrackGainState.track_id")
        require_instance(self.input_artifact, AudioArtifact, "TrackGainState.input_artifact")
        require_finite(self.gain_db, "TrackGainState.gain_db")
        if self.input_artifact.kind is not ArtifactKind.STEM:
            raise ValueError(f"fixed input {self.input_artifact.artifact_id} must be a STEM artifact")
        if self.input_artifact.source_track_ids != (self.track_id,):
            raise ValueError(
                f"fixed input {self.input_artifact.artifact_id} must be a stem of exactly track {self.track_id}"
            )


@dataclass(frozen=True)
class ProjectProcessingState:
    """Gain settings of one project state. Coverage may be partial or empty; absent tracks are unrepresented."""

    project_id: ProjectId
    revision: Revision
    track_gains: tuple[TrackGainState, ...]

    def __post_init__(self) -> None:
        require_instance(self.project_id, ProjectId, "ProjectProcessingState.project_id")
        require_instance(self.revision, Revision, "ProjectProcessingState.revision")
        require_tuple_of(
            self.track_gains, TrackGainState, "ProjectProcessingState.track_gains", nonempty=False, distinct=False
        )
        tracks = [gain.track_id for gain in self.track_gains]
        if len(set(tracks)) != len(tracks):
            raise ValueError("ProjectProcessingState.track_gains must have unique track IDs")
        inputs: dict[ArtifactId, AudioArtifact] = {}
        for gain in self.track_gains:
            artifact = gain.input_artifact
            if artifact.project_id != self.project_id:
                raise ValueError(
                    f"fixed input {artifact.artifact_id} belongs to project {artifact.project_id}, not {self.project_id}"
                )
            recorded = inputs.setdefault(artifact.artifact_id, artifact)
            if recorded != artifact:
                raise ValueError(f"fixed input {artifact.artifact_id} is described with conflicting metadata")

    def validate_against(self, snapshot: ProjectSnapshot) -> None:
        """Require the snapshot's project and state revision and known tracks; no file or capability checks."""
        if self.project_id != snapshot.project_id:
            raise ValueError(f"processing project {self.project_id} does not match snapshot {snapshot.project_id}")
        if self.revision != snapshot.revision:
            raise ValueError(f"processing state revision {self.revision} does not match snapshot {snapshot.revision}")
        snapshot.require_known_tracks(tuple(gain.track_id for gain in self.track_gains), "ProjectProcessingState")


@dataclass(frozen=True)
class DawTrackParameter:
    """Selected application gain and confirmed fader readings of one DAW-controlled track.

    Not a ``TrackGainState``: there is no fixed input and no processing claim. ``confirmed_fader`` is the last
    confirmed reading of the bound insert (a parameter reading, never audio evidence); ``selected_gain_db`` is the
    application coordinate it represents under the binding's baseline mapping.
    """

    binding: DawTrackBinding
    selected_gain_db: float
    confirmed_fader: DawFaderReading

    def __post_init__(self) -> None:
        require_instance(self.binding, DawTrackBinding, "DawTrackParameter.binding")
        require_finite(self.selected_gain_db, "DawTrackParameter.selected_gain_db")
        require_instance(self.confirmed_fader, DawFaderReading, "DawTrackParameter.confirmed_fader")

    @property
    def track_id(self) -> TrackId:
        return self.binding.track_id


@dataclass(frozen=True)
class DawParameterState:
    """DAW parameter state of one project state: one entry per DAW-controlled track, each with its complete binding."""

    project_id: ProjectId
    revision: Revision
    tracks: tuple[DawTrackParameter, ...]

    def __post_init__(self) -> None:
        require_instance(self.project_id, ProjectId, "DawParameterState.project_id")
        require_instance(self.revision, Revision, "DawParameterState.revision")
        require_tuple_of(self.tracks, DawTrackParameter, "DawParameterState.tracks", nonempty=True, distinct=False)
        ids = [track.track_id for track in self.tracks]
        if len(set(ids)) != len(ids):
            raise ValueError("DawParameterState.tracks must name each track once")
        for track in self.tracks:
            if track.binding.project_id != self.project_id:
                raise ValueError(f"DAW binding of track {track.track_id} belongs to another project")

    def track(self, track_id: TrackId) -> DawTrackParameter | None:
        return next((track for track in self.tracks if track.track_id == track_id), None)

    def validate_against(self, snapshot: ProjectSnapshot) -> None:
        if (self.project_id, self.revision) != (snapshot.project_id, snapshot.revision):
            raise ValueError("DAW parameter state does not match the snapshot's project and revision")
        snapshot.require_known_tracks(tuple(track.track_id for track in self.tracks), "DAW parameter state")


@dataclass(frozen=True)
class ProjectState:
    """One consistent project state; it may describe a candidate or an accepted state.

    Snapshot, processing and audio must share the project and state revision. Fixed input artifacts
    need not be current audio members (a superseded baseline must stay available to later
    execution); where an input ID is also an audio member, its metadata must match exactly.
    Constructing a state does not accept it, and structural consistency is not proof that rendered
    files reflect the parameter state. Availability, retention and integrity of artifacts are later
    adapter responsibilities.
    """

    snapshot: ProjectSnapshot
    processing: ProjectProcessingState
    audio: ArtifactCheckpoint
    # ADR-035: a trailing optional field, so every offline state and constructor stays exactly as before.
    daw: DawParameterState | None = None
    # Bounded-EQ plan E2b (ADR-061 allowlist): offline bell-EQ slots; None is no EQ on any track. A DAW-controlled
    # state never carries EQ (native EQ is E4). Offline execution preserves these slots (E2c).
    equalization: ProjectEqState | None = None
    # ADR-074 (Proposed): offline Kick-controlled ducking slots; None is no ducking. Trailing optional, allowlisted in
    # the record codec, so every existing state keeps its bytes. A DAW-controlled state never carries ducking.
    ducking: ProjectDuckingState | None = None

    def __post_init__(self) -> None:
        require_instance(self.snapshot, ProjectSnapshot, "ProjectState.snapshot")
        require_instance(self.processing, ProjectProcessingState, "ProjectState.processing")
        require_instance(self.audio, ArtifactCheckpoint, "ProjectState.audio")
        self.processing.validate_against(self.snapshot)
        self.audio.validate_against(self.snapshot)
        if self.daw is not None:
            require_instance(self.daw, DawParameterState, "ProjectState.daw")
            self.daw.validate_against(self.snapshot)
        if self.equalization is not None:
            self._validate_equalization(self.equalization)
        if self.ducking is not None:
            self._validate_ducking(self.ducking)
        for gain in self.processing.track_gains:
            member = self.audio.artifact_for(gain.input_artifact.artifact_id)
            if member is not None and member != gain.input_artifact:
                raise ValueError(
                    f"fixed input {gain.input_artifact.artifact_id} differs from the audio member with the same ID"
                )

    def _validate_equalization(self, equalization: ProjectEqState) -> None:
        require_instance(equalization, ProjectEqState, "ProjectState.equalization")
        if self.daw is not None:
            raise ValueError("a DAW-controlled state cannot carry offline EQ state (native DAW EQ is not supported)")
        if (equalization.project_id, equalization.revision) != (self.snapshot.project_id, self.snapshot.revision):
            raise ValueError("EQ state does not match the snapshot's project and revision")
        self.snapshot.require_known_tracks(equalization.track_ids, "ProjectState.equalization")
        gained = {gain.track_id for gain in self.processing.track_gains}
        missing = sorted(str(t) for t in equalization.track_ids - gained)
        if missing:
            raise ValueError(f"EQ tracks need an explicit gain state (their fixed input): {', '.join(missing)}")

    def _validate_ducking(self, ducking: ProjectDuckingState) -> None:
        require_instance(ducking, ProjectDuckingState, "ProjectState.ducking")
        if self.daw is not None:
            raise ValueError("a DAW-controlled state cannot carry offline ducking state")
        if (ducking.project_id, ducking.revision) != (self.snapshot.project_id, self.snapshot.revision):
            raise ValueError("ducking state does not match the snapshot's project and revision")
        self.snapshot.require_known_tracks(ducking.track_ids, "ProjectState.ducking")
        gained = {gain.track_id for gain in self.processing.track_gains}
        missing = sorted(str(t) for t in ducking.track_ids - gained)
        if missing:
            raise ValueError(
                f"ducking targets and controls need an explicit gain state (their fixed input): {', '.join(missing)}"
            )

    @property
    def project_id(self) -> ProjectId:
        return self.snapshot.project_id

    @property
    def revision(self) -> Revision:
        return self.snapshot.revision

    @property
    def known_revisions(self) -> frozenset[Revision]:
        """Locally known revisions: the state revision, audio members' and fixed baselines' production revisions.

        A new candidate state must not reuse any of these. Local collision detection only: global
        uniqueness and revisions of unseen history need identity allocation and a ledger.
        """
        baselines = (gain.input_artifact.revision for gain in self.processing.track_gains)
        return self.audio.known_revisions | frozenset(baselines)
