"""Strict structured-response parsing: recorded public response -> ``DecisionResponse`` (R3 Task 3; plan section 4).

Version 3 (ADR-046, Proposed) adds ``propose_objective_action``: one ``addressed_objective`` (a single condition alias of
an approved objective, never a list), an action and ``evidence_refs``; it is offered only when the packet lists an
eligible objective, and the strict validator with the run's approvals decides whether the alias names one.

Version 2 (ADR-045, Proposed): the reference fields are named ``addressed_problem_candidates`` and ``evidence_refs``;
``response_schema_for`` restricts the provider-side schema of one call to that packet's exact aliases (string enums,
never empty) and omits ``propose_action`` when the packet states it is unavailable. That restriction only assists the
provider. Contextual shape: when the packet has no current observation, ``evidence_refs`` is not part of any variant;
the parser then requires its absence and builds an empty evidence tuple (an explicit shape, not repair). Otherwise
``evidence_refs`` is required. This parser stays the authority and is otherwise exactly as strict as before. It refuses requests recorded
under another response-schema version (a wiring error): stored v1 exchanges are never reinterpreted or revalidated.
Every invalid response message names a first-failure category (``invalid decision response [category]: ...``).

Input is the ``RecordedDecisionResponse`` (already persisted public bytes), never an SDK object. Order:

1. Wiring (``ValueError``, a programming error), before any interpretation: the response must belong to ``request``
   (same call, exchange ID and full request fingerprint, which is distinct from the packet-data hash), and the
   request's packet must be exactly the re-projection of ``situation`` (payload contents and local binding, including
   withheld text), so changed criteria, measurements or other inputs behind unchanged IDs are refused. Review fix
   2026-11-22: only identifiers and the call were checked first.
2. Envelope: ``REFUSED`` -> non-retryable ``UNAVAILABLE`` (a provider refusal, never a model abstention);
   ``NOT_RECEIVED`` -> non-retryable ``UNAVAILABLE`` (the transport adapter classifies retries); ``INCOMPLETE`` ->
   ``INVALID_RESPONSE``.
3. Bounded strict text: at most ``max_response_bytes``, strict UTF-8, exactly one JSON object with no surrounding
   whitespace, prose, fence or trailing data; duplicate keys and NaN/Infinity refused; nesting beyond the decoder's
   depth limit and integer literals beyond the interpreter's digit limit are invalid (review fix 2026-11-22), with no
   global limit raised.
4. Schema ``autonomous_mixing.decision_response@3`` (``RESPONSE_JSON_SCHEMA``): exact keys per variant
   (``propose_action``, ``no_change``, ``abstain``), typed values, finite numbers (booleans are not numbers), exactly
   one ``set_track_gain`` action. The model cannot supply identities, bindings, policy, criteria or budgets.
5. Aliases: the target must be a track alias, candidates candidate aliases, evidence **current** observation aliases;
   unknown, duplicated, wrong-kind and historical references are refused. No fuzzy matching.
6. Local construction: ``DecisionId`` then (for a proposal) ``ActionId`` from ``identities``; project, revision,
   context and controller from ``situation``. Core record errors and ``validate_decision_response`` failures are
   ``INVALID_RESPONSE``.

Every invalid response is ``PortFailure(INVALID_RESPONSE, retryable=False)``. No repair, clamping, substitution or
invented evidence. A valid proposal is a proposal only: evidence sufficiency, protection, bounds and runtime permission
are decided by the existing gate, admission and capability checks, which this module does not import.
"""

import json
import math
from dataclasses import dataclass, replace

from autonomous_mixing.adapters.decision_agent.contextual import assessment_schema, parse_assessments
from autonomous_mixing.adapters.decision_agent.dynamics import DYNAMICS_PACKET, DYNAMICS_RESPONSE
from autonomous_mixing.adapters.decision_agent.equalization import (
    CONTEXT_PACKET,
    CONTEXT_RESPONSE,
    MIXED_PACKET,
    MIXED_RESPONSE,
    PROBLEM_PACKET,
    PROBLEM_RESPONSE,
)
from autonomous_mixing.adapters.decision_agent.request import project_decision_input
from autonomous_mixing.core.ports.coordinator_runtime import IdentitySource
from autonomous_mixing.core.ports.decision import validate_decision_response
from autonomous_mixing.core.records.actions import Action, SetTrackGain
from autonomous_mixing.core.records.decision import (
    Abstain,
    AbstentionReason,
    ActionJustification,
    Decision,
    DecisionResponse,
    NoChange,
    ProposeAction,
    ProposeExploratoryAction,
    ProposeObjectiveAction,
    ProposeVerificationAction,
    Situation,
)
from autonomous_mixing.core.records.decision_exchange import (
    AliasKind,
    DecisionExchangeRequest,
    DecisionPacket,
    DecisionPacketBinding,
    RecordedDecisionResponse,
    ResponseEnvelope,
    canonical_json,
)
from autonomous_mixing.core.records.ducking import SetTrackDucking
from autonomous_mixing.core.records.equalization import SetTrackBellEq
from autonomous_mixing.core.records.identifiers import (
    ActionId,
    ConditionId,
    DecisionId,
    ObservationId,
    ProblemCandidateId,
    TrackId,
    VersionRef,
)
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.masking_diagnosis import EXPERIMENTAL_HYPOTHESIS_METHOD_NAME
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, PortResult, Success

