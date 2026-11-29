"""Decision interface v3 for objective-driven proposals, Increment 2 (ADR-046, Proposed).

Labelled contract fixtures only; no provider is called. Model text here is written for the tests, never a provider
answer. The packet presents each producer-approved objective with its recorded status; the gate stays the authority on
whether a proposal is established. Objective-driven proposals are engineering actions, not diagnosed-problem or masking
corrections and not evidence of perceptual improvement.
"""

import json

import pytest
from decision_support import T2, Clock, Tokens, observation, request_for
from test_objective_proposals import (
    IMPROVE,
    O1,
    O2,
    TARGET,
    approval,
    assessment_of,
    evidence_for,
    objective_situation,
)

from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, SYSTEM, build_claude_request, provider_schema
from autonomous_mixing.adapters.decision_agent.request import PACKET_SCHEMA, PacketLimits, build_decision_packet
from autonomous_mixing.adapters.decision_agent.response import (
    RESPONSE_SCHEMA,
    ResponseLimits,
    parse_decision_response,
    response_schema_for,
)
from autonomous_mixing.core.records.decision import ProposeObjectiveAction
from autonomous_mixing.core.records.decision_exchange import AliasKind
from autonomous_mixing.core.records.identifiers import ConditionId, TrackId
from autonomous_mixing.core.records.objectives import ObjectiveEvidence
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode, Success
from autonomous_mixing.core.verification.assessment import assess_verification

BIG = PacketLimits(1 << 20)


def packet_of(s, objectives):
    return build_decision_packet(s, limits=BIG, objectives=objectives)


def alias(packet, kind, source):
    (found,) = [a.alias for a in packet.binding.aliases if a.kind is kind and a.source_id == source]
    return found


def options(packet):
    return json.loads(packet.payload)["decision_options"]["propose_objective_action"]


def unmet():
    s = objective_situation(entries=())
    return s, (evidence_for(s),)


# --- packet v3 ------------------------------------------------------------------------------------------------------


def test_the_packet_presents_an_unmet_approved_objective_with_its_recorded_status_and_evidence():
    s, objectives = unmet()
    packet = packet_of(s, objectives)
    doc = json.loads(packet.payload)
    assert doc["schema"] == [PACKET_SCHEMA.name, "3"] and PACKET_SCHEMA.version == "3"
    (entry,) = doc["approved_objectives"]
    assert entry["objective"] == alias(packet, AliasKind.CONDITION, "bass-target")
    assert entry["track"] == alias(packet, AliasKind.TRACK, "t2") and entry["direction"] == "lower"
    assert entry["status"] == "unmet"
    assert entry["evidence_refs"] == [alias(packet, AliasKind.CURRENT_OBSERVATION, "o-bass")]
    assert entry["declared_by"] == "producer" and "not authenticated" in doc["semantics"]["approved_objectives"]
    assert entry["statement"] == approval().statement
    assert options(packet) == {"available": True, "unavailable_because": [], "eligible_objectives": [entry["objective"]],
                               "execution_limits": []}  # fmt: skip
    assert doc["decision_options"]["proposal_bases"] == ["supplied_problem_candidate", "approved_objective"]
    semantics = doc["semantics"]["objective_driven"]
    for phrase in ("engineering", "not a diagnosed problem", "limited assumption"):
        assert phrase in semantics


def test_without_approvals_or_with_a_met_or_unassessed_objective_the_option_is_unavailable():
    s = objective_situation(entries=())
    packet = packet_of(s, ())
    doc = json.loads(packet.payload)
    assert doc["approved_objectives"] == [] and options(packet)["unavailable_because"] == ["no_approved_objective"]
    assert doc["decision_options"]["proposal_bases"] == ["supplied_problem_candidate"]
    met = objective_situation(
        entries=(), observations=(O1, O2, observation("o-bass", ("in-t2",), tracks=(T2,), value=-25.0))
    )
    packet = packet_of(met, (evidence_for(met),))
    assert json.loads(packet.payload)["approved_objectives"][0]["status"] == "met"
    assert options(packet)["unavailable_because"] == ["objective_not_unmet"]
    packet = packet_of(s, (ObjectiveEvidence(approval(), None, None),))
    assert json.loads(packet.payload)["approved_objectives"][0]["status"] == "unassessed"
    assert json.loads(packet.payload)["approved_objectives"][0]["evidence_refs"] == []
    assert options(packet)["unavailable_because"] == ["objective_not_unmet"]


