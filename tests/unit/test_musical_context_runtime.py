"""Shared tool selection and context wiring, using numerical WAV fixtures and scripted responses."""

import hashlib
import json
import socket
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest
from test_claude_decision_maker import received
from test_dynamics_agent_runtime import _setup as ducking_setup
from test_eq_execution import BOUNDS as EQ_BOUNDS
from test_file_audio_analyzer import T1, T2
from test_offline_agent_runtime import Transport, create

from autonomous_mixing.adapters.decision_agent.equalization import MIXED_PROMPT, MIXED_RESPONSE
from autonomous_mixing.adapters.dsp_analysis.file_ducking import current_pair_definitions_for
from autonomous_mixing.core.records.admission import TrackGainPermission
from autonomous_mixing.core.records.capabilities import GainBounds
from autonomous_mixing.core.records.context import AssertionSource, ContextPreference, MusicalContext, TrackRole
from autonomous_mixing.core.records.equalization import TrackEqPermission
from autonomous_mixing.core.records.identifiers import ContextId
from autonomous_mixing.core.records.mix import EqRule
from autonomous_mixing.core.records.observation import AnalysisSpec
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime

INTENTS = (
    "Preserve the Kick's role as the low-end anchor. Treat the Bass as supporting it.",
    "Preserve the Bass's role as the low-end anchor. Treat the Kick as supporting it.",
    "The intended low-end anchor has not been declared; request context if it is needed.",
)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("network forbidden in software checks")

    monkeypatch.setattr(socket.socket, "connect", blocked)


def setup(tmp_path, intent=INTENTS[0]):
    tmp_path.mkdir(parents=True, exist_ok=True)
    files, request = ducking_setup(tmp_path)
    source = AssertionSource("PRIVATE-CONTEXT-REFERENCE", datetime(2026, 10, 19, tzinfo=timezone.utc))
    context = MusicalContext(
        ContextId("public-intent"),
        "1",
        (TrackRole(T1, "Bass", source), TrackRole(T2, "Kick", source)),
        (
            ContextPreference(intent, (T1, T2), source),
            ContextPreference("Style: drum and bass. Tempo: 175 BPM. Unit-test declarations only.", (), source),
        ),
        frozenset(),
    )
    state = request.initial_state
    stems = {a.source_track_ids[0]: a for a in state.audio.artifacts if len(a.source_track_ids) == 1}
    definitions = (
        request.analysis_definitions[0],
        *current_pair_definitions_for(
            stems[T1], stems[T2], specification=request.configuration.analysis_spec.ref, alignment=request.alignment
        ),
    )
    config = request.configuration
    return files, replace(
        request,
        policy=replace(
            request.policy,
            gain_permissions=(TrackGainPermission(T1, -6, 6), TrackGainPermission(T2, -6, 6)),
            eq_permissions=(TrackEqPermission(T1, EQ_BOUNDS), TrackEqPermission(T2, EQ_BOUNDS)),
        ),
        renderer_capabilities=replace(request.renderer_capabilities, gain_bounds=GainBounds(-6, 6), bell_eq=EQ_BOUNDS),
        processing_spec=replace(
            request.processing_spec, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN
        ),
        analysis_definitions=definitions,
        configuration=replace(
            config,
            context=context,
            analysis_spec=AnalysisSpec(
                config.analysis_spec.ref, tuple(dict.fromkeys(d.selector.metric for d in definitions))
            ),
        ),
    )


