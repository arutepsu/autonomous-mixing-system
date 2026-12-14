"""D1 provider packet, strict parsing and real offline render with scripted transport."""

import json
import socket
from dataclasses import replace

import numpy as np
import pytest
import soundfile as sf
from test_claude_decision_maker import received
from test_ducking_admission import BOUNDS, PROFILE, RULE
from test_file_audio_analyzer import T1, T2
from test_offline_agent_runtime import Transport, create, setup

from autonomous_mixing.adapters.decision_agent.dynamics import DYNAMICS_PROMPT, DYNAMICS_RESPONSE
from autonomous_mixing.adapters.dsp_analysis.file_ducking import OPEN_BAND, definitions_for
from autonomous_mixing.core.records.ducking import TrackDuckingPermission
from autonomous_mixing.core.records.observation import AnalysisSpec
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.termination import TerminationReason
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime


@pytest.fixture(autouse=True)
def forbid_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("D1 regression must remain offline")

    monkeypatch.setattr(socket.socket, "connect", blocked)


def _setup(tmp_path, *, ceiling=-1.0, cancelling_control=False):
    files, request = setup(tmp_path, ceiling=ceiling)
    target, _ = sf.read(files.dirs["inputs"] / "s1.wav", dtype="float64", always_2d=True)
    control = np.zeros_like(target)
    control[8000:24000] = 0.25
    if cancelling_control:
        control = -0.95 * target
    files.s2 = files.write("inputs", "s2", (T2,), control)
    files.mix = files.write("outputs", "mix", (T1, T2), target + control, files.mix.kind)
    state = files.state_of((files.s1, files.s2, files.mix))
    state = replace(state, snapshot=replace(state.snapshot, tracks=tuple(
        replace(track, name=f"PRIVATE-CASE-REFERENCE-{i}") for i, track in enumerate(state.snapshot.tracks)
    )))  # fmt: skip
    profile = replace(PROFILE, profile_id="PRIVATE-PROFILE-CASE-REFERENCE", centre_frequency_hz=1000)
    definitions = (
        request.analysis_definitions[0],
        *definitions_for(
            files.s1, files.s2, specification=request.configuration.analysis_spec.ref, alignment=request.alignment
        ),
    )
    return files, replace(
        request,
        initial_state=state,
        policy=replace(
            request.policy,
            gain_permissions=(),
            eq_permissions=(),
            ducking_permissions=(TrackDuckingPermission(T1, T2, profile, BOUNDS),),
        ),  # fmt: skip
        renderer_capabilities=replace(request.renderer_capabilities, gain_bounds=None, bell_eq=None, ducking=BOUNDS),
        processing_spec=replace(request.processing_spec, eq_rule=None, ducking_rule=RULE),
        analysis_definitions=definitions,
        configuration=replace(
            request.configuration,
            analysis_spec=AnalysisSpec(
                request.configuration.analysis_spec.ref, tuple(d.selector.metric for d in definitions)
            ),
        ),
    )


class ScriptedDynamics(Transport):
    def send(self, body, **kwargs):
        self.calls.append(body)
        p = json.loads(json.loads(body)["messages"][0]["content"])
        if self.choices:
            choice = self.choices.pop(0)
        else:
            raise AssertionError("unexpected scripted provider call")
        refs = [next(o["alias"] for o in p["observations"] if o["current"] and "value" in o["result"])]
        if choice == "invalid":
            return received("invalid-json")
        if choice == "abstain":
            return received(
                json.dumps(
                    dict(
                        type="abstain",
                        rationale="scripted",
                        evidence_refs=refs,
                        reason="insufficient_evidence",
                        requested_context=[],
                    )
                )
            )
        if choice == "keep":
            return received(
                json.dumps(dict(type="no_change", rationale="scripted", explanation="keep", evidence_refs=refs))
            )
        (pair,) = p["actions"]["set_track_ducking"]
        action = dict(
            operation="set_track_ducking",
            track=pair["track"],
            control_track=pair["control_track"],
            depth_db=3.0 if isinstance(choice, dict) else choice,
        )
        if isinstance(choice, dict):
            action.update(choice)
        return received(json.dumps(dict(
            type="propose_exploratory_action", action=action, evidence_refs=refs, expected_effect="scripted",
            rationale="scripted", justification=dict(reasoning="scripted", uncertainty="scripted", assumptions=[], limitations=[]),
        )))  # fmt: skip


def test_dynamics_applies_clears_and_records_depth_and_reopens(tmp_path):
    files, request = _setup(tmp_path)
    transport = ScriptedDynamics([3.125, 0.0, 0.0])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        binding = runtime.request.provider_binding
        assert (binding.prompt, binding.response_schema) == (DYNAMICS_PROMPT, DYNAMICS_RESPONSE)
        assert report.authoritative.sequence == 2, report.final_run
        assert report.authoritative.state.ducking is None
        assert report.final_run.termination_reason is TerminationReason.EXPLORATORY_DUCKING_UNCHANGED
        assert report.final_run.usage.render_calls == 2
        assert runtime.evidence.verify_run(report.trace) is None
    with OfflineAgentRuntime.reopen(tmp_path / "run") as reopened:
        assert reopened.snapshot.accepted == report.authoritative
        with pytest.raises(ValueError, match="cannot be started"):
            reopened.start()
    assert len(transport.calls) == 3
    packets = [json.loads(json.loads(body)["messages"][0]["content"]) for body in transport.calls]
    assert set(packets[0]["actions"]) == {"protected_tracks", "set_track_ducking"}
    assert packets[1]["history"][0]["outcome"]["action"]["depth_db"] == 3.125
    assert packets[1]["ducking"]["current_depth_db"] == 3.125
    assert all(
        b"PRIVATE-CASE-REFERENCE" not in body and b"PRIVATE-PROFILE" not in body and b"s1.wav" not in body
        for body in transport.calls
    )
    values = [
        next(o["result"]["value"] for o in packet["observations"] if o["metric"] == [OPEN_BAND.name, OPEN_BAND.version])
        for packet in packets
    ]
    assert values[1] < values[0] == values[2]