def test_an_objective_track_without_an_advertised_gain_control_is_unavailable():
    import dataclasses

    from decision_support import situation

    s = objective_situation(entries=(), capabilities=dataclasses.replace(situation().capabilities, gain_actions=tuple(
        a for a in situation().capabilities.gain_actions if a.track_id != TrackId("t2"))))  # fmt: skip
    packet = packet_of(s, (evidence_for(s),))
    assert options(packet)["unavailable_because"] == ["no_gain_control_for_objective_track"]


# --- per-call schema ------------------------------------------------------------------------------------------------


def variant(schema, name):
    (found,) = [v for v in schema["oneOf"] if v["properties"]["type"]["const"] == name]
    return found


def test_the_schema_offers_one_singular_addressed_objective_with_exact_aliases():
    s, objectives = unmet()
    packet = packet_of(s, objectives)
    schema = response_schema_for(packet)
    proposal = variant(schema, "propose_objective_action")["properties"]
    target = alias(packet, AliasKind.CONDITION, "bass-target")
    assert proposal["addressed_objective"]["type"] == "string" and proposal["addressed_objective"]["enum"] == [target]
    assert proposal["action"]["properties"]["track"]["enum"] == [alias(packet, AliasKind.TRACK, "t2")]
    assert proposal["evidence_refs"]["minItems"] == 1
    sent = provider_schema(schema)
    (converted,) = [v for v in sent["anyOf"] if v["properties"]["type"]["enum"] == ["propose_objective_action"]]
    assert converted["properties"]["evidence_refs"]["minItems"] == 1  # documented minItems 1 survives
    unavailable = response_schema_for(packet_of(s, ()))
    assert "propose_objective_action" not in {v["properties"]["type"]["const"] for v in unavailable["oneOf"]}


# --- parsing --------------------------------------------------------------------------------------------------------


def document(packet, **overrides):
    value = {
        "type": "propose_objective_action",
        "action": {"operation": "set_track_gain", "track": alias(packet, AliasKind.TRACK, "t2"), "gain_db": -4.0},
        "addressed_objective": alias(packet, AliasKind.CONDITION, "bass-target"),
        "evidence_refs": [alias(packet, AliasKind.CURRENT_OBSERVATION, "o-bass")],
        "expected_effect": "lower the bass stem level toward the approved objective",
        "rationale": "the approved objective is unmet",
        "justification": {"reasoning": "r", "uncertainty": "u", "assumptions": [], "limitations": []},
    }
    value.update(overrides)
    return value


def parse(value, s, objectives, packet=None):
    from test_decision_response_parser import recorded

    packet = packet or packet_of(s, objectives)
    request = request_for(packet)
    body = json.dumps(value).encode()
    return parse_decision_response(recorded(body, packet, request=request), request=request, situation=s,
                                   identities=Tokens("local"), limits=ResponseLimits(1 << 16),
                                   objectives=objectives)  # fmt: skip


def category(result):
    assert isinstance(result, PortFailure) and result.code is PortFailureCode.INVALID_RESPONSE, result
    return result.message.split("[", 1)[1].split("]", 1)[0]


def test_a_valid_objective_response_builds_a_singular_objective_proposal():
    s, objectives = unmet()
    packet = packet_of(s, objectives)
    result = parse(document(packet), s, objectives, packet)
    assert isinstance(result, Success)
    outcome = result.value.decision.outcome
    assert isinstance(outcome, ProposeObjectiveAction) and outcome.objective_id == TARGET.condition_id


def test_invalid_objective_references_are_refused_strictly():
    s, objectives = unmet()
    packet = packet_of(s, objectives)
    target = alias(packet, AliasKind.CONDITION, "bass-target")
    assert category(parse(document(packet, addressed_objective=[target]), s, objectives, packet)) == "shape"
    assert category(parse(document(packet, addressed_objective=target + " (bass)"), s, objectives, packet)) == (
        "reference.unknown")  # fmt: skip
    obs = alias(packet, AliasKind.CURRENT_OBSERVATION, "o-bass")
    assert category(parse(document(packet, addressed_objective=obs), s, objectives, packet)) == "reference.wrong_kind"
    improve = alias(packet, AliasKind.CONDITION, IMPROVE.condition_id.value)  # an improvement is never approvable
    assert category(parse(document(packet, addressed_objective=improve), s, objectives, packet)) == "contract"
    assert category(parse(document(packet, evidence_refs=[]), s, objectives, packet)) == "contract"


def test_without_approvals_an_objective_response_is_invalid():
    s = objective_situation(entries=())
    packet = packet_of(s, ())
    value = document(packet, addressed_objective=alias(packet, AliasKind.CONDITION, "bass-target"))
    assert category(parse(value, s, (), packet)) == "contract"


