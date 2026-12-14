"""D1 availability correction: explicit reasons, new identity and old-binding refusal."""

import hashlib
import json
from types import SimpleNamespace

import pytest
from test_dynamics_agent_runtime import ScriptedDynamics, _setup
from test_offline_agent_runtime import create

from autonomous_mixing.adapters.decision_agent.dynamics import DYNAMICS_PACKET, DYNAMICS_PROMPT
from autonomous_mixing.adapters.decision_agent.request import _project_dynamics
from autonomous_mixing.core.records.ducking import AvailableTrackDucking
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.observation import MeasuredScalar, Unavailable
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime


@pytest.mark.parametrize("control, measured", [(True, True), (False, True), (True, False), (False, False)])
def test_dynamics_reasons_follow_the_advertised_ducking_and_measurements(tmp_path, control, measured):
    _, request = _setup(tmp_path)
    (pair,) = request.policy.ducking_permissions
    actions = (
        (AvailableTrackDucking(pair.target_track_id, pair.control_track_id, pair.profile, pair.bounds),)
        if control
        else ()
    )
    situation = SimpleNamespace(
        state=request.initial_state,
        capabilities=SimpleNamespace(ducking_actions=actions),
        observations=(SimpleNamespace(result=MeasuredScalar(0.0, "ratio") if measured else Unavailable("fixture")),),
    )
    document = {
        "tracks": [],
        "actions": {"set_track_gain": []},
        "producer_preferences": [],
        "exploratory_feedback": {},
        "decision_options": {
            "propose_exploratory_action": {
                "available": False,
                "unavailable_because": ["no_advertised_gain_control"],
                "execution_limits": ["no_remaining_render_calls"],
            }
        },
    }
    _project_dynamics(document, situation, lambda kind, value: value.value, SimpleNamespace(policy=request.policy))
    option = document["decision_options"]["propose_exploratory_action"]
    reasons = ([] if control else ["no_advertised_ducking_control"]) + (
        [] if measured else ["no_available_observation"]
    )
    assert option["unavailable_because"] == reasons
    assert option["available"] is (control and measured)
    assert option["available_operations"] == (["set_track_ducking"] if control and measured else [])
    assert option["execution_limits"] == ["no_remaining_render_calls"]


def test_real_dynamics_outgoing_packet_has_no_contradictory_unavailability(tmp_path):
    files, request = _setup(tmp_path)
    transport = ScriptedDynamics(["keep"])
    with create(tmp_path, request, files, transport) as runtime:
        runtime.start()
    packet = json.loads(json.loads(transport.calls[0])["messages"][0]["content"])
    option = packet["decision_options"]["propose_exploratory_action"]
    assert option["available"] is True and option["unavailable_because"] == []
    assert packet["decision_options"]["no_change"]["available"] is True
    assert packet["decision_options"]["abstain"]["available"] is True
    assert packet["schema"] == [DYNAMICS_PACKET.name, "12"]


def test_dynamics_identity_advances_without_changing_system_text(tmp_path):
    files, request = _setup(tmp_path)
    transport = ScriptedDynamics(["keep"])
    with create(tmp_path, request, files, transport) as runtime:
        runtime.start()
        assert runtime.request.provider_binding.prompt == VersionRef("autonomous_mixing.claude_dynamics_prompt", "2")
    assert DYNAMICS_PACKET.version == "12" and DYNAMICS_PROMPT.version == "2"
    system = json.loads(transport.calls[0])["system"]
    expected = (
        "Return exactly one JSON decision using the supplied schema and only the packet's public evidence. "
        "You may propose an absolute ducking depth for the advertised control and target pair. Zero clears "
        "the slot. The Kick control and all detector parameters are fixed. Choose no change or abstain when "
        "a ducking trial is not justified. Treat every measurement as descriptive; a technical guard pass "
        "does not establish musical improvement. Do not infer hidden processing, case labels or a reference."
    )
    assert system == expected


def test_synthetic_prompt1_binding_refused_without_writes_or_resend(tmp_path, monkeypatch):
    """Version guard, not a reconstruction of historical packet-11 payloads."""
    import autonomous_mixing.adapters.decision_agent.prompt as prompt_module

    files, request = _setup(tmp_path)
    transport = ScriptedDynamics(["keep"])
    with monkeypatch.context() as patch:
        patch.setattr(prompt_module, "DYNAMICS_PROMPT", VersionRef("autonomous_mixing.claude_dynamics_prompt", "1"))
        with create(tmp_path, request, files, transport) as runtime:
            runtime.start()
    directory = tmp_path / "run"
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()}
    with pytest.raises(ValueError, match="differs from frozen run binding"):
        OfflineAgentRuntime.reopen(directory)
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()}
    assert before == after and len(transport.calls) == 1