@pytest.mark.parametrize(
    "reply",
    [
        True,
        False,
        None,
        -0.001,
        "3.0",
        float("nan"),
        6.01,
        float("inf"),
        "invalid",
        {"operation": "set_track_gain"},
        {"operation": "set_track_bell_eq"},
        {"control_track": "foreign"},
        {"track": "foreign"},
        {"gain_db": -1},
        {"attack_s": 0.1},
        {"profile": "foreign"},
    ],
)
def test_dynamics_rejects_malformed_foreign_and_out_of_bound_answers(tmp_path, reply):
    files, request = _setup(tmp_path)
    transport = ScriptedDynamics([reply])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 0
        assert report.authoritative.sequence == 0
    assert len(transport.calls) == 1


def test_dynamics_keeps_retained_depth_when_decision_budget_ends(tmp_path):
    files, request = _setup(tmp_path)
    config = request.configuration
    request = replace(
        request, configuration=replace(config, budget_limits=replace(config.budget_limits, max_decision_calls=1))
    )
    with create(tmp_path, request, files, ScriptedDynamics([3.0])) as runtime:
        report = runtime.start()
    assert report.final_run.termination_reason is TerminationReason.DECISION_CALL_LIMIT
    assert report.authoritative.state.ducking.tracks[0].setting.depth_db == 3.0


def test_dynamics_detects_tampered_control_before_provider_dispatch(tmp_path):
    files, request = _setup(tmp_path)
    transport = ScriptedDynamics([])
    path = files.dirs["inputs"] / "s2.wav"
    path.write_bytes(path.read_bytes() + b"tampered")
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
    assert report.final_run.usage.render_calls == 0
    assert report.final_run.final_project_state is FinalProjectState.UNKNOWN
    assert not transport.calls


def test_dynamics_guard_rejection_restores_the_original_reference(tmp_path):
    files, request = _setup(tmp_path, ceiling=-32.0, cancelling_control=True)
    transport = ScriptedDynamics([6.0])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
    assert report.final_run.usage.render_calls == 1, report.final_run
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED
    assert report.authoritative.state == request.initial_state
    assert report.authoritative.sequence == 0
    assert len(transport.calls) == 1


@pytest.mark.parametrize("choice", ["keep", "abstain", 0.0])
def test_dynamics_normal_stop_choices_do_not_render(tmp_path, choice):
    files, request = _setup(tmp_path)
    transport = ScriptedDynamics([choice])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        assert report.authoritative.state == request.initial_state
        assert report.final_run.usage.render_calls == 0
        assert runtime.evidence.verify_run(report.trace) is None
    assert len(transport.calls) == 1


def test_unbound_retained_pair_refused_before_any_run_store_or_provider(tmp_path):
    from autonomous_mixing.core.records.ducking import DuckingSetting, ProjectDuckingState, TrackDuckingState

    files, request = _setup(tmp_path)
    (permission,) = request.policy.ducking_permissions
    state = request.initial_state
    wrong = ProjectDuckingState(
        state.project_id,
        state.revision,
        (TrackDuckingState(permission.control_track_id, DuckingSetting(permission.target_track_id, 2.0)),),
    )
    request = replace(request, initial_state=replace(state, ducking=wrong))
    transport = ScriptedDynamics(["keep"])
    with pytest.raises(ValueError, match="pair"):
        create(tmp_path, request, files, transport)
    assert transport.calls == [] and not (tmp_path / "run").exists()


def test_dynamics_retained_pair_must_also_match_at_packet_projection(tmp_path):
    from autonomous_mixing.adapters.decision_agent.dynamics import dynamics_interface_of
    from autonomous_mixing.core.records.ducking import DuckingSetting, ProjectDuckingState, TrackDuckingState

    files, request = _setup(tmp_path)
    context = dynamics_interface_of(request)
    (pair,) = request.policy.ducking_permissions
    state = request.initial_state
    wrong = ProjectDuckingState(
        state.project_id,
        state.revision,
        (TrackDuckingState(pair.control_track_id, DuckingSetting(pair.target_track_id, 2.0)),),
    )
    with pytest.raises(ValueError, match="pair"):
        context.validate_state(replace(state, ducking=wrong))


def test_dynamics_create_and_reopen_do_not_construct_provider_transport(tmp_path):
    from test_offline_agent_runtime import LIMIT, Clock, Tokens

    from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits

    files, request = _setup(tmp_path)
    transport = ScriptedDynamics([])
    factories = []

    def factory(config, key):
        factories.append(True)
        raise AssertionError("transport must not be constructed")

    with OfflineAgentRuntime.create(
        request=request,
        roots=files.roots,
        directory=tmp_path / "run",
        provider_config=transport.config,
        api_key="unit-secret-only",
        limits=ProcessingLimits(LIMIT, LIMIT),
        max_audit_record_bytes=2 << 20,
        clock=Clock(),
        identities=Tokens(prefix="dynamics"),
        provider_transport_factory=factory,
    ):
        pass
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.classification == "not_started"
        with pytest.raises(ValueError, match="cannot be started"):
            runtime.start()
    assert factories == [] and transport.calls == []