def test_the_packet_binding_includes_the_objectives():
    s, objectives = unmet()
    packet = packet_of(s, objectives)
    with pytest.raises(ValueError, match="binding"):
        parse(document(packet), s, (), packet)  # other objective evidence than the projected one


# --- prompt and versions --------------------------------------------------------------------------------------------


def test_versions_and_prompt_state_the_objective_path_and_its_labelling():
    assert (PROMPT.version, RESPONSE_SCHEMA.version, PACKET_SCHEMA.version) == ("3", "3", "3")
    for phrase in ("approved objective", "addressed_objective", "objective-driven engineering", "not a diagnosed",
                   "limited assumption"):  # fmt: skip
        assert phrase in SYSTEM, phrase
    s, objectives = unmet()
    from test_claude_config import config

    one = build_claude_request(s, config=config(), exchange_id="e", requested_at=Clock().read().utc,
                               objectives=objectives)  # fmt: skip
    two = build_claude_request(s, config=config(), exchange_id="e", requested_at=Clock().read().utc,
                               objectives=objectives)  # fmt: skip
    assert one == two and one.packet.payload != build_claude_request(
        s, config=config(), exchange_id="e", requested_at=Clock().read().utc).packet.payload  # fmt: skip


def test_a_stale_assessment_is_presented_as_unassessed_in_the_packet():
    s = objective_situation(entries=())
    other = objective_situation(
        entries=(), observations=(O1, O2)
    )  # the assessment cites an observation this state lacks
    stale = assessment_of(s, observations=s.observations)
    record = ObjectiveEvidence(approval(), stale, assess_verification(stale))
    packet = packet_of(other, (record,))
    assert json.loads(packet.payload)["approved_objectives"][0]["status"] == "unassessed"
    assert ConditionId("bass-target") == TARGET.condition_id


# --- the model-facing text agrees with the options it accompanies ------------------------------------------------------


def _model_text(s, objectives):
    """The complete system text and packet glossary of one built request (what a model would actually read)."""
    from test_claude_config import config

    request = build_claude_request(s, config=config(), exchange_id="e", requested_at=Clock().read().utc,
                                   objectives=objectives)  # fmt: skip
    body = json.loads(request.request_text)
    packet = json.loads(body["messages"][0]["content"])
    return body["system"], packet


def test_no_sentence_forbids_the_objective_option_when_only_it_is_available():
    # The HT01 shape: no problem candidate, one unmet approved objective. The v2 sentences below told the model that
    # nothing could be proposed although propose_objective_action was offered (found in the offline rehearsal).
    from decision_support import diagnosis

    s = objective_situation(entries=(), diagnosis=diagnosis(candidates=False))
    system, packet = _model_text(s, (evidence_for(s),))
    decision = packet["decision_options"]
    assert not decision["propose_action"]["available"] and decision["propose_objective_action"]["available"]
    everything = system + json.dumps(packet["semantics"]) + json.dumps(decision["abstain"])
    for contradiction in (
        "propose_action is unavailable, choose no_change or abstain",
        "An unmet target is not a diagnosed problem and is not a proposal basis",
        "no available action is justified by the supplied problem candidates",
        "it may instead address exactly one eligible approved objective",  # made propose_action carry the objective
    ):
        assert contradiction not in everything, contradiction
    assert "When no proposal option is available, choose no_change or abstain" in system


def test_every_rule_about_bases_references_and_abstention_covers_both_proposal_kinds():
    s, objectives = unmet()
    system, packet = _model_text(s, objectives)
    semantics = packet["semantics"]
    assert "approved objective" in semantics["criteria_are_not_problems"]
    assert "propose_action" in semantics["decision_options"]
    assert "propose_objective_action" in semantics["decision_options"]
    assert "addressed_objective" in semantics["references"]
    assert "addressed_objective" in system.split("References:", 1)[1].split("Illustrative", 1)[0]
    assert "approved objective" in packet["decision_options"]["abstain"]["reasons"]["no_justified_action"]


def test_exhausted_budgets_and_availability_are_distinct_and_availability_is_no_recommendation():
    s, objectives = unmet()
    system, packet = _model_text(s, objectives)
    text = packet["semantics"]["decision_options"]
    assert "does not change which options are available" in text
    assert "availability is not a recommendation" in text
    assert "normal" in text and "not failures" in text  # abstention keeps its standing


def test_without_approvals_an_unmet_target_is_still_no_basis():
    s = objective_situation(entries=())
    _, packet = _model_text(s, ())
    text = packet["semantics"]["criteria_are_not_problems"]
    assert "not a diagnosed problem" in text and "by itself is not a proposal basis" in text
    assert packet["approved_objectives"] == []
    assert packet["decision_options"]["proposal_bases"] == ["supplied_problem_candidate"]