RESPONSE_SCHEMA = VersionRef("autonomous_mixing.decision_response", "4")
EQ_RESPONSE_SCHEMA = VersionRef("autonomous_mixing.decision_response", "5")
_TEXT = {"type": "string", "minLength": 1}
_TEXTS = {"type": "array", "items": _TEXT}
_REFERENCE_RULE = "Each item is exactly one alias copied unchanged from the packet, with no label, value or commentary."
_EVIDENCE = f"Current observation aliases (obs-...) cited as evidence. {_REFERENCE_RULE}"
_CANDIDATES = (
    "Aliases (cand-...) of supplied diagnosis problem_candidates this action addresses; never actions or "
    f"alternatives. {_REFERENCE_RULE}"
)
_TRACK = "The alias (trk-...) of one track with an advertised set_track_gain control, copied unchanged."
_OBJECTIVE = (
    "The condition alias (cond-...) of exactly one eligible approved objective, copied unchanged; a single string, "
    "never a list. An objective-driven engineering action, not a diagnosed problem or a masking correction."
)


def _references(aliases: tuple[str, ...] | None, description: str, *, nonempty: bool = False) -> dict:
    """An alias array: ``None`` means unrestricted (the family schema). An empty alias set is never represented: the
    caller omits the field (evidence) or the whole variant (candidates, tracks), so no enum is ever empty."""
    if aliases is None:
        items = _TEXT
    elif aliases:
        items = {"type": "string", "enum": list(aliases)}
    else:
        raise ValueError("an empty alias set has no reference field; omit the field or the variant instead")
    return {"type": "array", "items": items, "description": description, **({"minItems": 1} if nonempty else {})}


def _proposal_variant(evidence, candidates, tracks) -> dict:
    track = {"type": "string", "description": _TRACK}
    if tracks is not None:
        track["enum"] = list(tracks)
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "type",
            "action",
            "addressed_problem_candidates",
            "evidence_refs",
            "expected_effect",
            "rationale",
            "justification",
        ],  # fmt: skip
        "properties": {
            "type": {"const": "propose_action"},
            "action": {
                "type": "object",
                "additionalProperties": False,
                "required": ["operation", "track", "gain_db"],
                "properties": {
                    "operation": {"const": "set_track_gain"},
                    "track": track,
                    "gain_db": {"type": "number", "description": "Absolute application gain in dB."},
                },
            },
            "addressed_problem_candidates": _references(candidates, _CANDIDATES, nonempty=True),
            "evidence_refs": _references(evidence, _EVIDENCE, nonempty=True),
            "expected_effect": _TEXT,
            "rationale": _TEXT,
            "justification": {
                "type": "object",
                "additionalProperties": False,
                "required": ["reasoning", "uncertainty", "assumptions", "limitations"],
                "properties": {
                    "reasoning": _TEXT,
                    "uncertainty": _TEXT,
                    "assumptions": _TEXTS,
                    "limitations": _TEXTS,
                },  # fmt: skip
            },
        },
    }


def _objective_variant(evidence, objectives, tracks) -> dict:
    track = {"type": "string", "description": _TRACK}
    addressed = {"type": "string", "description": _OBJECTIVE}
    if tracks is not None:
        track["enum"] = list(tracks)
    if objectives is not None:
        addressed["enum"] = list(objectives)
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "type",
            "action",
            "addressed_objective",
            "evidence_refs",
            "expected_effect",
            "rationale",
            "justification",
        ],  # fmt: skip
        "properties": {
            "type": {"const": "propose_objective_action"},
            "action": {
                "type": "object",
                "additionalProperties": False,
                "required": ["operation", "track", "gain_db"],
                "properties": {
                    "operation": {"const": "set_track_gain"},
                    "track": track,
                    "gain_db": {"type": "number", "description": "Absolute application gain in dB."},
                },
            },
            "addressed_objective": addressed,
            "evidence_refs": _references(evidence, _EVIDENCE, nonempty=True),
            "expected_effect": _TEXT,
            "rationale": _TEXT,
            "justification": {
                "type": "object",
                "additionalProperties": False,
                "required": ["reasoning", "uncertainty", "assumptions", "limitations"],
                "properties": {
                    "reasoning": _TEXT,
                    "uncertainty": _TEXT,
                    "assumptions": _TEXTS,
                    "limitations": _TEXTS,
                },  # fmt: skip
            },
        },
    }


def _exploratory_variant(evidence, tracks) -> dict:
    """The objective variant's shape without an addressed objective (ADR-052)."""
    variant = _objective_variant(evidence, None, tracks)
    variant["properties"]["type"] = {"const": "propose_exploratory_action"}
    del variant["properties"]["addressed_objective"]
    variant["required"].remove("addressed_objective")
    return variant


