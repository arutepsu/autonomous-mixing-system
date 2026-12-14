"""Approved WP1-WP3 contracts on numerical development fixtures, never musical calibration."""

import json
import socket
from dataclasses import replace
from datetime import datetime, timezone

import pytest
from test_claude_decision_maker import received
from test_context_rule_controller import policy, rule
from test_file_audio_analyzer import T1, T2, Clock, Tokens
from test_file_band_spectrum_analyzer import LIMIT
from test_musical_context_runtime import MixedTransport
from test_musical_context_runtime import setup as old_setup
from test_offline_agent_runtime import create

from autonomous_mixing.adapters.dsp_analysis.file_ducking import (
    PROCESSING_ACTIVATION,
    processing_control_definitions_for,
)
from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.core.ports.analysis import validate_analysis_response
from autonomous_mixing.core.records.analysis import AnalysisRequest
from autonomous_mixing.core.records.diagnosis import ProblemFamily
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.musical_context import (
    ConstraintLink,
    ContextFact,
    ContextKind,
    ContextScope,
    ContextStatus,
    GenreFamily,
    GenreStyle,
    MusicalAssertion,
    MusicalPriority,
    MusicalRole,
    ProducerIntent,
    ProjectTempo,
    SectionLabel,
    StructuredMusicalContext,
)
from autonomous_mixing.core.records.observation import AnalysisSpec
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.drivers.context_rules_runtime import inspect_context_rules, run_context_rules
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime, build_offline_components

