"""Optional public musical assertions. Dataset categories are not processing policies."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from autonomous_mixing.core.records.identifiers import TrackId, VersionRef
from autonomous_mixing.core.records.invariants import (
    require_finite,
    require_instance,
    require_text,
    require_tuple_of,
    require_utc,
)
from autonomous_mixing.core.records.observation import FrequencyRange, TimeRange


class GenreFamily(Enum):
    HOUSE_TECHNO = "house_techno"
    TRAP_PHONK_WAVE = "trap_phonk_wave"
    DRUM_AND_BASS = "drum_and_bass"


class ContextStatus(Enum):
    DECLARED = "declared"
    UNKNOWN = "unknown"
    CONFLICTING = "conflicting"


class ContextKind(Enum):
    GENRE = "genre"
    TEMPO = "tempo"
    SECTION = "section"
    ROLE = "role"
    PRIORITY = "priority"
    INTENT = "intent"
    CONSTRAINT = "constraint"


@dataclass(frozen=True)
class ContextScope:
    track_ids: tuple[TrackId, ...] = ()
    group_label: str | None = None
    time_range: TimeRange | None = None
    frequency_range: FrequencyRange | None = None

    def __post_init__(self):
        require_tuple_of(self.track_ids, TrackId, "context tracks", nonempty=False, distinct=True)
        if self.group_label is not None:
            require_text(self.group_label, "group label")
            if not self.track_ids:
                raise ValueError("a named group needs explicit track members")
        for value, kind in ((self.time_range, TimeRange), (self.frequency_range, FrequencyRange)):
            if value is not None:
                require_instance(value, kind, "context scope")


@dataclass(frozen=True)
class GenreStyle:
    family: GenreFamily
    styles: tuple[str, ...] = ()

    def __post_init__(self):
        require_instance(self.family, GenreFamily, "research genre family")
        require_tuple_of(self.styles, str, "style tags", nonempty=False, distinct=True)
        for tag in self.styles:
            require_text(tag, "style tag")


@dataclass(frozen=True)
class ProjectTempo:
    bpm: float

    def __post_init__(self):
        if require_finite(self.bpm, "actual BPM") <= 0:
            raise ValueError("actual BPM must be positive; no genre-specific range is imposed")


@dataclass(frozen=True)
class SectionLabel:
    label: str

    def __post_init__(self):
        require_text(self.label, "section")


@dataclass(frozen=True)
class MusicalRole:
    role: str

    def __post_init__(self):
        require_text(self.role, "musical role")


@dataclass(frozen=True)
class MusicalPriority:
    goal: str
    relative_to: tuple[TrackId, ...] = ()

    def __post_init__(self):
        if self.goal not in ("lead", "support", "preserve"):
            raise ValueError("priority goal must be lead, support or preserve")
        require_tuple_of(self.relative_to, TrackId, "relative tracks", nonempty=False, distinct=True)


@dataclass(frozen=True)
class ProducerIntent:
    intent_id: str
    description: str

    def __post_init__(self):
        require_text(self.intent_id, "intent ID")
        require_text(self.description, "producer intent")


@dataclass(frozen=True)
class ConstraintLink:
    reference: VersionRef

    def __post_init__(self):
        require_instance(self.reference, VersionRef, "existing constraint reference")


@dataclass(frozen=True)
class MusicalAssertion:
    assertion_id: str
    value: GenreStyle | ProjectTempo | SectionLabel | MusicalRole | MusicalPriority | ProducerIntent | ConstraintLink
    source_id: str
    recorded_at: datetime

    def __post_init__(self):
        for value in (self.assertion_id, self.source_id):
            require_text(value, "assertion identity/source")
        require_utc(self.recorded_at, "assertion time")
        require_instance(
            self.value,
            (GenreStyle, ProjectTempo, SectionLabel, MusicalRole, MusicalPriority, ProducerIntent, ConstraintLink),
            "musical assertion value",
        )


@dataclass(frozen=True)
class ContextFact:
    fact_id: str
    kind: ContextKind
    status: ContextStatus
    scope: ContextScope
    assertions: tuple[MusicalAssertion, ...]

    def __post_init__(self):
        require_text(self.fact_id, "context fact ID")
        require_instance(self.kind, ContextKind, "context kind")
        require_instance(self.status, ContextStatus, "context status")
        require_instance(self.scope, ContextScope, "context scope")
        require_tuple_of(self.assertions, MusicalAssertion, "assertions", nonempty=False, distinct=True)
        count = len(self.assertions)
        if (
            self.status is ContextStatus.DECLARED
            and count != 1
            or self.status is ContextStatus.UNKNOWN
            and count != 0
            or self.status is ContextStatus.CONFLICTING
            and count < 2
        ):
            raise ValueError("declared/unknown/conflicting facts require one/zero/multiple assertions")
        kinds = dict(
            zip(
                ContextKind,
                (GenreStyle, ProjectTempo, SectionLabel, MusicalRole, MusicalPriority, ProducerIntent, ConstraintLink),
                strict=True,
            )
        )
        if any(type(a.value) is not kinds[self.kind] for a in self.assertions):
            raise ValueError("assertion payload does not match the typed context kind")
        if self.kind in (ContextKind.ROLE, ContextKind.PRIORITY) and not self.scope.track_ids:
            raise ValueError("roles and priorities need explicit tracks or group members")
        if self.kind is ContextKind.SECTION and self.scope.time_range is None:
            raise ValueError("section needs an associated time scope")
        if count > 1 and len({a.value for a in self.assertions}) < 2:
            raise ValueError("conflicting assertions must retain different values")


@dataclass(frozen=True)
class StructuredMusicalContext:
    facts: tuple[ContextFact, ...]

    def __post_init__(self):
        require_tuple_of(self.facts, ContextFact, "context facts", nonempty=False, distinct=True)
        ids = [f.fact_id for f in self.facts]
        assertions = [a.assertion_id for f in self.facts for a in f.assertions]
        if len(set(ids)) != len(ids) or len(set(assertions)) != len(assertions):
            raise ValueError("context fact and assertion IDs must be unique")

    def validate_against(self, snapshot):
        for fact in self.facts:
            snapshot.require_known_tracks(fact.scope.track_ids, "typed context scope")
            for assertion in fact.assertions:
                if isinstance(assertion.value, MusicalPriority):
                    snapshot.require_known_tracks(assertion.value.relative_to, "priority relative tracks")

    def role_candidates(self, role, scope=None):
        """Return all declared eligible candidates. Relevant conflicts/unknowns are never tie-broken."""
        found = []
        for fact in self.facts:
            if fact.kind is not ContextKind.ROLE:
                continue
            if fact.scope.time_range is not None and (scope is None or fact.scope.time_range != scope.time_range):
                continue
            if fact.scope.frequency_range is not None and (
                scope is None or fact.scope.frequency_range != scope.frequency_range
            ):
                continue
            relevant = not fact.assertions or any(a.value.role == role for a in fact.assertions)
            if relevant and fact.status is not ContextStatus.DECLARED:
                raise ValueError("requested role has unknown or conflicting declarations")
            if relevant:
                found.extend(t for t in fact.scope.track_ids if scope is None or t in scope.track_ids)
        return tuple(dict.fromkeys(found))