def _schema_document(evidence, candidates, tracks, *, proposal: bool, objective=None, exploratory=False) -> dict:
    """``objective`` is ``(eligible objective aliases, their tracks)``, ``"family"`` for the unrestricted family
    schema, or None when an objective-driven proposal is unavailable."""
    omit_evidence = evidence == ()  # no current observation: evidence_refs is not part of this call's shape
    evidence = None if omit_evidence else evidence
    no_change = {
        "type": "object",
        "additionalProperties": False,
        "required": ["type", "rationale", "evidence_refs", "explanation"],
        "properties": {
            "type": {"const": "no_change"},
            "rationale": _TEXT,
            "evidence_refs": _references(evidence, _EVIDENCE),
            "explanation": _TEXT,
        },  # fmt: skip
    }
    abstain = {
        "type": "object",
        "additionalProperties": False,
        "required": ["type", "rationale", "evidence_refs", "reason", "requested_context"],
        "properties": {
            "type": {"const": "abstain"},
            "rationale": _TEXT,
            "evidence_refs": _references(evidence, _EVIDENCE),
            "reason": {"enum": [r.value for r in AbstentionReason]},
            "requested_context": _TEXTS,
        },  # fmt: skip
    }
    variants = [*([_proposal_variant(evidence, candidates, tracks)] if proposal else [])]
    if objective == "family":
        variants.append(_objective_variant(evidence, None, None))
    elif objective is not None:
        variants.append(_objective_variant(evidence, *objective))
    if exploratory:
        variants.append(_exploratory_variant(evidence, tracks))
    variants += [no_change, abstain]
    if omit_evidence:
        for variant in variants:
            del variant["properties"]["evidence_refs"]
            variant["required"].remove("evidence_refs")
    return {"$id": f"{RESPONSE_SCHEMA.name}@{RESPONSE_SCHEMA.version}", "oneOf": variants}


_SCHEMA_DOCUMENT = _schema_document(None, None, None, proposal=True, objective="family", exploratory=True)
RESPONSE_JSON_SCHEMA = canonical_json(_SCHEMA_DOCUMENT)


def response_identity_for(packet: DecisionPacket) -> VersionRef:
    """Version fixed by the recorded packet family, not by a reply's operation."""
    require_instance(packet, DecisionPacket, "packet")
    if packet.schema == PROBLEM_PACKET:
        return PROBLEM_RESPONSE
    if packet.schema == CONTEXT_PACKET:
        return CONTEXT_RESPONSE
    if packet.schema == MIXED_PACKET:
        return MIXED_RESPONSE
    if packet.schema == DYNAMICS_PACKET:
        return DYNAMICS_RESPONSE
    versions = ("6", "7", "8", "9", "10")  # 10: C2b objective-calculation packet, gain response schema 4 (ADR-068)
    if packet.schema.name != "autonomous_mixing.decision_packet" or packet.schema.version not in versions:
        raise ValueError("unsupported recorded packet schema for decision response")
    return EQ_RESPONSE_SCHEMA if packet.schema.version == "9" else RESPONSE_SCHEMA


def _eq_schema(document, *, mixed=False, contextual=False, problem=False) -> dict:
    evidence = tuple(sorted(o["alias"] for o in document["observations"] if o["current"]))
    candidates = tuple(sorted(c["alias"] for c in document["diagnosis"]["problem_candidates"]))
    gain_tracks = tuple(sorted(c["track"] for c in document["actions"]["set_track_gain"]))
    eq_tracks = tuple(sorted(c["track"] for c in document["actions"]["set_track_bell_eq"]))
    duck_tracks = tuple(a["track"] for a in document["actions"].get("set_track_ducking", [])) if mixed else ()
    tracks = tuple(sorted(set(gain_tracks) | set(eq_tracks) | set(duck_tracks)))
    options = document["decision_options"]
    proposal = options["propose_action"]["available"]
    exploring = options["propose_verification_action" if problem else "propose_exploratory_action"]["available"]
    usable = any(o["current"] and "value" in o["result"] for o in document["observations"])
    if not problem and (proposal is not bool(candidates and tracks) or exploring is not bool(usable and tracks)):
        raise ValueError("EQ packet proposal availability contradicts observations, candidates or controls")
    # Feedback criteria have no approved target; objective-driven EQ is unsupported.
    if options["propose_objective_action"]["available"]:
        raise ValueError("EQ feedback packet cannot offer an objective proposal")
    result = _schema_document(evidence, candidates, tracks, proposal=proposal, exploratory=exploring)
    identity = (
        PROBLEM_RESPONSE
        if problem
        else CONTEXT_RESPONSE
        if contextual
        else MIXED_RESPONSE
        if mixed
        else EQ_RESPONSE_SCHEMA
    )
    result["$id"] = f"{identity.name}@{identity.version}"
    for variant in result["oneOf"]:
        if contextual:
            extension = assessment_schema(document)
            variant["properties"].update(extension)
            variant["required"].extend(extension)
        kind = variant["properties"]["type"]["const"]
        if kind not in ("propose_action", "propose_exploratory_action"):
            continue
        actions = []
        if gain_tracks:
            actions.append(_exploratory_variant(evidence, gain_tracks)["properties"]["action"])
        if eq_tracks:
            actions.append(
                {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["operation", "track", "centre_frequency_hz", "gain_db", "q"],
                    "properties": {
                        "operation": {"const": "set_track_bell_eq"},
                        "track": {"type": "string", "enum": list(eq_tracks)},
                        "centre_frequency_hz": {"type": "number", "description": "Centre frequency in Hz."},
                        "gain_db": {
                            "type": "number",
                            "description": "Absolute single-slot bell gain in dB; zero clears.",
                        },
                        "q": {"type": "number", "description": "Positive Audio EQ Cookbook Q."},
                    },
                }
            )
        if mixed:
            for action in document["actions"]["set_track_ducking"]:
                actions.append(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["operation", "track", "control_track", "depth_db"],
                        "properties": {
                            "operation": {"const": "set_track_ducking"},
                            "track": {"type": "string", "enum": [action["track"]]},
                            "control_track": {"type": "string", "enum": [action["control_track"]]},
                            "depth_db": {"type": "number"},
                        },
                    }
                )
        variant["properties"]["action"] = {"oneOf": actions} if len(actions) > 1 else actions[0]
        if problem:
            variant["properties"]["type"] = {"const": "propose_verification_action"}
            variant["properties"]["verification_targets"] = {
                "type": "array",
                "items": {"type": "string", "enum": [t["alias"] for t in document["criteria"]["targets"]]},
                "minItems": 1,
                "uniqueItems": True,
            }
            variant["required"].append("verification_targets")
    return result


