"""Deterministic policy wiring on numerical fixtures; no calibrated musical preset is asserted."""

import hashlib
import json
import socket
from dataclasses import replace

import pytest
from test_file_audio_analyzer import Clock, Tokens
from test_file_band_spectrum_analyzer import LIMIT
from test_musical_context_runtime import INTENTS, setup

from autonomous_mixing.adapters.baselines.context_rules import ContextRule, ContextRulePolicy
from autonomous_mixing.adapters.dsp_analysis.file_ducking import CURRENT_ACTIVATION
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.core.records.observation import MeasuredScalar
from autonomous_mixing.core.records.verification import ComparisonOperator
from autonomous_mixing.drivers.context_rules_runtime import inspect_context_rules, run_context_rules


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("no provider/network permitted")

    monkeypatch.setattr(socket.socket, "connect", blocked)


def rule(operation="ducking", intent=INTENTS[0], target="Bass", rule_id="fixture"):
    return ContextRule(
        rule_id,
        intent,
        ("Bass", "Kick"),
        CURRENT_ACTIVATION,
        ComparisonOperator.GT,
        MeasuredScalar(-0.1, "ratio"),
        operation,
        target,
        2.25 if operation == "ducking" else -1.0,
        "Kick" if operation == "ducking" else None,
        1000.0 if operation == "bell" else None,
        1.0 if operation == "bell" else None,
    )


def policy(*rules):
    return ContextRulePolicy(
        "unit-fixture", "1", "Unvalidated numerical unit fixtures, not a musical study preset.", rules
    )


def execute(tmp_path, configured, intent=INTENTS[0]):
    tmp_path.mkdir(parents=True, exist_ok=True)
    files, request = setup(tmp_path, intent)
    config = request.configuration
    budget = replace(
        config.budget_limits, max_decision_calls=1, max_attempts=1, max_render_calls=1, max_recovery_operations=1
    )
    request = replace(request, configuration=replace(config, controller=configured.identity, budget_limits=budget))
    report = run_context_rules(
        request=request,
        roots=files.roots,
        directory=tmp_path / "rules-run",
        policy=configured,
        limits=ProcessingLimits(LIMIT, LIMIT),
        clock=Clock(),
        identities=Tokens(prefix="rule"),
    )
    return files, request, report


@pytest.mark.parametrize("operation", ["gain", "bell", "ducking"])
def test_configured_rules_execute_each_shared_tool_and_replay_decisions(tmp_path, operation):
    configured = policy(rule(operation))
    files, request, report = execute(tmp_path, configured)
    assert report.authoritative.sequence == 1 and report.final_run.usage.render_calls == 1, report.final_run
    assert request.provider_binding is None
    directory = tmp_path / "rules-run"
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()}
    snapshot = inspect_context_rules(directory)
    assert snapshot.accepted == report.authoritative
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()} == before
    assert not (directory / "decisions.sqlite").exists()
    if operation == "ducking":
        assert report.authoritative.state.ducking.tracks[0].setting.depth_db == 2.25


def test_public_context_selects_the_configured_role_and_missing_priority_abstains(tmp_path):
    configured = policy(rule(), rule("gain", INTENTS[1], "Kick", "bass-anchor"))
    operations = []
    for i, intent in enumerate(INTENTS):
        _, _, report = execute(tmp_path / str(i), configured, intent)
        actions = [
            event.payload.action.operation
            for event in report.trace.events
            if type(event.payload).__name__ == "AdmittedAction"
        ]
        operations.append(type(actions[0]).__name__ if actions else None)
    assert operations == ["SetTrackDucking", "SetTrackGain", None]


def test_inactive_rule_keeps_state_without_claiming_whole_mix_quality(tmp_path):
    configured = policy(replace(rule(), threshold=MeasuredScalar(2.0, "ratio")))
    _, _, report = execute(tmp_path, configured)
    assert report.final_run.usage.render_calls == 0 and report.authoritative.sequence == 0


def test_conflicting_triggered_rules_abstain_without_hidden_tie_break(tmp_path):
    configured = policy(rule(), rule("gain", rule_id="other"))
    _, _, report = execute(tmp_path, configured)
    assert report.final_run.usage.render_calls == 0


def test_wrong_unit_is_missing_evidence_and_does_not_render(tmp_path):
    configured = policy(replace(rule(), threshold=MeasuredScalar(-1.0, "dBFS")))
    _, _, report = execute(tmp_path, configured)
    assert report.final_run.usage.render_calls == 0


def test_policy_is_exactly_roundtrippable_and_has_no_default_amount():
    configured = policy(rule())
    assert ContextRulePolicy.from_document(configured.document) == configured
    assert replace(configured, calibration_note="different").identity != configured.identity
    with pytest.raises(ValueError):
        ContextRulePolicy.from_document({**configured.document, "engine": "unknown@2"})
    with pytest.raises(ValueError):
        policy()
    with pytest.raises(ValueError):
        replace(rule(), amount_db=True)
    with pytest.raises(ValueError):
        replace(rule(), amount_db=-1)
    with pytest.raises(ValueError):
        ContextRulePolicy.from_document({**configured.document, "private_reference": "forbidden extra"})


def test_changed_policy_refused_on_inspection_without_touching_stores(tmp_path):
    configured = policy(rule())
    execute(tmp_path, configured)
    path = tmp_path / "rules-run/policy.json"
    document = json.loads(path.read_text())
    document["rules"][0]["amount_db"] = 1.5
    path.write_text(json.dumps(document))
    database = tmp_path / "rules-run/run.sqlite"
    before = database.read_bytes()
    with pytest.raises(ValueError, match="binding differs"):
        inspect_context_rules(tmp_path / "rules-run")
    assert database.read_bytes() == before
