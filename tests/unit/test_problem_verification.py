"""Problem-specific verification on numerical fixtures only; no musical calibration or network."""

import json
import socket
from dataclasses import replace

import pytest
from test_claude_decision_maker import received
from test_file_audio_analyzer import SAMPLE_RMS_DBFS, T1
from test_file_audio_analyzer import job as level_job
from test_file_band_spectrum_analyzer import FULL
from test_offline_agent_runtime import Transport, create
from test_offline_agent_runtime import setup as legacy_setup

from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.core.records.decision import ProposeVerificationAction
from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId
from autonomous_mixing.core.records.observation import AnalysisSpec, MeasuredScalar
from autonomous_mixing.core.records.verification import (
    BaselineReference,
    BoundProblemFeedbackCriteria,
    ComparisonOperator,
    DeltaGuard,
    ImprovementCondition,
    ImprovementDirection,
    TargetCondition,
    TargetProgressBinding,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement
from autonomous_mixing.drivers.offline_runtime import OfflineAgentRuntime


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("network prohibited")

    monkeypatch.setattr(socket.socket, "connect", blocked)


def setup(path, *, target=-20.0, minimum=0.25, preserve=10.0):
    f, r = legacy_setup(path)
    level = level_job(SAMPLE_RMS_DBFS, f.s1, FULL)
    criteria = BoundProblemFeedbackCriteria(
        CriteriaId("public-task"),
        "1",
        (
            TargetCondition(
                ConditionId("target"), level.selector, ComparisonOperator.LE, MeasuredScalar(target, "dBFS")
            ),
        ),
        (
            ImprovementCondition(
                ConditionId("improve"), level.selector, ImprovementDirection.LOWER, MeasuredScalar(minimum, "dBFS")
            ),
        ),
        (
            *r.configuration.criteria.guards,
            DeltaGuard(
                ConditionId("preserve"), level.selector, BaselineReference.INITIAL, MeasuredScalar(preserve, "dBFS")
            ),
        ),
        (TargetProgressBinding(ConditionId("target"), (ConditionId("improve"),), (ConditionId("preserve"),)),),
    )
    definitions = (*r.analysis_definitions, level)
    config = replace(
        r.configuration,
        criteria=criteria,
        analysis_spec=AnalysisSpec(
            r.configuration.analysis_spec.ref, tuple(dict.fromkeys(d.selector.metric for d in definitions))
        ),
    )
    return f, replace(
        r,
        configuration=config,
        analysis_definitions=definitions,
        measurements=(
            *r.measurements,
            *(ConditionMeasurement(ConditionId(n), level) for n in ("target", "improve", "preserve")),
        ),
    )


class TaskTransport(Transport):
    def send(self, body, **kwargs):
        reply = super().send(body, **kwargs)
        doc = json.loads(reply.body)["content"][0]["text"]
        if doc == "invalid-json":
            return reply
        doc = json.loads(doc)
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        if doc["type"] == "propose_exploratory_action":
            doc["type"] = "propose_verification_action"
            doc["verification_targets"] = [packet["criteria"]["targets"][0]["alias"]]
            doc["evidence_refs"] = [o["alias"] for o in packet["observations"] if o["current"]]
        doc.update(
            assessments=[],
            action_basis="exploratory" if "action" in doc else "no_action",
            addressed_assessments=[],
            assessment_explanation="Numerical task fixture, not a diagnosis.",
        )
        return received(json.dumps(doc))


def test_problem_mode_keeps_legacy_encoding_and_requires_all_contract_parts(tmp_path):
    _, r = setup(tmp_path)
    assert decode(encode(r)) == r
    for field in ("targets", "improvements", "guards"):
        with pytest.raises(ValueError):
            replace(r.configuration.criteria, **{field: ()})


def test_initial_target_met_stops_without_provider(tmp_path):
    f, r = setup(tmp_path, target=0)
    t = TaskTransport([])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.termination_reason.value == "initial_criteria_met"
    assert not t.calls


def test_partial_improvement_iterates_then_target_stops_and_reopens(tmp_path):
    f, r = setup(tmp_path)
    t = TaskTransport([("set_track_gain", -1), ("set_track_gain", -6)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 2, report.final_run
        assert any(
            isinstance(e.payload.outcome.decision.outcome, ProposeVerificationAction)
            for e in report.trace.events
            if type(e.payload).__name__ == "OperationObserved"
            and type(e.payload.outcome).__name__ == "DecisionResponse"
        )
        assert report.final_run.termination_reason.value == "candidate_criteria_met"
        assert runtime.evidence.verify_run(report.trace) is None
        details = runtime.verification_report
        assert details[-1]["target_status"] == "satisfied"
        assert details[-1]["improvement_status"] == "pass"
        assert details[-1]["preservation_status"] == "pass"
    assert len(t.calls) == 2
    for body in t.calls:
        packet = json.loads(json.loads(body)["messages"][0]["content"])
        assert packet["schema"][1] == "16"
        assert packet["problem_verification"]["retention"] == "declared_target_improvement_and_guards"
        assert not packet["decision_options"]["propose_exploratory_action"]["available"]
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.snapshot.accepted == report.authoritative
        assert runtime.verification_report == details
        with pytest.raises(ValueError):
            runtime.start()
    assert len(t.calls) == 2


@pytest.mark.parametrize("minimum,preserve", [(10.0, 10.0), (0.25, 0.1)])
def test_failed_improvement_or_preservation_restores_and_stops(tmp_path, minimum, preserve):
    f, r = setup(tmp_path, minimum=minimum, preserve=preserve)
    t = TaskTransport([("set_track_gain", -1)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 0, report.final_run
        assert report.final_run.final_project_state.value == "restored_to_last_accepted"
        assert runtime.verification_report[-1]["retained"] is False
    assert len(t.calls) == 1


@pytest.mark.parametrize("choice", ["no_change", "abstain", "invalid"])
def test_no_change_abstention_invalid_output_do_not_claim_success(tmp_path, choice):
    f, r = setup(tmp_path)
    t = TaskTransport([choice])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 0
        assert report.final_run.usage.render_calls == 0
        assert runtime.verification_report[0]["target_status"] == "unmet"


def test_exact_noop_stops_without_render(tmp_path):
    f, r = setup(tmp_path)
    t = TaskTransport([("set_track_gain", 0)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 0
        assert report.authoritative.sequence == 0


def test_target_satisfaction_is_separate_from_minimum_delta(tmp_path):
    f, r = setup(tmp_path, target=-18, minimum=10)
    t = TaskTransport([("set_track_gain", -1)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.termination_reason.value == "candidate_criteria_met", report.final_run
        row = runtime.verification_report[-1]
        assert row["target_status"] == "satisfied" and row["improvement_status"] == "fail"


def test_corrupt_input_has_no_provider_send(tmp_path):
    f, r = setup(tmp_path)
    path = f.dirs["inputs"] / f.s1.location
    path.write_bytes(b"corrupt")
    t = TaskTransport([])
    with create(tmp_path, r, f, t) as runtime:
        assert runtime.start().final_run.usage.render_calls == 0
    assert not t.calls


@pytest.mark.parametrize("attack", ["unknown", "guard", "empty", "duplicate", "wrong_evidence", "legacy_type"])
def test_invalid_target_contract_replies_never_render(tmp_path, attack):
    class Bad(TaskTransport):
        def send(self, body, **kwargs):
            reply = super().send(body, **kwargs)
            doc = json.loads(json.loads(reply.body)["content"][0]["text"])
            packet = json.loads(json.loads(body)["messages"][0]["content"])
            if attack == "unknown":
                doc["verification_targets"] = ["cond-unknown"]
            elif attack == "guard":
                doc["verification_targets"] = [packet["criteria"]["guards"][0]["alias"]]
            elif attack == "empty":
                doc["verification_targets"] = []
            elif attack == "duplicate":
                doc["verification_targets"] *= 2
            elif attack == "wrong_evidence":
                doc["evidence_refs"] = [
                    next(
                        o["alias"]
                        for o in packet["observations"]
                        if o["current"] and o["metric"][0] != SAMPLE_RMS_DBFS.name
                    )
                ]
            else:
                doc["type"] = "propose_exploratory_action"
                del doc["verification_targets"]
            return received(json.dumps(doc))

    f, r = setup(tmp_path)
    t = Bad([("set_track_gain", -1)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 0
        assert report.authoritative.sequence == 0


@pytest.mark.parametrize("limit", ["max_attempts", "max_render_calls", "max_decision_calls"])
def test_problem_mode_reuses_existing_budgets(tmp_path, limit):
    f, r = setup(tmp_path)
    r = replace(
        r, configuration=replace(r.configuration, budget_limits=replace(r.configuration.budget_limits, **{limit: 0}))
    )
    t = TaskTransport([("set_track_gain", -1)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 0
        assert report.authoritative.sequence == 0
        assert report.final_run.termination_reason.value.endswith("limit")


def test_fresh_unavailable_target_evidence_is_inconclusive_and_restored(tmp_path, monkeypatch):
    import autonomous_mixing.drivers.offline_runtime as module
    from autonomous_mixing.core.records.observation import Unavailable
    from autonomous_mixing.core.records.results import Success

    original = module.build_offline_components

    def components(*args, **kwargs):
        analyzer, renderer, inspector = original(*args, **kwargs)

        class WithUnavailable:
            def analyze(self, job):
                result = analyzer.analyze(job)
                if isinstance(result, Success) and job.state.revision != r.initial_state.revision:
                    return Success(
                        replace(
                            result.value,
                            observations=tuple(
                                replace(o, result=Unavailable("fixture domain lost"))
                                if o.metric == SAMPLE_RMS_DBFS
                                else o
                                for o in result.value.observations
                            ),
                        )
                    )
                return result

        return WithUnavailable(), renderer, inspector

    f, r = setup(tmp_path)
    monkeypatch.setattr(module, "build_offline_components", components)
    t = TaskTransport([("set_track_gain", -1)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 0
        assert report.final_run.final_project_state.value == "restored_to_last_accepted"
        assert report.final_run.termination_reason.value == "verification_inconclusive"
        assert runtime.verification_report[-1]["improvement_status"] == "insufficient_evidence"
        assert runtime.verification_report[-1]["target_status"] == "unknown"


def test_partial_then_failed_candidate_keeps_last_accepted_state(tmp_path):
    f, r = setup(tmp_path, preserve=2)
    t = TaskTransport([("set_track_gain", -1), ("set_track_gain", -6)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 1
        assert next(g.gain_db for g in report.authoritative.state.processing.track_gains if g.track_id == T1) == -1
        assert runtime.verification_report[-1]["target_status"] == "satisfied"
        assert runtime.verification_report[-1]["preservation_status"] == "fail"
        assert runtime.verification_report[-1]["retained"] is False
    assert len(t.calls) == 2


def test_small_steps_cross_initial_limit_but_pass_attempt_guard_and_reopen(tmp_path):
    f, r = setup(tmp_path, target=-100, preserve=2)
    base = r.configuration.criteria
    step = DeltaGuard(
        ConditionId("step"), base.targets[0].selector, BaselineReference.ATTEMPT, MeasuredScalar(1, "dBFS")
    )
    r = replace(
        r,
        configuration=replace(r.configuration, criteria=replace(base, guards=(*base.guards, step))),
        measurements=(*r.measurements, ConditionMeasurement(step.condition_id, r.measurements[-1].definition)),
    )
    t = TaskTransport([("set_track_gain", -0.75), ("set_track_gain", -1.5), ("set_track_gain", -2.25)])
    with create(tmp_path, r, f, t) as runtime:
        result = runtime.start()
        rows = runtime.verification_report
        assert result.authoritative.sequence == 2
        assert next(g.gain_db for g in result.authoritative.state.processing.track_gains if g.track_id == T1) == -1.5
        checks = {c["condition_id"]: c["status"] for c in rows[-1]["checks"]}
        assert checks["step"] == "pass"
        assert checks["preserve"] == "fail"
        assert [row["retained"] for row in rows] == [False, True, True, False]
        assert result.final_run.final_project_state.value == "restored_to_last_accepted"
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.verification_report == rows
        assert runtime.snapshot.accepted == result.authoritative
    assert len(t.calls) == 3


def test_bell_action_is_measured_instead_of_assuming_a_direction(tmp_path):
    f, r = setup(tmp_path)
    t = TaskTransport([("set_track_bell_eq", -6), "no_change"])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.usage.render_calls == 1
        assert runtime.verification_report[-1]["execution_status"] == "candidate_ready"
        assert runtime.verification_report[-1]["improvement_status"] == "pass"


def test_problem_mode_does_not_change_legacy_mode_labels(tmp_path):
    f, r = legacy_setup(tmp_path)
    t = Transport(["no_change"])
    with create(tmp_path, r, f, t) as runtime:
        runtime.start()
    packet = json.loads(json.loads(t.calls[0])["messages"][0]["content"])
    assert packet["schema"][1] == "9"
    assert "problem_verification" not in packet
    assert packet["exploratory_feedback"]["retention"] == "technical_only"


def test_rule_controller_uses_same_problem_criteria_and_inspection(tmp_path):
    from test_context_rule_controller import policy, rule
    from test_contextual_increment import setup as mixed_setup
    from test_file_audio_analyzer import Clock, Tokens
    from test_file_band_spectrum_analyzer import LIMIT

    from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
    from autonomous_mixing.drivers.context_rules_runtime import inspect_context_rules, run_context_rules

    f, r = mixed_setup(tmp_path)
    stem = next(g.input_artifact for g in r.initial_state.processing.track_gains if g.track_id == T1)
    level = level_job(SAMPLE_RMS_DBFS, stem, r.configuration.scope.time_range)
    criteria = BoundProblemFeedbackCriteria(
        CriteriaId("fixture-task"),
        "1",
        (TargetCondition(ConditionId("target"), level.selector, ComparisonOperator.LE, MeasuredScalar(-100, "dBFS")),),
        (
            ImprovementCondition(
                ConditionId("improve"), level.selector, ImprovementDirection.LOWER, MeasuredScalar(0.000001, "dBFS")
            ),
        ),
        r.configuration.criteria.guards,
        (TargetProgressBinding(ConditionId("target"), (ConditionId("improve"),), ()),),
    )
    configured = policy(replace(rule("gain"), intent_id="retain-anchor"))
    defs = (*r.analysis_definitions, level)
    config = replace(
        r.configuration,
        criteria=criteria,
        controller=configured.identity,
        budget_limits=replace(r.configuration.budget_limits, max_decision_calls=1, max_attempts=1, max_render_calls=1),
        analysis_spec=AnalysisSpec(
            r.configuration.analysis_spec.ref, tuple(dict.fromkeys(d.selector.metric for d in defs))
        ),
    )
    r = replace(
        r,
        configuration=config,
        analysis_definitions=defs,
        measurements=(
            *r.measurements,
            ConditionMeasurement(ConditionId("target"), level),
            ConditionMeasurement(ConditionId("improve"), level),
        ),
    )
    directory = tmp_path / "rules"
    report = run_context_rules(
        request=r,
        roots=f.roots,
        directory=directory,
        policy=configured,
        limits=ProcessingLimits(LIMIT, LIMIT),
        clock=Clock(),
        identities=Tokens(),
    )
    assert report.authoritative.sequence == 1, report.final_run
    assert inspect_context_rules(directory).accepted == report.authoritative


def test_ducking_uses_fixed_control_measurements_for_explicit_verification(tmp_path):
    from test_contextual_increment import setup as mixed_setup

    from autonomous_mixing.adapters.dsp_analysis.file_ducking import PROCESSING_OPEN_BAND

    class Duck(TaskTransport):
        def send(self, body, **kwargs):
            reply = super().send(body, **kwargs)
            doc = json.loads(json.loads(reply.body)["content"][0]["text"])
            if "action" in doc:
                packet = json.loads(json.loads(body)["messages"][0]["content"])
                offered = packet["actions"]["set_track_ducking"][0]
                doc["action"] = dict(
                    operation="set_track_ducking",
                    track=offered["track"],
                    control_track=offered["control_track"],
                    depth_db=2.0,
                )
            return received(json.dumps(doc))

    f, r = mixed_setup(tmp_path)
    level = next(d for d in r.analysis_definitions if d.selector.metric == PROCESSING_OPEN_BAND)
    criteria = BoundProblemFeedbackCriteria(
        CriteriaId("conditional-task"),
        "1",
        (TargetCondition(ConditionId("target"), level.selector, ComparisonOperator.LE, MeasuredScalar(-100, "dBFS")),),
        (
            ImprovementCondition(
                ConditionId("improve"), level.selector, ImprovementDirection.LOWER, MeasuredScalar(0.000001, "dBFS")
            ),
        ),
        r.configuration.criteria.guards,
        (TargetProgressBinding(ConditionId("target"), (ConditionId("improve"),), ()),),
    )
    r = replace(
        r,
        configuration=replace(r.configuration, criteria=criteria),
        measurements=(
            *r.measurements,
            ConditionMeasurement(ConditionId("target"), level),
            ConditionMeasurement(ConditionId("improve"), level),
        ),
    )
    t = Duck([("set_track_gain", 0), "no_change"])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 1, report.final_run
        assert report.final_run.usage.render_calls == 1
        assert runtime.verification_report[-1]["improvement_status"] == "pass"
        assert runtime.verification_report[-1]["target_status"] == "unmet"
        details = runtime.verification_report
    with OfflineAgentRuntime.reopen(tmp_path / "run") as runtime:
        assert runtime.verification_report == details
    assert len(t.calls) == 2


def test_unknown_initial_target_never_constructs_a_provider_send(tmp_path, monkeypatch):
    import autonomous_mixing.drivers.offline_runtime as module
    from autonomous_mixing.core.records.observation import Unavailable
    from autonomous_mixing.core.records.results import Success

    original = module.build_offline_components

    def components(*args, **kwargs):
        analyzer, renderer, inspector = original(*args, **kwargs)

        class WithUnavailable:
            def analyze(self, job):
                result = analyzer.analyze(job)
                if isinstance(result, Success):
                    return Success(
                        replace(
                            result.value,
                            observations=tuple(
                                replace(o, result=Unavailable("fixture domain unavailable"))
                                if o.metric == SAMPLE_RMS_DBFS
                                else o
                                for o in result.value.observations
                            ),
                        )
                    )
                return result

        return WithUnavailable(), renderer, inspector

    f, r = setup(tmp_path)
    monkeypatch.setattr(module, "build_offline_components", components)
    t = TaskTransport([])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.final_run.termination_reason.value == "initial_assessment_inconclusive"
    assert not t.calls


def test_invented_target_unit_is_not_current_available_evidence(tmp_path):
    from autonomous_mixing.core.ports.decision import validate_decision_response
    from autonomous_mixing.core.records.decision import DecisionResponse

    f, r = setup(tmp_path)
    t = TaskTransport([("set_track_gain", -6)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
    intents = {e.event_id: e.payload for e in report.trace.events if type(e.payload).__name__ == "DispatchIntent"}
    response = next(
        e.payload
        for e in report.trace.events
        if type(e.payload).__name__ == "OperationObserved" and isinstance(e.payload.outcome, DecisionResponse)
    )
    situation = intents[response.intent_id].request
    changed = replace(
        situation,
        observations=tuple(
            replace(o, result=MeasuredScalar(o.result.value, "foreign-unit")) if o.metric == SAMPLE_RMS_DBFS else o
            for o in situation.observations
        ),
    )
    with pytest.raises(ValueError, match="current target evidence"):
        validate_decision_response(changed, response.outcome)


@pytest.mark.parametrize("status", ["failed", "uncertain"])
def test_execution_failure_is_not_reported_as_verified_improvement(tmp_path, monkeypatch, status):
    import autonomous_mixing.drivers.offline_runtime as module
    from autonomous_mixing.core.records.actions import ExecutionIssue, ExecutionStatus
    from autonomous_mixing.core.records.rendering import RenderFailure

    original = module.build_offline_components

    def components(*args, **kwargs):
        analyzer, renderer, inspector = original(*args, **kwargs)

        class Failed:
            def process(self, job):
                return RenderFailure(ExecutionStatus(status), ExecutionIssue("fixture", "scripted failure"))

        return analyzer, Failed(), inspector

    f, r = setup(tmp_path)
    monkeypatch.setattr(module, "build_offline_components", components)
    t = TaskTransport([("set_track_gain", -1)])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        assert report.authoritative.sequence == 0
        row = runtime.verification_report[-1]
        assert row["execution_status"] == status
        assert row["verdict"] == "not_assessed"
        assert row["improvement_status"] == "insufficient_evidence"
        assert row["retained"] is False


def test_verification_summary_refuses_a_result_inconsistent_with_recorded_inputs(tmp_path):
    from autonomous_mixing.core.records.verification import VerificationResult
    from autonomous_mixing.drivers.offline_runtime import verification_report_of

    f, r = setup(tmp_path)
    t = TaskTransport(["no_change"])
    with create(tmp_path, r, f, t) as runtime:
        report = runtime.start()
        snap = runtime.snapshot
        r = runtime.request
    event = next(e for e in snap.events if isinstance(e.payload, VerificationResult))
    checks = event.payload.checks
    altered = replace(event.payload, checks=(replace(checks[0], explanation="not the recomputed result"), *checks[1:]))
    snap = replace(
        snap, events=tuple(replace(e, payload=altered) if e.event_id == event.event_id else e for e in snap.events)
    )
    with pytest.raises(ValueError, match="reproduce"):
        verification_report_of(r, snap)
    assert report.final_run.usage.render_calls == 0


def test_verification_summary_is_bound_to_the_actual_recorded_run_request(tmp_path):
    from autonomous_mixing.drivers.offline_runtime import verification_report_of

    f, r = setup(tmp_path)
    t = TaskTransport(["no_change"])
    with create(tmp_path, r, f, t) as runtime:
        runtime.start()
        frozen = runtime.request
        snap = runtime.snapshot
    other = replace(
        frozen,
        configuration=replace(
            frozen.configuration, budget_limits=replace(frozen.configuration.budget_limits, max_decision_calls=1)
        ),
    )
    with pytest.raises(ValueError, match="request"):
        verification_report_of(other, snap)