def response_schema_for(packet: DecisionPacket) -> dict:
    """The family schema restricted to this packet's public aliases; derived only from the outbound payload.

    ``propose_action`` is omitted exactly when the packet's ``decision_options`` state it is unavailable (no supplied
    problem candidate or no advertised gain control). Without a current observation, ``evidence_refs`` is omitted from
    every variant; otherwise it is required and restricted to the current observation aliases. No enum is ever empty.
    This assists the provider only; the parser enforces the same shape and every reference rule itself.
    """
    require_instance(packet, DecisionPacket, "packet")
    document = json.loads(packet.payload)
    identity = response_identity_for(packet)
    if document.get("schema") != [packet.schema.name, packet.schema.version]:
        raise ValueError("packet schema label differs from payload")
    if identity == PROBLEM_RESPONSE:
        return _eq_schema(document, mixed="set_track_ducking" in document["actions"], contextual=True, problem=True)
    if identity in (EQ_RESPONSE_SCHEMA, MIXED_RESPONSE, CONTEXT_RESPONSE, PROBLEM_RESPONSE):
        return _eq_schema(
            document,
            mixed=identity in (MIXED_RESPONSE, CONTEXT_RESPONSE, PROBLEM_RESPONSE),
            contextual=identity == CONTEXT_RESPONSE,
        )
    if identity == DYNAMICS_RESPONSE:
        evidence = tuple(sorted(o["alias"] for o in document["observations"] if o["current"]))
        actions = document["actions"]["set_track_ducking"]
        tracks = tuple(a["track"] for a in actions)
        schema = _schema_document(
            evidence,
            (),
            tracks,
            proposal=False,
            exploratory=document["decision_options"]["propose_exploratory_action"]["available"],
        )
        schema["$id"] = f"{identity.name}@{identity.version}"
        for variant in schema["oneOf"]:
            props = variant["properties"]
            if props["type"]["const"] == "propose_exploratory_action":
                (action,) = actions
                props["action"] = {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["operation", "track", "control_track", "depth_db"],
                    "properties": {
                        "operation": {"const": "set_track_ducking"},
                        "track": {"enum": [action["track"]], "type": "string"},
                        "control_track": {"enum": [action["control_track"]], "type": "string"},
                        "depth_db": {"type": "number"},
                    },
                }
        return schema
    evidence = tuple(sorted(o["alias"] for o in document["observations"] if o["current"]))
    candidates = tuple(sorted(c["alias"] for c in document["diagnosis"]["problem_candidates"]))
    tracks = tuple(sorted(g["track"] for g in document["actions"]["set_track_gain"]))
    proposal = document["decision_options"]["propose_action"]["available"]
    if proposal is not bool(candidates and tracks):
        raise ValueError("the packet's propose_action availability contradicts its candidates and gain controls")
    option = document["decision_options"]["propose_objective_action"]
    eligible = tuple(option["eligible_objectives"])
    if option["available"] is not bool(eligible) or (eligible and not evidence):
        raise ValueError("the packet's propose_objective_action availability contradicts its eligible objectives")
    entries = {o["objective"]: o for o in document["approved_objectives"]}
    objective = (eligible, tuple(sorted({entries[e]["track"] for e in eligible}))) if eligible else None
    exploratory = document["decision_options"]["propose_exploratory_action"]["available"]
    if exploratory and not (evidence and tracks):
        raise ValueError("the packet's propose_exploratory_action availability contradicts its evidence and controls")
    return _schema_document(
        evidence, candidates, tracks, proposal=proposal, objective=objective, exploratory=exploratory
    )


