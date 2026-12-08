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
    # Prompt 8 was the HT04 EQ condition; the 2026-12-08 stopping clarification is prompt 9 (packet 9, response 5 kept).
    assert (req.packet.schema.version, req.prompt.version, req.response_schema.version) == ("9", "9", "5")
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


# --- stopping versus absolute gain (2026-12-08 specification, sections 3 and 5) -----------------------------------------

# The approved specification text, written out independently of the production constant.
STOP_CLARIFICATION = (
    "To keep the current state, choose no_change. For set_track_gain, the relative change is gain_db minus "
    "current_application_gain_db: setting gain_db to 0 resets application gain to zero and is not a keep-state command "
    "unless it is already zero. An exact repeat of the current application gain remains a valid no-movement proposal; "
    "do not describe a different absolute setting as no movement."
)
# Captured before the prompt-9 edit with the fixed identities of ``built`` (exchange id, UTC, config).
EQ_PINS = {
    "prompt8_system": "ff9a02636f05b09d541ca862c6c3fb72226a6e90036de550673b499c0b449246",
    "packet9_payload": "ca91a03b1ce312da2074426edbb7fb02e10b50141a398a31bfed420b7b9a5f8a",
    "response5_output_config": "3f944eb124c9f02ab0899473576187df946363bcb35936f762c3790ad04fd821",
    "prompt8_request": "5ce72d60f343f3b256045f6e23bd0b821c71305859bcaa5ea3334195ef2c0cd0",
}


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def test_outgoing_eq_request_carries_the_stopping_clarification_under_prompt9():
    _, s, context = inputs()
    req = built(s, context)
    system = json.loads(req.request_text)["system"]
    assert system.count(STOP_CLARIFICATION) == 1
    assert (
        "set_track_gain gain_db is absolute application gain, not a delta or normalized fader. " + STOP_CLARIFICATION
        in system
    )
    assert (req.prompt.name, req.prompt.version) == ("autonomous_mixing.claude_prompt", "9")
    assert STOP_CLARIFICATION not in SYSTEM


def test_clarification_is_the_only_eq_change_and_packet_and_schema_bytes_stay():
    _, s, context = inputs()
    req = built(s, context)
    body = json.loads(req.request_text)
    assert _sha(body["system"].replace(STOP_CLARIFICATION + " ", "", 1)) == EQ_PINS["prompt8_system"]
    assert _sha(req.packet.payload) == EQ_PINS["packet9_payload"]
    output_config = json.dumps(body["output_config"], sort_keys=True, separators=(",", ":"))
    assert _sha(output_config) == EQ_PINS["response5_output_config"]
    assert (req.packet.schema.version, req.response_schema.version) == ("9", "5")
    # The intentional prompt edit changes the complete request and its hash; nothing else is demanded identical.
    assert _sha(req.request_text) != EQ_PINS["prompt8_request"] and req.request_sha256 == _sha(req.request_text)


@pytest.mark.parametrize("current", [-1.5, 1.5])
def test_response5_accepts_an_absolute_zero_gain_reset_from_a_nonzero_gain(current):
    """Existing behaviour: zero stays a valid absolute set_track_gain value; it is not mapped to no_change."""
    from test_exploratory_core import explore

    r = configured()
    h = harness(explore(current), no_change, analysis=(1.5, 1.4), request=r)
    h.run()
    s = h.decider.situations[1]
    assert s.state.processing.track_gains[0].gain_db == current
    context = eq_interface_of(r)
    req = built(s, context)
    body = proposal(req.packet, "set_track_gain")
    body["action"]["gain_db"] = 0.0
    result = parsed(body, req, s, context)
    assert isinstance(result, Success), result
    outcome = result.value.decision.outcome
    assert type(outcome).__name__ == "ProposeExploratoryAction" and outcome.action.operation.value_db == 0.0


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
