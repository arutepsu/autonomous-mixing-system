"""Regression checks for Claude's F1/F2 review findings D1-D3."""

import json
from dataclasses import replace

import pytest
from agent_runtime_support import UTC, Setup, provider_config
from test_decision_response_parser import parse
from test_exploratory_core import first_situation
from test_feedback_runtime import data, feedback

from autonomous_mixing.adapters.decision_agent.prompt import build_claude_request
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.verification import ExploratoryFeedbackCriteria
from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config


def situation(feedback_mode):
    s = first_situation()
    return replace(s, criteria=ExploratoryFeedbackCriteria(**vars(s.criteria))) if feedback_mode else s


@pytest.mark.parametrize("feedback_mode", [False, True])
@pytest.mark.parametrize("wrong_name", [False, True])
def test_response_parser_refuses_packet_schema_label_different_from_payload(feedback_mode, wrong_name):
    s = situation(feedback_mode)
    q = build_claude_request(s, config=provider_config(), exchange_id="schema-review", requested_at=UTC)
    label = VersionRef(
        "wrong.packet" if wrong_name else q.packet.schema.name,
        q.packet.schema.version if wrong_name else ("6" if feedback_mode else "7"),
    )
    bad = replace(q.packet, schema=label)
    reply = {"type": "no_change", "rationale": "scripted", "evidence_refs": [], "explanation": "scripted keep"}
    with pytest.raises(ValueError, match="schema"):
        parse(reply, bad, s)


@pytest.mark.parametrize("feedback_mode", [False, True])
def test_response_parser_keeps_matching_schema_labels_valid(feedback_mode):
    s = situation(feedback_mode)
    q = build_claude_request(s, config=provider_config(), exchange_id="schema-review", requested_at=UTC)
    reply = {"type": "no_change", "rationale": "scripted", "evidence_refs": [], "explanation": "scripted keep"}
    assert isinstance(parse(reply, q.packet, s), Success)


def test_feedback_noop_description_states_admission_and_advertised_control():
    q = build_claude_request(situation(True), config=provider_config(), exchange_id="x", requested_at=UTC)
    text = json.loads(q.packet.payload)["exploratory_feedback"]["unchanged_gain"]
    assert "passes admission" in text and "advertised control" in text


@pytest.mark.parametrize("schema", [1, 2, 3, 4])
def test_feedback_criteria_mismatch_names_schema5(tmp_path, schema):
    setup = feedback(Setup(tmp_path))
    raw = data(setup)
    raw["schema"] = schema
    if schema in (1, 2):
        raw.pop("diagnosis_mode")
    if schema in (2, 3):
        raw["objective_approvals"] = []
    path = tmp_path / "run.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ConfigError, match="schema 5"):
        load_run_config(path, setup.config)