_KEYS = {
    "propose_exploratory_action": {
        "type",
        "action",
        "evidence_refs",
        "expected_effect",
        "rationale",
        "justification",
    },  # fmt: skip
    "propose_objective_action": {
        "type",
        "action",
        "addressed_objective",
        "evidence_refs",
        "expected_effect",
        "rationale",
        "justification",
    },  # fmt: skip
    "propose_action": {
        "type",
        "action",
        "addressed_problem_candidates",
        "evidence_refs",
        "expected_effect",
        "rationale",
        "justification",
    },  # fmt: skip
    "no_change": {"type", "rationale", "evidence_refs", "explanation"},
    "abstain": {"type", "rationale", "evidence_refs", "reason", "requested_context"},
}


@dataclass(frozen=True)
class ResponseLimits:
    """Engineering bound on the response body size in bytes (not a musical threshold)."""

    max_response_bytes: int

    def __post_init__(self) -> None:
        if type(self.max_response_bytes) is not int or self.max_response_bytes < 1:
            raise ValueError("ResponseLimits.max_response_bytes must be a positive int")


class _Invalid(Exception):
    """An invalid response with its first-failure category (for counting, never for repair)."""

    def __init__(self, category: str, message: str) -> None:
        super().__init__(f"[{category}]: {message}")


def _refuse_constant(name: str) -> object:
    raise _Invalid("json", f"non-finite JSON constant {name}")


def _unique_pairs(pairs: list) -> dict:
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        raise _Invalid("json", "duplicate JSON key")
    return dict(pairs)


def _strict_document(body: bytes) -> dict:
    try:
        text = body.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise _Invalid("encoding", f"the body is not UTF-8: {error}") from error
    if not text.startswith("{") or not text.endswith("}"):
        raise _Invalid("json", "the body must be exactly one JSON object, without prose, fences or surrounding "
                       "whitespace")  # fmt: skip
    # Only decoding errors of the bounded body become invalid responses: malformed JSON, an integer literal beyond the
    # interpreter's digit limit (ValueError) and nesting deeper than the recursion limit (RecursionError). Global
    # limits are not raised. Other exceptions (programming or wiring errors) propagate; the hooks raise _Invalid.
    try:
        document = json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_refuse_constant)
    except json.JSONDecodeError as error:
        raise _Invalid("json", f"the body is not one strict JSON object: {error.msg}") from error
    except ValueError as error:
        raise _Invalid("json", f"the body is not decodable JSON within interpreter limits: {error}") from error
    except RecursionError as error:
        raise _Invalid("json", "the body's JSON nesting exceeds the decoder's depth limit") from error
    if not isinstance(document, dict):
        raise _Invalid("json", "the body must be one JSON object")
    return document


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _Invalid("shape", f"{field} must be non-blank text")
    return value


def _texts(value: object, field: str, *, repeat: str = "shape") -> tuple[str, ...]:
    if not isinstance(value, list):
        raise _Invalid("shape", f"{field} must be a list of text")
    items = tuple(_text(item, f"{field} item") for item in value)
    if len(set(items)) != len(items):
        raise _Invalid(repeat, f"{field} repeats an item")
    return items


def _exact_keys(document: dict, expected: set[str], field: str) -> None:
    if set(document) != expected:
        missing, extra = sorted(expected - set(document)), sorted(set(document) - expected)
        raise _Invalid("shape", f"{field} keys differ from the schema (missing {missing}, unexpected {extra})")


def _number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _Invalid("value", f"{field} must be a JSON number")
    try:
        number = float(value)
    except OverflowError as error:
        raise _Invalid("value", f"{field} is not finitely representable") from error
    if not math.isfinite(number):
        raise _Invalid("value", f"{field} must be finite")
    return number


class _References:
    def __init__(self, binding: DecisionPacketBinding) -> None:
        self._binding = binding

    def has(self, kind: AliasKind) -> bool:
        return any(a.kind is kind for a in self._binding.aliases)

    def one(self, alias: object, kind: AliasKind, field: str) -> str:
        alias = _text(alias, field)
        found = self._binding.resolve(alias)
        if found is None:
            raise _Invalid("reference.unknown", f"{field} {alias!r} is not an alias of this packet")
        if found.kind is AliasKind.HISTORICAL_OBSERVATION and kind is AliasKind.CURRENT_OBSERVATION:
            raise _Invalid("reference.historical", f"{field} {alias!r} is a historical observation, not current "
                           "evidence")  # fmt: skip
        if found.kind is not kind:
            raise _Invalid("reference.wrong_kind", f"{field} {alias!r} is a {found.kind.value} alias, not a "
                           f"{kind.value} alias")  # fmt: skip
        return found.source_id

    def many(self, value: object, kind: AliasKind, field: str) -> tuple[str, ...]:
        aliases = _texts(value, field, repeat="reference.duplicate")
        return tuple(self.one(a, kind, f"{field} item") for a in aliases)