class MixedTransport(Transport):
    def send(self, body, **kwargs):
        self.calls.append(body)
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        choice = self.choices.pop(0)
        refs = [next(o["alias"] for o in packet["observations"] if o["current"] and "value" in o["result"])]
        if choice == "keep":
            return received(
                json.dumps(dict(type="no_change", rationale="scripted", evidence_refs=refs, explanation="keep"))
            )
        roles = {t["role"]["value"]: t["alias"] for t in packet["tracks"] if t["role"]}
        if choice == "gain":
            action = dict(operation="set_track_gain", track=roles["Kick"], gain_db=-1.0)
        elif choice == "eq":
            action = dict(
                operation="set_track_bell_eq", track=roles["Bass"], centre_frequency_hz=1000.0, gain_db=-2.0, q=1.0
            )
        else:
            pair = packet["actions"]["set_track_ducking"][0]
            action = dict(
                operation="set_track_ducking", track=pair["track"], control_track=pair["control_track"], depth_db=3.0
            )
            if isinstance(choice, dict):
                action.update(choice)
        return received(
            json.dumps(
                dict(
                    type="propose_exploratory_action",
                    action=action,
                    evidence_refs=refs,
                    rationale="scripted",
                    expected_effect="scripted",
                    justification=dict(reasoning="scripted", uncertainty="scripted", assumptions=[], limitations=[]),
                )
            )
        )


def test_context_choices_change_intent_only_with_the_same_tools_and_measurements(tmp_path):
    packets = []
    bodies = []
    for i, intent in enumerate(INTENTS):
        files, request = setup(tmp_path / str(i), intent)
        transport = MixedTransport(["keep"])
        with create(tmp_path / str(i), request, files, transport) as runtime:
            report = runtime.start()
            assert report.final_run.usage.render_calls == 0
            assert (runtime.request.provider_binding.prompt, runtime.request.provider_binding.response_schema) == (
                MIXED_PROMPT,
                MIXED_RESPONSE,
            )
        body = json.loads(transport.calls[0])
        packet = json.loads(body["messages"][0]["content"])
        assert packet["schema"][1] == "13"
        assert set(packet["actions"]) == {
            "protected_tracks",
            "set_track_gain",
            "set_track_bell_eq",
            "set_track_ducking",
        }
        assert packet["producer_preferences"][0]["text"] == intent
        assert b"PRIVATE" not in transport.calls[0] and b"s1.wav" not in transport.calls[0]
        assert len(packet["actions"]["set_track_gain"]) == 2 and len(packet["actions"]["set_track_bell_eq"]) == 2
        packet["producer_preferences"][0]["text"] = "same intent for comparison"
        body["messages"][0]["content"] = "same packet for comparison"
        packets.append(packet)
        bodies.append(body)
    assert packets[0] == packets[1] == packets[2]
    assert bodies[0] == bodies[1] == bodies[2]


def test_one_runtime_executes_gain_eq_and_ducking_with_context_and_reopens(tmp_path):
    files, request = setup(tmp_path)
    before = files.hashes()
    transport = MixedTransport(["gain", "eq", "duck", "keep"])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 3, report.final_run
        assert report.authoritative.sequence == 3
        assert runtime.evidence.verify_run(report.trace) is None
        state = report.authoritative.state
        assert next(g.gain_db for g in state.processing.track_gains if g.track_id == T2) == -1
        assert state.equalization.tracks[0].setting.gain_db == -2
        assert state.ducking.tracks[0].setting.depth_db == 3
    with OfflineAgentRuntime.reopen(tmp_path / "run") as reopened:
        assert reopened.snapshot.accepted == report.authoritative
    assert len(transport.calls) == 4
    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest for path, digest in before.items())
    packets = [json.loads(json.loads(body)["messages"][0]["content"]) for body in transport.calls]
    assert [h["outcome"]["action"]["operation"] for h in packets[-1]["history"]] == [
        "set_track_gain",
        "set_track_bell_eq",
        "set_track_ducking",
    ]
    assert all(p["producer_preferences"][0]["text"] == INTENTS[0] for p in packets)


@pytest.mark.parametrize(
    "reply",
    [
        {"control_track": "foreign"},
        {"depth_db": 6.001},
        {"depth_db": True},
        {"operation": "set_track_pan"},
        {"centre_frequency_hz": 120.0},
    ],
)
def test_mixed_ducking_replies_cannot_bypass_pair_fields_or_bounds(tmp_path, reply):
    files, request = setup(tmp_path)
    transport = MixedTransport([reply])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
    assert report.final_run.usage.render_calls == 0
    assert report.authoritative.sequence == 0 and len(transport.calls) == 1
