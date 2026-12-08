"""E2d boundary regressions: no network or audio access."""

import json
from dataclasses import replace

import pytest
from masking_diagnosis_support import experimental_policy
from test_eq_interface import built, inputs, parsed, proposal

from autonomous_mixing.adapters.decision_agent.coverage import MaskingCoverageContext
from autonomous_mixing.adapters.decision_agent.response import response_schema_for
from autonomous_mixing.core.records.masking_measurement import P1_PARTIAL_COMPLETION_REPORT
from autonomous_mixing.core.records.observation import Unavailable
from autonomous_mixing.core.records.results import PortFailure, Success


def test_all_unavailable_observations_offer_only_normal_stops():
    _, s, context = inputs()
    s = replace(s, observations=tuple(replace(o, result=Unavailable("fixture unavailable")) for o in s.observations))
    req = built(s, context)
    data = json.loads(req.packet.payload)
    assert not data["decision_options"]["propose_exploratory_action"]["available"]
    assert [v["properties"]["type"]["const"] for v in response_schema_for(req.packet)["oneOf"]] == [
        "no_change",
        "abstain",
    ]


def test_eq_only_controls_restrict_schema_and_parser_by_operation():
    _, s, context = inputs()
    s = replace(s, capabilities=replace(s.capabilities, gain_actions=()))
    req = built(s, context)
    variants = response_schema_for(req.packet)["oneOf"]
    action = next(v for v in variants if v["properties"]["type"]["const"] == "propose_exploratory_action")[
        "properties"
    ]["action"]
    assert action["properties"]["operation"]["const"] == "set_track_bell_eq"
    assert isinstance(parsed(proposal(req.packet), req, s, context), Success)
    wrong = proposal(req.packet)
    wrong["action"] = {"operation": "set_track_gain", "track": wrong["action"]["track"], "gain_db": 1.0}
    assert isinstance(parsed(wrong, req, s, context), PortFailure)


def test_eq_packet_rejects_partial_reporting_before_projection():
    _, s, context = inputs()
    coverage = MaskingCoverageContext(
        experimental_policy(), tuple(((0, 0, 1.0),) for _ in range(21)), 1024, P1_PARTIAL_COMPLETION_REPORT
    )
    with pytest.raises(ValueError, match="cannot combine"):
        context.validate(s, coverage)


@pytest.mark.parametrize("mutation", ["duplicate", "overflow", "multiple"])
def test_eq_parser_rejects_ambiguous_or_unrepresentable_json(mutation):
    _, s, context = inputs()
    req = built(s, context)
    body = json.dumps(proposal(req.packet))
    if mutation == "duplicate":
        body = body.replace('"q": 1.5', '"q": 1.5, "q": 2.0')
    elif mutation == "overflow":
        body = body.replace('"q": 1.5', '"q": 1e400')
    else:
        body += body
    assert isinstance(parsed(body.encode(), req, s, context), PortFailure)


def test_eq_provider_schema_uses_supported_keywords_and_exact_advertised_aliases():
    from test_decision_interface_v2 import _provider_keywords_only

    from autonomous_mixing.adapters.decision_agent.prompt import provider_schema

    _, s, context = inputs()
    req = built(s, context)
    data = json.loads(req.packet.payload)
    schema = response_schema_for(req.packet)
    _provider_keywords_only(provider_schema(schema))
    variant = next(v for v in schema["oneOf"] if v["properties"]["type"]["const"] == "propose_exploratory_action")
    actions = variant["properties"]["action"]["oneOf"]
    for action in actions:
        operation = action["properties"]["operation"]["const"]
        assert set(action["properties"]["track"]["enum"]) == {a["track"] for a in data["actions"][operation]}
    assert set(variant["properties"]["evidence_refs"]["items"]["enum"]) == {
        o["alias"] for o in data["observations"] if o["current"]
    }


def test_eq_packet_glossary_does_not_require_a_gain_control_for_eq_exploration():
    _, s, context = inputs()
    s = replace(s, capabilities=replace(s.capabilities, gain_actions=()))
    request = built(s, context)
    packet = json.loads(request.packet.payload)
    meanings = packet["semantics"]
    assert "gain or bell-EQ trial" in meanings["exploratory"]
    assert "set_track_bell_eq" in meanings["capability_vs_permission"]
    assert "advertised gain or bell-EQ control" in meanings["decision_options"]
    assert "objective proposals are unavailable" in meanings["decision_options"]
    assert "an advertised gain control" not in meanings["decision_options"]
    assert packet["decision_options"]["propose_exploratory_action"]["available"]