def _require_binding(
    packet: DecisionPacket,
    situation: Situation,
    objectives=(),
    coverage=None,
    *,
    eq_context=None,
    objective_context=None,
    dynamics_context=None,
) -> None:
    """The packet must be exactly the projection of ``situation``, its objective evidence and its coverage context:
    payload contents, binding and withheld text. A C2b report is recalculated, never trusted from the packet."""
    payload, binding = project_decision_input(
        situation,
        objectives,
        coverage,
        eq_context=eq_context,
        objective_context=objective_context,
        dynamics_context=dynamics_context,
    )
    if [packet.schema.name, packet.schema.version] != json.loads(payload)["schema"]:
        raise ValueError("the packet schema label differs from its projected payload schema")
    if packet.binding != binding:
        raise ValueError("the packet binding does not match this decision input (call, state, context, controller, "
                         "alias map or withheld text)")  # fmt: skip
    if packet.payload != payload:
        raise ValueError("the packet binding does not cover this decision input: its projected contents differ "
                         "(criteria, measurements, diagnosis, capabilities, budget or history)")  # fmt: skip


def _require_exchange(public_response: RecordedDecisionResponse, request: DecisionExchangeRequest) -> None:
    if public_response.call != request.call:
        raise ValueError("the recorded response belongs to another decision call than the request")
    if public_response.exchange_id != request.exchange_id:
        raise ValueError("the recorded response belongs to another exchange than the request")
    if public_response.request_sha256 != request.request_sha256:
        raise ValueError("the recorded response names another request fingerprint than the request")


def _invalid(message: str) -> PortFailure:
    return PortFailure(PortFailureCode.INVALID_RESPONSE, f"invalid decision response {message}", retryable=False)