UTC = datetime(2026, 12, 14, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("network prohibited")

    monkeypatch.setattr(socket.socket, "connect", blocked)


def fact(key, kind, value, tracks=(), **scope):
    return ContextFact(
        key,
        kind,
        ContextStatus.DECLARED,
        ContextScope(tracks, **scope),
        (MusicalAssertion(key + "-assertion", value, "public_producer", UTC),),
    )


def setup(path):
    files, request = old_setup(path)
    context = replace(
        request.configuration.context,
        track_roles=(),
        structured=StructuredMusicalContext(
            (
                fact("genre", ContextKind.GENRE, GenreStyle(GenreFamily.DRUM_AND_BASS, ("Liquid", "Underground"))),
                fact("tempo", ContextKind.TEMPO, ProjectTempo(175.0)),
                fact("bass", ContextKind.ROLE, MusicalRole("Bass"), (T1,)),
                fact("kick", ContextKind.ROLE, MusicalRole("Kick"), (T2,)),
                fact("goal", ContextKind.INTENT, ProducerIntent("retain-anchor", "Keep the declared character.")),
                fact("priority", ContextKind.PRIORITY, MusicalPriority("lead", (T1,)), (T2,)),
            )
        ),
    )
    inputs = {g.track_id: g.input_artifact for g in request.initial_state.processing.track_gains}
    definitions = (
        *request.analysis_definitions,
        *processing_control_definitions_for(
            inputs[T1], inputs[T2], specification=request.configuration.analysis_spec.ref, alignment=request.alignment
        ),
    )
    config = replace(
        request.configuration,
        context=context,
        analysis_spec=AnalysisSpec(
            request.configuration.analysis_spec.ref, tuple(dict.fromkeys(d.selector.metric for d in definitions))
        ),
    )
    return files, replace(request, configuration=config, analysis_definitions=definitions)


class Transport(MixedTransport):
    def send(self, body, **kwargs):
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        # Reuse the old scripted operations, supplying role labels from typed context only in this test double.
        roles = {
            a["value"]["role"]: f["scope"]["tracks"][0]
            for f in packet["musical_context"]["facts"]
            if f["kind"] == "role"
            for a in f["assertions"]
        }
        patched = json.loads(body)
        for track in packet["tracks"]:
            track["role"] = {"value": next(k for k, v in roles.items() if v == track["alias"])}
        patched["messages"][0]["content"] = json.dumps(packet)
        result = super().send(json.dumps(patched).encode(), **kwargs)
        self.calls[-1] = body
        response = json.loads(result.body)["content"][0]["text"]
        document = json.loads(response)
        document.update(
            assessments=[],
            action_basis="exploratory" if "action" in document else "no_action",
            addressed_assessments=[],
            assessment_explanation="Software fixture; no fault diagnosis.",
        )
        return received(json.dumps(document))


def test_context_roundtrips_and_genres_do_not_prescribe_bpm_or_action(tmp_path):
    _, request = setup(tmp_path)
    context = request.configuration.context
    assert decode(encode(context)) == context
    for genre in GenreFamily:
        assert GenreStyle(genre, ("owner-style",)).family is genre
        assert ProjectTempo(91).bpm == 91
        assert ProjectTempo(175).bpm == 175
    assert context.role_candidates("Bass", request.configuration.scope) == (T1,)


def test_role_layers_are_candidates_and_conflicts_are_explicit(tmp_path):
    _, request = setup(tmp_path)
    context = request.configuration.context
    extra = fact("layer", ContextKind.ROLE, MusicalRole("Bass"), (T2,))
    layered = replace(context, structured=StructuredMusicalContext((*context.structured.facts, extra)))
    assert set(layered.role_candidates("Bass")) == {T1, T2}
    conflict = replace(
        extra,
        status=ContextStatus.CONFLICTING,
        assertions=(extra.assertions[0], MusicalAssertion("other", MusicalRole("Lead"), "public_producer", UTC)),
    )
    with pytest.raises(ValueError, match="conflicting"):
        replace(layered, structured=StructuredMusicalContext((conflict,))).role_candidates("Bass")
    unknown = replace(extra, status=ContextStatus.UNKNOWN, assertions=())
    assert decode(encode(unknown)) == unknown


def test_sections_groups_and_frequency_scopes_are_explicit(tmp_path):
    _, request = setup(tmp_path)
    span = request.configuration.scope.time_range
    value = fact("section", ContextKind.SECTION, SectionLabel("drop"), time_range=span)
    assert value.scope.time_range == span
    group = fact("group", ContextKind.PRIORITY, MusicalPriority("preserve"), (T1, T2), group_label="low-end")
    assert group.scope.track_ids == (T1, T2)
    with pytest.raises(ValueError):
        fact("section", ContextKind.SECTION, SectionLabel("drop"))


def test_actual_control_evidence_survives_control_edits_and_repeated_rounds(tmp_path):
    files, request = setup(tmp_path)
    transport = Transport(["gain", "eq", "duck", "keep"])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 3, report.final_run
        assert runtime.evidence.verify_run(report.trace) is None
    packets = [json.loads(json.loads(body)["messages"][0]["content"]) for body in transport.calls]
    assert {p["schema"][1] for p in packets} == {"14"}
    evidence = [
        [o for o in p["observations"] if o["current"] and o["metric"][0] == PROCESSING_ACTIVATION.name][0]
        for p in packets
    ]
    assert len({o["processing_control"]["fixed_input_sha256"] for o in evidence}) == 1
    assert len({o["processing_control"]["gate_sha256"] for o in evidence}) == 1
    assert len({o["processing_control"]["envelope_sha256"] for o in evidence}) == 1
    assert all(p["history"][-1]["controller_assessment"]["action_basis"] == "exploratory" for p in packets[1:])
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.snapshot.accepted == report.authoritative


def test_structured_rules_ignore_note_wording_and_report_their_own_hypotheses(tmp_path):
    files, request = setup(tmp_path)
    configured = policy(replace(rule(), intent_id="retain-anchor", problem_family=ProblemFamily.MASKING))
    configured = type(configured).from_document(configured.document)
    config = replace(
        request.configuration,
        controller=configured.identity,
        budget_limits=replace(
            request.configuration.budget_limits,
            max_decision_calls=1,
            max_attempts=1,
            max_render_calls=1,
            max_recovery_operations=1,
        ),
    )
    request = replace(request, configuration=config)
    report = run_context_rules(
        request=request,
        roots=files.roots,
        directory=tmp_path / "rules",
        policy=configured,
        limits=ProcessingLimits(LIMIT, LIMIT),
        clock=Clock(),
        identities=Tokens(),
    )
    assert report.authoritative.sequence == 1, report.final_run
    entries = [e.payload for e in report.trace.events if type(e.payload).__name__ == "DecisionFeedback"]
    assert entries[0].assessment.addressed_assessment_ids == ("fixture",)
    assert inspect_context_rules(tmp_path / "rules").accepted == report.authoritative


class AssessingTransport(Transport):
    def __init__(self, choices, attack=None):
        super().__init__(choices)
        self.attack = attack

    def send(self, body, **kwargs):
        result = super().send(body, **kwargs)
        document = json.loads(json.loads(result.body)["content"][0]["text"])
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        refs = document["evidence_refs"]
        scope = packet["scope"]
        document["assessments"] = [
            dict(
                id=f"a{i}",
                family=family,
                tracks=scope["tracks"],
                time_range=scope["time_range"],
                frequency_range=None,
                status="controller_hypothesis",
                evidence_refs=refs,
                context_refs=["ctx-0005"],
                interpretation="Scripted controller interpretation.",
                uncertainty="Uncalibrated; not a fault detector.",
            )
            for i, family in enumerate(("masking", "frequency_buildup"))
        ]
        if "action" in document:
            document.update(action_basis="addresses_controller_hypotheses", addressed_assessments=["a0", "a1"])
        if self.attack:
            self.attack(document, packet)
        return received(json.dumps(document))


def test_multiple_controller_assessments_are_linked_and_preserved_in_feedback(tmp_path):
    files, request = setup(tmp_path)
    transport = AssessingTransport(["duck", "keep"])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 1, report.final_run
    last = json.loads(json.loads(transport.calls[-1])["messages"][0]["content"])
    historical = last["history"][0]["controller_assessment"]
    assert historical["historical"] and historical["addressed_assessments"] == ["a0", "a1"]
    assert len(historical["entries"]) == 2


@pytest.mark.parametrize(
    "attack",
    [
        lambda d, p: d["assessments"][0].update(evidence_refs=["obs-unknown"]),
        lambda d, p: d["assessments"][0].update(context_refs=["ctx-unknown"]),
        lambda d, p: d.update(addressed_assessments=["missing"]),
        lambda d, p: d["assessments"][1].update(id="a0"),
        lambda d, p: d["assessments"][0].update(status="calibrated_detection"),
        lambda d, p: d["assessments"][0].update(confidence=0.99),
        lambda d, p: d.update(action_basis="no_action"),
        lambda d, p: d.update(action_basis="exploratory"),
        lambda d, p: d["assessments"][0].update(time_range=[True, 1]),
        lambda d, p: d["assessments"][0].update(time_range=[0, 99999]),
        lambda d, p: d["assessments"][0].update(status="not_assessed"),
    ],
)
def test_assessment_shape_and_reference_attacks_do_not_render(tmp_path, attack):
    files, request = setup(tmp_path)
    transport = AssessingTransport(["duck"], attack)
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 0
        assert report.authoritative.sequence == 0


def test_fixed_control_tampering_stops_before_a_decision(tmp_path):
    files, request = setup(tmp_path)
    control = next(g.input_artifact for g in request.initial_state.processing.track_gains if g.track_id == T2)
    path = files.dirs["inputs"] / control.location
    raw = path.read_bytes()
    path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    transport = Transport(["duck"])
    with create(tmp_path, request, files, transport) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 0
        assert not transport.calls


@pytest.mark.parametrize("attack", ["revision", "profile", "fixed_hash"])
def test_processing_provenance_substitutions_are_refused(tmp_path, attack):
    files, request = setup(tmp_path)
    analyzer, _, _ = build_offline_components(
        request, files.roots, ProcessingLimits(LIMIT, LIMIT), clock=Clock(), identities=Tokens()
    )
    job = AnalysisRequest(
        request.initial_state,
        request.configuration.scope,
        request.configuration.analysis_spec,
        request.analysis_definitions,
        request.root_bindings,
        processing_controls=request.policy.ducking_permissions,
    )
    result = analyzer.analyze(job)
    assert isinstance(result, Success)
    observations = list(result.value.observations)
    index = next(i for i, o in enumerate(observations) if o.processing_control is not None)
    old = observations[index]
    dependency = old.processing_control
    if attack == "revision":
        dependency = replace(dependency, observed_revision=type(dependency.observed_revision)("other"))
    elif attack == "profile":
        dependency = replace(dependency, profile=replace(dependency.profile, attack_s=0.1))
    else:
        dependency = replace(dependency, control_input=replace(dependency.control_input, content_hash="0" * 64))
    observations[index] = replace(old, processing_control=dependency)
    with pytest.raises(ValueError):
        validate_analysis_response(job, replace(result.value, observations=tuple(observations)))


@pytest.mark.parametrize("known", [True, False])
def test_context_constraint_links_cannot_grant_new_authority(tmp_path, known):
    files, request = setup(tmp_path)
    link = fact(
        "constraint",
        ContextKind.CONSTRAINT,
        ConstraintLink(request.policy.reference if known else VersionRef("foreign", "1")),
    )
    context = replace(
        request.configuration.context,
        structured=StructuredMusicalContext((*request.configuration.context.structured.facts, link)),
    )
    request = replace(request, configuration=replace(request.configuration, context=context))
    transport = Transport(["keep"])
    if known:
        with create(tmp_path, request, files, transport) as runtime:
            assert runtime.start().final_run.usage.render_calls == 0
    else:
        with pytest.raises(ValueError, match="constraint reference"):
            create(tmp_path, request, files, transport)
        assert not (tmp_path / "run").exists()
