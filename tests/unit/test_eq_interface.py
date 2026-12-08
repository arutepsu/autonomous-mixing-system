"""E2d: controlled records and scripted responses; never a provider call."""

import hashlib
import json
from dataclasses import replace

import pytest
from decision_support import UTC, Tokens, situation
from test_claude_config import config
from test_coordinator import no_change
from test_decision_response_parser import recorded
from test_eq_loop import configured, eq
from test_exploratory_core import harness
from test_exploratory_feedback import request

from autonomous_mixing.adapters.decision_agent.equalization import eq_interface_of
from autonomous_mixing.adapters.decision_agent.prompt import SYSTEM, build_claude_request
from autonomous_mixing.adapters.decision_agent.request import (
    DecisionPacketTooLarge,
    PacketLimits,
    build_decision_packet,
)
from autonomous_mixing.adapters.decision_agent.response import (
    RESPONSE_JSON_SCHEMA,
    ResponseLimits,
    parse_decision_response,
    response_schema_for,
)
from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.core.records.equalization import SetTrackBellEq
from autonomous_mixing.core.records.identifiers import ObservationId
from autonomous_mixing.core.records.results import PortFailure, Success
from autonomous_mixing.core.records.verification import ExploratoryCriteria

PINS = {
    "ordinary": "ef5d8c4f92a4c0a8a90ad60b97d2d9091098eab8a0a5831c77468a3f40839f51",
    "feedback": "5e56f7f86cda251798e02d7b73785868f66840d067c0dbba236ce1a11fca45b5",
    "system": "5e84e7cf53326fe4af8788f7a510e360c24abc8c749df0f605fd3627dc13177e",
    "response4": "5f68801c5ce094c2bd908c2187ef52be9db1b120f5cca180933978bf645373e9",
}


def inputs(r=None):
    r = r or configured()
    h = harness(no_change, analysis=(1.5,), request=r)
    h.run()
    return r, h.decider.situations[0], eq_interface_of(r)


def built(s, context):
    return build_claude_request(
        s, config=config(), exchange_id="eq-interface-test", requested_at=UTC, eq_context=context
    )


def proposal(packet, operation="set_track_bell_eq"):
    data = json.loads(packet.payload)
    action = {"operation": operation, "track": data["actions"][operation][0]["track"], "gain_db": 2.5}
    if operation == "set_track_bell_eq":
        action.update(centre_frequency_hz=750.0, q=1.5)
    return {
        "type": "propose_exploratory_action",
        "action": action,
        "evidence_refs": [data["observations"][0]["alias"]],
        "expected_effect": "fixture",
        "rationale": "fixture",
        "justification": {"reasoning": "fixture", "uncertainty": "fixture", "assumptions": [], "limitations": []},
    }


def parsed(body, req, s, context):
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    return parse_decision_response(
        recorded(data, req.packet, request=req),
        request=req,
        situation=s,
        identities=Tokens("eq-local"),
        limits=ResponseLimits(1 << 18),
        eq_context=context,
    )


def test_legacy_requests_system_and_response4_are_byte_identical():
    req = build_claude_request(situation(), config=config(), exchange_id="eq-legacy-pin", requested_at=UTC)
    assert hashlib.sha256(req.request_text.encode()).hexdigest() == PINS["ordinary"]
    _, s, _ = inputs(request())
    req = build_claude_request(s, config=config(), exchange_id="eq-legacy-pin", requested_at=UTC)
    assert hashlib.sha256(req.request_text.encode()).hexdigest() == PINS["feedback"]
    assert hashlib.sha256(SYSTEM.encode()).hexdigest() == PINS["system"]
    assert hashlib.sha256(RESPONSE_JSON_SCHEMA.encode()).hexdigest() == PINS["response4"]


def test_packet9_has_exact_eq_controls_settings_and_versions():
    _, s, context = inputs()
    req = built(s, context)
    assert (req.packet.schema.version, req.prompt.version, req.response_schema.version) == ("9", "8", "5")
    data = json.loads(req.packet.payload)
    control = data["actions"]["set_track_bell_eq"][0]
    assert control["centre_frequency_hz"] == [40.0, 12000.0]
    assert control["gain_db"] == [-6.0, 6.0] and control["q"] == [0.5, 6.0]
    assert all(t["current_bell_eq"] is None for t in data["tracks"])
    assert "replaces" in data["semantics"]["set_track_bell_eq"]
    assert data["decision_options"]["propose_exploratory_action"]["available"]
    assert "gain or bell-EQ trial" in json.loads(req.request_text)["system"]


def test_stored_processing_rule_selects_same_interface_in_gain_only_arm():
    r = configured()
    r = replace(
        r,
        policy=replace(r.policy, eq_permissions=()),
        renderer_capabilities=replace(r.renderer_capabilities, bell_eq=None),
    )
    _, s, context = inputs(r)
    req = built(s, context)
    assert req.packet.schema.version == "9" and req.response_schema.version == "5"
    data = json.loads(req.packet.payload)
    assert data["actions"]["set_track_bell_eq"] == [] and data["actions"]["set_track_gain"]