def parse_decision_response(
    public_response: RecordedDecisionResponse,
    *,
    request: DecisionExchangeRequest,
    situation: Situation,
    identities: IdentitySource,
    limits: ResponseLimits,
    objectives=(),
    coverage=None,
    eq_context=None,
    objective_context=None,
    dynamics_context=None,
) -> PortResult[DecisionResponse]:
    """Parse one recorded public response of ``request`` for ``situation`` into a validated ``DecisionResponse``.

    ``objectives`` is the call's objective evidence (ADR-046); its approvals are what an objective-driven proposal may
    name. Without it, such a proposal is invalid. ``coverage`` is the context the packet was built with (ADR-048);
    ``objective_context`` the owned objective run's frozen context (C2b, ADR-068), with which it is reprojected."""
    require_instance(public_response, RecordedDecisionResponse, "public_response")
    require_instance(request, DecisionExchangeRequest, "request")
    packet = request.packet
    require_instance(situation, Situation, "situation")
    require_instance(limits, ResponseLimits, "limits")
    if not callable(getattr(identities, "next_token", None)):
        raise ValueError("identities must provide next_token()")
    _require_exchange(public_response, request)
    expected_schema = response_identity_for(packet)
    if request.response_schema != expected_schema:
        raise ValueError(
            f"the request was recorded under response schema {request.response_schema.name}@"
            f"{request.response_schema.version}; this packet requires {expected_schema.name}@"
            f"{expected_schema.version} and never reinterprets or revalidates another version"
        )
    objectives = tuple(objectives)
    _require_binding(
        packet,
        situation,
        objectives,
        coverage,
        eq_context=eq_context,
        objective_context=objective_context,
        dynamics_context=dynamics_context,
    )
    envelope = public_response.envelope
    if envelope is ResponseEnvelope.REFUSED:
        return PortFailure(PortFailureCode.UNAVAILABLE, "the provider refused the request; this is not a model "
                           "abstention", retryable=False)  # fmt: skip
    if envelope is ResponseEnvelope.NOT_RECEIVED:
        return PortFailure(PortFailureCode.UNAVAILABLE, f"no response was received ({public_response.error_code})",
                           retryable=False)  # fmt: skip
    if envelope is ResponseEnvelope.INCOMPLETE:
        return _invalid("[envelope]: the response envelope is incomplete")
    body = public_response.body
    if len(body) > limits.max_response_bytes:
        return _invalid(f"[size]: the body is {len(body)} bytes, above the {limits.max_response_bytes}-byte bound")
    try:
        document = _strict_document(body)
        assessment_data = None
        if expected_schema in (CONTEXT_RESPONSE, PROBLEM_RESPONSE):
            names = set(assessment_schema(json.loads(packet.payload)))
            if not names <= document.keys():
                raise _Invalid("shape", "the contextual reply requires its explicit assessment collection")
            assessment_data = {key: document[key] for key in names}
            document = {key: value for key, value in document.items() if key not in names}
        task_targets = None
        if expected_schema == PROBLEM_RESPONSE:
            kind = document.get("type")
            if kind not in ("propose_verification_action", "no_change", "abstain"):
                raise _Invalid("type", "problem mode requires a verification proposal, no_change or abstain")
            if kind == "propose_verification_action":
                refs = _References(packet.binding)
                task_targets = refs.many(
                    document.get("verification_targets"), AliasKind.CONDITION, "verification_targets"
                )
                if not task_targets:
                    raise _Invalid("shape", "verification_targets must not be empty")
                document = {key: value for key, value in document.items() if key != "verification_targets"}
                document["type"] = "propose_exploratory_action"
        parts = _interpret(
            document,
            _References(packet.binding),
            eq_enabled=expected_schema in (EQ_RESPONSE_SCHEMA, MIXED_RESPONSE, CONTEXT_RESPONSE, PROBLEM_RESPONSE),
            dynamics_enabled=expected_schema == DYNAMICS_RESPONSE,
            mixed_enabled=expected_schema in (MIXED_RESPONSE, CONTEXT_RESPONSE, PROBLEM_RESPONSE),
        )
        if task_targets is not None:
            parts.update(type="propose_verification_action", targets=task_targets)
        if (
            expected_schema in (DYNAMICS_RESPONSE, MIXED_RESPONSE, CONTEXT_RESPONSE, PROBLEM_RESPONSE)
            and parts.get("operation") == "set_track_ducking"
        ):
            public = json.loads(packet.payload)
            action = document["action"]
            if not public["decision_options"][parts["type"]]["available"] or not any(
                (action["track"], action["control_track"]) == (a["track"], a["control_track"])
                and a["depth_db"][0] <= parts["depth_db"] <= a["depth_db"][1]
                for a in public["actions"]["set_track_ducking"]
            ):
                raise _Invalid("reference.unavailable", "ducking pair or depth is outside the advertised control")
        if expected_schema in (EQ_RESPONSE_SCHEMA, MIXED_RESPONSE, CONTEXT_RESPONSE, PROBLEM_RESPONSE) and parts[
            "type"
        ] in (
            "propose_action",
            "propose_exploratory_action",
            "propose_objective_action",
            "propose_verification_action",
        ):
            public = json.loads(packet.payload)
            if not public["decision_options"][parts["type"]]["available"]:
                raise _Invalid("value", "proposal option is unavailable in this packet")
            operation = parts["operation"]
            allowed = {a["track"] for a in public["actions"].get(operation, [])}
            if document["action"]["track"] not in allowed:
                raise _Invalid("reference.unavailable", "action track is not an advertised control for this operation")
        if parts["type"] == "propose_action":
            eligible = {
                c.candidate_id.value
                for c in situation.diagnosis.candidates
                if c.method.name != EXPERIMENTAL_HYPOTHESIS_METHOD_NAME
            }
            if not set(parts["candidates"]) <= eligible:
                raise _Invalid("reference.hypothesis", "interaction hypotheses are not an action basis")
    except _Invalid as error:
        return _invalid(str(error))
    result = _construct(parts, situation, identities, tuple(e.approval for e in objectives))
    if assessment_data is not None and isinstance(result, Success):
        try:
            refs = _References(packet.binding)
            assessment = parse_assessments(
                assessment_data,
                situation,
                json.loads(packet.payload),
                lambda v: refs.one(v, AliasKind.TRACK, "assessment track"),
                lambda v: refs.one(v, AliasKind.CURRENT_OBSERVATION, "assessment evidence"),
            )
            result = Success(replace(result.value, assessment=assessment))
            validate_decision_response(situation, result.value, tuple(e.approval for e in objectives))
        except (ValueError, TypeError, KeyError, OverflowError, _Invalid) as error:
            return _invalid(f"[assessment]: {error}")
    return result


