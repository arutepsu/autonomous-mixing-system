"""Declared renderer support and the derived view of available actions (attempt contract, sections 11 and 28).

These lower-level records import no admission, decision or run records, so a later ``Situation`` can carry
the view without a records cycle. A view describes declared available actions only: it is not a diagnosed
problem, a justified proposal, execution permission or proof that rendering is safe.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.ducking import AvailableTrackDucking, DuckingDepthBounds
from autonomous_mixing.core.records.equalization import AvailableTrackEq, BellEqBounds
from autonomous_mixing.core.records.identifiers import ContextId, ProjectId, Revision, TrackId, VersionRef
from autonomous_mixing.core.records.invariants import require_finite, require_instance, require_text, require_tuple_of
from autonomous_mixing.core.records.observation import AnalysisScope


@dataclass(frozen=True)
class GainBounds:
    """Inclusive absolute additional gain range in dB; equal endpoints permit one exact setting.

    Values are kept exactly as supplied. No default or scientifically motivated range is implied.
    """

    minimum_db: float
    maximum_db: float

    def __post_init__(self) -> None:
        minimum = require_finite(self.minimum_db, "GainBounds.minimum_db")
        maximum = require_finite(self.maximum_db, "GainBounds.maximum_db")
        if minimum > maximum:
            raise ValueError(f"GainBounds.minimum_db {minimum} exceeds maximum_db {maximum}")


@dataclass(frozen=True)
class RendererCapabilities:
    """Explicit, versioned description of what a configured renderer supports.

    ``gain_bounds`` of ``None`` declares no gain support. Declared bounds describe parameter support; they
    do not guarantee that every signal renders without overflow or that resources are ready. Nothing here
    inspects or binds an actual renderer implementation.
    """

    reference: VersionRef
    gain_bounds: GainBounds | None
    # Bounded-EQ plan E2b (ADR-061 allowlist): None declares no bell-EQ support.
    bell_eq: BellEqBounds | None = None
    # ADR-074 (Proposed): None declares no ducking support; otherwise the supported depth range.
    ducking: DuckingDepthBounds | None = None

    def __post_init__(self) -> None:
        require_instance(self.reference, VersionRef, "RendererCapabilities.reference")
        if self.ducking is not None:
            require_instance(self.ducking, DuckingDepthBounds, "RendererCapabilities.ducking")
        if self.gain_bounds is not None:
            require_instance(self.gain_bounds, GainBounds, "RendererCapabilities.gain_bounds")
        if self.bell_eq is not None:
            require_instance(self.bell_eq, BellEqBounds, "RendererCapabilities.bell_eq")


@dataclass(frozen=True)
class AvailableTrackGain:
    """One potential ``SetTrackGain`` target and its available range; not an action with an identity."""

    track_id: TrackId
    bounds: GainBounds

    def __post_init__(self) -> None:
        require_instance(self.track_id, TrackId, "AvailableTrackGain.track_id")
        require_instance(self.bounds, GainBounds, "AvailableTrackGain.bounds")


@dataclass(frozen=True)
class ActionCapabilityView:
    """Actions declared available for one project revision, context version, policy, renderer and scope.

    Advertised tracks are unique and within ``scope``; an empty tuple means no gain action is available,
    not that the mix has no problem or that No Change is justified. The constructor does not check policy
    truth, protections, the actual renderer or snapshot membership; admission and dispatch still enforce
    the authoritative rules.
    """

    project_id: ProjectId
    revision: Revision
    context_id: ContextId
    context_version: str
    policy_reference: VersionRef
    renderer_reference: VersionRef
    scope: AnalysisScope
    gain_actions: tuple[AvailableTrackGain, ...]
    # Bounded-EQ plan E2b (ADR-061 allowlist): advertised bell-EQ targets, derived from permission and renderer intersections.
    eq_actions: tuple[AvailableTrackEq, ...] = ()
    # ADR-074 (Proposed): advertised ducking targets with their bound control, profile and intersected depth range.
    ducking_actions: tuple[AvailableTrackDucking, ...] = ()

    def __post_init__(self) -> None:
        require_instance(self.project_id, ProjectId, "ActionCapabilityView.project_id")
        require_instance(self.revision, Revision, "ActionCapabilityView.revision")
        require_instance(self.context_id, ContextId, "ActionCapabilityView.context_id")
        require_text(self.context_version, "ActionCapabilityView.context_version")
        require_instance(self.policy_reference, VersionRef, "ActionCapabilityView.policy_reference")
        require_instance(self.renderer_reference, VersionRef, "ActionCapabilityView.renderer_reference")
        require_instance(self.scope, AnalysisScope, "ActionCapabilityView.scope")
        require_tuple_of(
            self.gain_actions, AvailableTrackGain, "ActionCapabilityView.gain_actions", nonempty=False, distinct=False
        )
        tracks = [action.track_id for action in self.gain_actions]
        if len(set(tracks)) != len(tracks):
            raise ValueError("ActionCapabilityView.gain_actions must have at most one entry per track")
        outside = [str(t) for t in tracks if t not in self.scope.track_ids]
        if outside:
            raise ValueError(f"ActionCapabilityView.gain_actions names tracks outside its scope: {', '.join(outside)}")
        require_tuple_of(
            self.eq_actions, AvailableTrackEq, "ActionCapabilityView.eq_actions", nonempty=False, distinct=False
        )
        eq_tracks = [action.track_id for action in self.eq_actions]
        if len(set(eq_tracks)) != len(eq_tracks):
            raise ValueError("ActionCapabilityView.eq_actions must have at most one entry per track")
        eq_outside = [str(t) for t in eq_tracks if t not in self.scope.track_ids]
        if eq_outside:
            raise ValueError(f"ActionCapabilityView.eq_actions names tracks outside its scope: {', '.join(eq_outside)}")
        require_tuple_of(
            self.ducking_actions,
            AvailableTrackDucking,
            "ActionCapabilityView.ducking_actions",
            nonempty=False,
            distinct=False,
        )
        targets = [action.target_track_id for action in self.ducking_actions]
        if len(set(targets)) != len(targets):
            raise ValueError("ActionCapabilityView.ducking_actions must have at most one entry per target")
        targets_outside = [str(t) for t in targets if t not in self.scope.track_ids]
        if targets_outside:
            raise ValueError(
                f"ActionCapabilityView.ducking_actions names targets outside its scope: {', '.join(targets_outside)}"
            )