def test_all_protected_eq_tracks_keep_packet9_and_normal_stops():
    r = configured()
    r = replace(
        r,
        configuration=replace(
            r.configuration,
            context=replace(r.configuration.context, protected_track_ids=frozenset(r.configuration.scope.track_ids)),
        ),
    )
    _, s, context = inputs(r)
    req = built(s, context)
    data = json.loads(req.packet.payload)
    assert req.packet.schema.version == "9" and data["actions"]["set_track_bell_eq"] == []
    assert not data["decision_options"]["propose_exploratory_action"]["available"]
    assert [v["properties"]["type"]["const"] for v in response_schema_for(req.packet)["oneOf"]] == [
        "no_change",
        "abstain",
    ]


def test_eq_run_configuration_refuses_nonfeedback_or_missing_rule():
    r = configured()
    with pytest.raises(ValueError, match="feedback"):
        eq_interface_of(
            replace(
                r,
                configuration=replace(
                    r.configuration,
                    criteria=ExploratoryCriteria(
                        r.configuration.criteria.criteria_id, "1", (), (), r.configuration.criteria.guards
                    ),
                ),
            )
        )
    with pytest.raises(ValueError, match="rule"):
        eq_interface_of(replace(r, processing_spec=replace(r.processing_spec, eq_rule=None)))


@pytest.mark.parametrize("operation", ["set_track_bell_eq", "set_track_gain"])
def test_response5_parses_both_advertised_operations(operation):
    _, s, context = inputs()
    req = built(s, context)
    result = parsed(proposal(req.packet, operation), req, s, context)
    assert isinstance(result, Success), result
    op = result.value.decision.outcome.action.operation
    if operation == "set_track_bell_eq":
        assert isinstance(op, SetTrackBellEq) and (op.centre_frequency_hz, op.gain_db, op.q) == (750.0, 2.5, 1.5)
    else:
        assert op.value_db == 2.5


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["action"].update(q=True),
        lambda d: d["action"].update(centre_frequency_hz="750"),
        lambda d: d["action"].update(q=0.0),
        lambda d: d["action"].update(centre_frequency_hz=0.0),
        lambda d: d["action"].update(unexpected=1),
        lambda d: d["action"].pop("q"),
        lambda d: d["action"].update(operation="unknown"),
        lambda d: d.update(unexpected=1),
        lambda d: d["action"].update(gain_db=float("inf")),
    ],
)
def test_eq_responses_are_strict_and_never_repaired(change):
    _, s, context = inputs()
    req = built(s, context)
    body = proposal(req.packet)
    change(body)
    assert isinstance(parsed(body, req, s, context), PortFailure)


def test_eq_parser_refuses_known_but_unadvertised_track():
    _, s, context = inputs()
    req = built(s, context)
    body = proposal(req.packet)
    data = json.loads(req.packet.payload)
    body["action"]["track"] = next(t["alias"] for t in data["tracks"] if t["alias"] != body["action"]["track"])
    assert isinstance(parsed(body, req, s, context), PortFailure)


def test_eq_bounds_are_not_repaired_by_the_parser():
    _, s, context = inputs()
    req = built(s, context)
    body = proposal(req.packet)
    body["action"]["gain_db"] = 6.001
    result = parsed(body, req, s, context)
    assert isinstance(result, Success) and result.value.decision.outcome.action.operation.gain_db == 6.001


def test_packet_response_and_context_mismatch_is_a_wiring_refusal():
    _, s, context = inputs()
    req = built(s, context)
    with pytest.raises(ValueError):
        parsed(
            proposal(req.packet), replace(req, response_schema=replace(req.response_schema, version="4")), s, context
        )
    with pytest.raises(ValueError):
        parsed(proposal(req.packet), req, s, None)


def test_context_reconstructs_from_frozen_request_with_no_new_fields():
    r, s, context = inputs()
    restored = decode(encode(r))
    assert eq_interface_of(restored) == context
    assert built(s, eq_interface_of(restored)) == built(s, context)


def test_history_and_current_settings_describe_the_absolute_slot():
    r = configured()
    h = harness(eq(), no_change, analysis=(1.5, 1.4), request=r)
    h.run()
    req = built(h.decider.situations[1], eq_interface_of(r))
    data = json.loads(req.packet.payload)
    settings = [t["current_bell_eq"] for t in data["tracks"] if t["current_bell_eq"] is not None]
    assert settings == [{"centre_frequency_hz": 1000.0, "gain_db": 3.0, "q": 1.0}]
    action = data["history"][0]["outcome"]["action"]
    assert action["operation"] == "set_track_bell_eq" and action["gain_db"] == 3.0


def test_packet_size_is_bounded_without_truncating_observations():
    _, s, context = inputs()
    base = s.observations[0]
    observations = tuple(replace(base, observation_id=ObservationId(f"spectral-{i}")) for i in range(135))
    s = replace(s, observations=(*s.observations, *observations))
    req = built(s, context)
    assert len(json.loads(req.packet.payload)["observations"]) == len(s.observations)
    assert len(req.request_text.encode()) < config().max_request_bytes
    with pytest.raises(DecisionPacketTooLarge):
        build_decision_packet(s, limits=PacketLimits(32), eq_context=context)