def _interpret(
    document: dict, refs: _References, *, eq_enabled=False, dynamics_enabled=False, mixed_enabled=False
) -> dict:
    kind = document.get("type")
    if not isinstance(kind, str) or kind not in _KEYS:
        raise _Invalid("type", f"unsupported response type {kind!r}")
    with_evidence = refs.has(AliasKind.CURRENT_OBSERVATION)
    _exact_keys(document, _KEYS[kind] if with_evidence else _KEYS[kind] - {"evidence_refs"}, kind)
    parts = {
        "type": kind,
        "rationale": _text(document["rationale"], "rationale"),
        # contextual shape: without a current observation the field is absent (required above) and evidence is empty
        "evidence": refs.many(document["evidence_refs"], AliasKind.CURRENT_OBSERVATION, "evidence_refs")
        if with_evidence
        else (),
    }
    if kind == "no_change":
        parts["explanation"] = _text(document["explanation"], "explanation")
    elif kind == "abstain":
        reason = document["reason"]
        if not isinstance(reason, str) or reason not in {r.value for r in AbstentionReason}:
            raise _Invalid("value", f"unsupported abstention reason {reason!r}")
        parts["reason"] = AbstentionReason(reason)
        parts["requested_context"] = _texts(document["requested_context"], "requested_context")
    else:
        action = document["action"]
        if not isinstance(action, dict):
            raise _Invalid("shape", "action must be one object")
        is_ducking = dynamics_enabled or (mixed_enabled and action.get("operation") == "set_track_ducking")
        if is_ducking:
            if kind != "propose_exploratory_action" or action.get("operation") != "set_track_ducking":
                raise _Invalid("value", "the dynamics interface accepts only exploratory ducking actions")
            _exact_keys(action, {"operation", "track", "control_track", "depth_db"}, "action")
            parts["control_track"] = refs.one(action["control_track"], AliasKind.TRACK, "action.control_track")
            parts["depth_db"] = _number(action["depth_db"], "action.depth_db")
        if kind == "propose_objective_action":
            addressed = document["addressed_objective"]
            if not isinstance(addressed, str):
                raise _Invalid("shape", "addressed_objective must be one alias string, not a list")
            parts["objective"] = refs.one(addressed, AliasKind.CONDITION, "addressed_objective")
        is_eq = eq_enabled and action.get("operation") == "set_track_bell_eq"
        keys = {"operation", "track", "gain_db"} | ({"centre_frequency_hz", "q"} if is_eq else set())
        if not is_ducking:
            _exact_keys(action, keys, "action")
        if is_eq and kind == "propose_objective_action":
            raise _Invalid("value", "objective proposals support gain only")
        if not is_eq and not is_ducking and action["operation"] != "set_track_gain":
            raise _Invalid("value", f"unsupported operation {action['operation']!r}")
        parts["operation"] = action["operation"]
        parts["track"] = refs.one(action["track"], AliasKind.TRACK, "action.track")
        if not is_ducking:
            parts["gain_db"] = _number(action["gain_db"], "action.gain_db")
        if is_eq:
            parts["centre_frequency_hz"] = _number(action["centre_frequency_hz"], "action.centre_frequency_hz")
            parts["q"] = _number(action["q"], "action.q")
        if kind == "propose_action":
            parts["candidates"] = refs.many(document["addressed_problem_candidates"], AliasKind.CANDIDATE,
                                            "addressed_problem_candidates")  # fmt: skip
        parts["expected_effect"] = _text(document["expected_effect"], "expected_effect")
        justification = document["justification"]
        if not isinstance(justification, dict):
            raise _Invalid("shape", "justification must be one object")
        _exact_keys(justification, {"reasoning", "uncertainty", "assumptions", "limitations"}, "justification")
        parts["justification"] = (
            _text(justification["reasoning"], "justification.reasoning"),
            _text(justification["uncertainty"], "justification.uncertainty"),
            _texts(justification["assumptions"], "justification.assumptions"),
            _texts(justification["limitations"], "justification.limitations"),
        )
    return parts


def _token(identities: IdentitySource) -> str:
    token = identities.next_token()
    if not isinstance(token, str):
        raise ValueError(f"identity source returned {type(token).__name__}, not a string token")
    return token


def _construct(
    parts: dict, situation: Situation, identities: IdentitySource, approvals=()
) -> PortResult[DecisionResponse]:
    state, context = situation.state, situation.context
    decision_id = DecisionId(_token(identities))  # identity-source errors are wiring errors and propagate
    proposing = parts["type"] in (
        "propose_action",
        "propose_objective_action",
        "propose_exploratory_action",
        "propose_verification_action",
    )
    action_id = ActionId(_token(identities)) if proposing else None
    try:
        if parts["type"] == "no_change":
            outcome = NoChange(parts["explanation"])
        elif parts["type"] == "abstain":
            outcome = Abstain(parts["reason"], parts["requested_context"])
        else:
            operation = (
                SetTrackDucking(TrackId(parts["track"]), TrackId(parts["control_track"]), parts["depth_db"])
                if parts["operation"] == "set_track_ducking"
                else SetTrackBellEq(TrackId(parts["track"]), parts["centre_frequency_hz"], parts["gain_db"], parts["q"])
                if parts["operation"] == "set_track_bell_eq"
                else SetTrackGain(TrackId(parts["track"]), parts["gain_db"])
            )
            action = Action(action_id, state.project_id, state.revision, operation)
            justification = ActionJustification(*parts["justification"])
            if parts["type"] == "propose_objective_action":
                outcome = ProposeObjectiveAction(action, parts["expected_effect"], ConditionId(parts["objective"]),
                                                 justification)  # fmt: skip
            elif parts["type"] == "propose_verification_action":
                outcome = ProposeVerificationAction(
                    action, parts["expected_effect"], tuple(ConditionId(c) for c in parts["targets"]), justification
                )
            elif parts["type"] == "propose_exploratory_action":
                outcome = ProposeExploratoryAction(action, parts["expected_effect"], justification)
            else:
                outcome = ProposeAction(action, parts["expected_effect"],
                                        tuple(ProblemCandidateId(c) for c in parts["candidates"]), justification)  # fmt: skip
        decision = Decision(decision_id, state.project_id, state.revision, context.context_id, context.version,
                            tuple(ObservationId(o) for o in parts["evidence"]), parts["rationale"],
                            situation.controller, outcome)  # fmt: skip
        response = DecisionResponse(decision)
        validate_decision_response(situation, response, approvals)  # strict: only the run's approvals count
    except ValueError as error:
        return _invalid(f"[contract]: {error}")
    return Success(response)
