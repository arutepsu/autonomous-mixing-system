"""Public typed context and controller-owned assessment schema; no musical policy or I/O."""

from dataclasses import fields
from enum import Enum

from autonomous_mixing.core.records.controller_assessment import (
    ActionBasis,
    AssessmentStatus,
    ControllerAssessment,
    ControllerAssessmentSet,
)
from autonomous_mixing.core.records.diagnosis import ProblemFamily
from autonomous_mixing.core.records.identifiers import ObservationId, TrackId
from autonomous_mixing.core.records.observation import AnalysisScope, FrequencyRange, TimeRange


def public_context(context, track_alias):
    if context.structured is None:
        return {"status": "not_supplied", "facts": []}

    def value(v):
        if isinstance(v, Enum):
            return v.value
        if isinstance(v, TrackId):
            return track_alias(v)
        if isinstance(v, tuple):
            return [value(x) for x in v]
        if hasattr(v, "__dataclass_fields__"):
            return {f.name: value(getattr(v, f.name)) for f in fields(v)}
        return v

    facts = []
    for i, fact in enumerate(context.structured.facts):
        scope = fact.scope
        facts.append(
            {
                "id": f"ctx-{i + 1:04d}",
                "kind": fact.kind.value,
                "status": fact.status.value,
                "scope": {
                    "tracks": [track_alias(t) for t in scope.track_ids],
                    "group_label": scope.group_label,
                    "time_range": value(scope.time_range),
                    "frequency_range": value(scope.frequency_range),
                },
                "assertions": [
                    {
                        "value": value(a.value),
                        "provenance": "explicitly_declared",
                        "recorded_at": a.recorded_at.isoformat(),
                    }
                    for a in fact.assertions
                ],
            }
        )
    return {"status": "supplied", "facts": facts}


def assessment_schema(document):
    tracks = [t["alias"] for t in document["tracks"]]
    observations = [o["alias"] for o in document["observations"] if o["current"]]
    facts = [f["id"] for f in document["musical_context"]["facts"]]

    def refs(values):
        return (
            {"type": "array", "items": {"type": "string", "enum": values}, "uniqueItems": True}
            if values
            else {"type": "array", "items": {"type": "string"}, "maxItems": 0}
        )

    text = {"type": "string", "minLength": 1}
    item = {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "id",
            "family",
            "tracks",
            "time_range",
            "frequency_range",
            "status",
            "evidence_refs",
            "context_refs",
            "interpretation",
            "uncertainty",
        ],
        "properties": {
            "id": text,
            "family": {"type": "string", "enum": [p.value for p in ProblemFamily]},
            "tracks": {**refs(tracks), "minItems": 1},
            "time_range": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
            "frequency_range": {
                "anyOf": [
                    {"type": "null"},
                    {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
                ]
            },
            "status": {"type": "string", "enum": [s.value for s in AssessmentStatus]},
            "evidence_refs": refs(observations),
            "context_refs": refs(facts),
            "interpretation": text,
            "uncertainty": text,
        },
    }
    return {
        "assessments": {"type": "array", "items": item},
        "action_basis": {"type": "string", "enum": [b.value for b in ActionBasis]},
        "addressed_assessments": {"type": "array", "items": text, "uniqueItems": True},
        "assessment_explanation": text,
    }


def parse_assessments(document, situation, packet, track_ref, observation_ref):
    """Strict shape and references; interpretations remain controller claims, not validated diagnoses."""
    if type(document["assessments"]) is not list:
        raise ValueError("assessments must be an array")
    context = situation.context
    facts = (
        {}
        if context.structured is None
        else {f"ctx-{i + 1:04d}": f.fact_id for i, f in enumerate(context.structured.facts)}
    )

    def texts(v):
        if type(v) is not list or any(type(x) is not str or not x.strip() for x in v) or len(set(v)) != len(v):
            raise ValueError("assessment references must be distinct strings")
        return v

    def span(v, kind):
        if type(v) is not list or len(v) != 2 or any(type(x) not in (int, float) for x in v):
            raise ValueError("assessment scope must be two numeric values")
        return kind(*v)

    entries = []
    expected = set(assessment_schema(packet)["assessments"]["items"]["required"])
    for item in document["assessments"]:
        if type(item) is not dict or set(item) != expected:
            raise ValueError("controller assessment fields differ")
        for field in ("id", "interpretation", "uncertainty"):
            if type(item[field]) is not str:
                raise ValueError("assessment text must be a string")
        try:
            entries.append(
                ControllerAssessment(
                    item["id"],
                    ProblemFamily(item["family"]),
                    AnalysisScope(
                        tuple(TrackId(track_ref(t)) for t in texts(item["tracks"])),
                        span(item["time_range"], TimeRange),
                        None if item["frequency_range"] is None else span(item["frequency_range"], FrequencyRange),
                    ),
                    AssessmentStatus(item["status"]),
                    tuple(ObservationId(observation_ref(o)) for o in texts(item["evidence_refs"])),
                    tuple(facts[f] for f in texts(item["context_refs"])),
                    item["interpretation"],
                    item["uncertainty"],
                )
            )
        except (KeyError, TypeError, OverflowError) as error:
            raise ValueError("unknown or malformed assessment reference") from error
    return ControllerAssessmentSet(
        situation.state.project_id,
        situation.state.revision,
        context.context_id,
        context.version,
        tuple(entries),
        ActionBasis(document["action_basis"]),
        tuple(texts(document["addressed_assessments"])),
        document["assessment_explanation"],
    )
