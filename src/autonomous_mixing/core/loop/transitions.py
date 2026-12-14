"""Gain-execution validation and derivation of the candidate project state."""

from collections import Counter
from datetime import datetime

from autonomous_mixing.core.records.actions import (
    Action,
    ExecutionReceipt,
    ExecutionStatus,
    SetTrackGain,
    derive_candidate_checkpoint,
    validate_receipt_against_checkpoint,
)
from autonomous_mixing.core.records.artifacts import ArtifactKind, AudioArtifact
from autonomous_mixing.core.records.ducking import ProjectDuckingState, SetTrackDucking, TrackDuckingState
from autonomous_mixing.core.records.equalization import ProjectEqState, SetTrackBellEq, TrackEqState
from autonomous_mixing.core.records.identifiers import CheckpointId, TrackId
from autonomous_mixing.core.records.invariants import require_instance, require_utc
from autonomous_mixing.core.records.project import (
    ProjectProcessingState,
    ProjectSnapshot,
    ProjectState,
    TrackGainState,
)


def action_target_track(action: Action) -> TrackId:
    """The track whose output an action changes; a ducking control is only read (ADR-074)."""
    operation = action.operation
    return operation.target_track_id if isinstance(operation, SetTrackDucking) else operation.track_id


def validate_gain_execution(previous: ProjectState, receipt: ExecutionReceipt, action: Action) -> None:
    """Check that a CANDIDATE_READY gain execution replaces exactly the artifacts its target affects.

    Requires matching action, receipt and state identities (action ID, project, expected/before
    revision), an explicit gain state and at least one current STEM of exactly the target. The receipt
    must supersede every current artifact whose sources include the target and nothing else, and its
    candidates must replace them one-for-one by kind and contributing-track set (multiplicity kept;
    contributor order is provenance, not summation order). The receipt still declares the IDs
    explicitly; this validates that declaration and infers nothing. It is metadata consistency only:
    it does not show that a processor supports groups or rendered any content correctly.
    """
    require_instance(previous, ProjectState, "previous")
    require_instance(receipt, ExecutionReceipt, "receipt")
    require_instance(action, Action, "action")
    if receipt.status is not ExecutionStatus.CANDIDATE_READY:
        raise ValueError(f"gain execution check requires a CANDIDATE_READY execution, got {receipt.status.name}")
    if receipt.action_id != action.action_id:
        raise ValueError(f"receipt is for action {receipt.action_id}, not {action.action_id}")
    if action.project_id != previous.project_id:
        raise ValueError(f"action targets project {action.project_id}, previous state is {previous.project_id}")
    if action.expected_revision != previous.revision:
        raise ValueError(f"action expects revision {action.expected_revision}, previous state is {previous.revision}")
    # Receipt project, before revision, superseded membership and no candidate-ID reuse.
    validate_receipt_against_checkpoint(receipt, previous.audio)

    target = action_target_track(action)
    if not any(gain.track_id == target for gain in previous.processing.track_gains):
        raise ValueError(f"track {target} has no explicit gain state; no baseline is assumed")
    affected = [artifact for artifact in previous.audio.artifacts if target in artifact.source_track_ids]
    if not any(a.kind is ArtifactKind.STEM and a.source_track_ids == (target,) for a in affected):
        raise ValueError(f"the before state has no current STEM of exactly track {target}")

    affected_ids = {artifact.artifact_id for artifact in affected}
    superseded = set(receipt.superseded_artifact_ids)
    stale = sorted(str(a) for a in affected_ids - superseded)
    if stale:
        raise ValueError(f"receipt does not supersede artifacts depending on track {target}: {', '.join(stale)}")
    unrelated = sorted(str(a) for a in superseded - affected_ids)
    if unrelated:
        raise ValueError(f"receipt supersedes artifacts unrelated to track {target}: {', '.join(unrelated)}")

    def shape(artifact: AudioArtifact) -> tuple[ArtifactKind, frozenset[TrackId]]:
        return artifact.kind, frozenset(artifact.source_track_ids)

    if Counter(map(shape, affected)) != Counter(map(shape, receipt.candidate_artifacts)):
        raise ValueError(
            "candidate artifacts must replace the superseded artifacts one-for-one by kind and contributing tracks"
        )


def derive_candidate_project_state(
    previous: ProjectState,
    receipt: ExecutionReceipt,
    action: Action,
    checkpoint_id: CheckpointId,
    captured_at: datetime,
) -> ProjectState:
    """Assemble the complete candidate state claimed by one track-gain or bell-EQ action.

    First runs ``validate_gain_execution`` and rejects a candidate revision that reuses any locally
    known revision (state, audio members, fixed baselines). The snapshot keeps the previous track
    inventory and order at the receipt's candidate revision and the supplied UTC capture time. Audio
    membership comes from ``derive_candidate_checkpoint``. Processing replaces only the target's
    gain for a gain action, or replaces/clears the single bell slot for an EQ action. All other
    settings and fixed input artifacts are carried over unchanged. No baseline or zero gain is invented. This does not render,
    accept or compute deltas; an executor must later verify the actual outputs.
    """
    require_instance(checkpoint_id, CheckpointId, "checkpoint_id")
    require_utc(captured_at, "captured_at")
    if isinstance(previous, ProjectState) and previous.daw is not None:
        raise ValueError("a DAW-controlled state is derived by core.loop.daw_transitions, never by the offline path")
    validate_gain_execution(previous, receipt, action)
    if receipt.candidate_revision in previous.known_revisions:
        raise ValueError(f"candidate revision {receipt.candidate_revision} reuses a locally known revision")

    audio = derive_candidate_checkpoint(previous.audio, receipt, checkpoint_id)
    revision = audio.revision
    target = action_target_track(action)
    snapshot = ProjectSnapshot(previous.project_id, revision, captured_at, previous.snapshot.tracks)
    gains = tuple(
        TrackGainState(gain.track_id, gain.input_artifact, action.operation.value_db)
        if gain.track_id == target and isinstance(action.operation, SetTrackGain)
        else gain
        for gain in previous.processing.track_gains
    )
    slots = [] if previous.equalization is None else list(previous.equalization.tracks)
    if isinstance(action.operation, SetTrackBellEq):
        new = action.operation.setting
        slots = [
            TrackEqState(t.track_id, new) if t.track_id == target and new is not None else t
            for t in slots
            if t.track_id != target or new is not None
        ]
        if new is not None and not any(t.track_id == target for t in slots):
            slots.append(TrackEqState(target, new))
    eq = ProjectEqState(previous.project_id, revision, tuple(slots)) if slots else None
    # ADR-074: every action carries the ducking slots to the new revision; a ducking action replaces or clears only
    # its target's slot (never silently dropped by a gain or EQ action).
    ducks = [] if previous.ducking is None else list(previous.ducking.tracks)
    if isinstance(action.operation, SetTrackDucking):
        new_duck = action.operation.setting
        ducks = [t for t in ducks if t.target_track_id != target]
        if new_duck is not None:
            ducks.append(TrackDuckingState(target, new_duck))
    ducking = ProjectDuckingState(previous.project_id, revision, tuple(ducks)) if ducks else None
    return ProjectState(
        snapshot,
        ProjectProcessingState(previous.project_id, revision, gains),
        audio,
        equalization=eq,
        ducking=ducking,
    )
