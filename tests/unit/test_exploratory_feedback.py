"""F1: bounded exploratory feedback, simulated collaborators only unless explicitly labelled real WAV tests."""

from dataclasses import fields, replace

import pytest
from test_coordinator import abstain, no_change, outcome, payloads, usage_counts
from test_exploratory_core import (
    ATTEMPT,
    DELTA,
    EXPLORE,
    NOT_CONFIGURED,
    PASS,
    T1,
    exploratory_request,
    explore,
    harness,
    result,
)

from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.loop.verification_routing import route_verification
from autonomous_mixing.core.records.admission import TrackGainPermission
from autonomous_mixing.core.records.decision import AbstentionReason
from autonomous_mixing.core.records.feedback import DecisionFeedback
from autonomous_mixing.core.records.observation import Unavailable
from autonomous_mixing.core.records.run import FinalProjectState, RunOutcome
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.core.records.verification import ExploratoryFeedbackCriteria, Verdict
from autonomous_mixing.core.records.verification_routing import VerificationRoute

FEEDBACK = ExploratoryFeedbackCriteria(**{f.name: getattr(EXPLORE, f.name) for f in fields(EXPLORE)})


def request(**limits):
    options = dict(max_decision_calls=3, max_attempts=2)
    options.update(limits)
    base = exploratory_request(**options)
    return replace(
        base,
        configuration=replace(base.configuration, criteria=FEEDBACK),
        policy=replace(base.policy, gain_permissions=(TrackGainPermission(T1, -3.0, 3.0),)),
    )


def test_criteria_have_new_tag_and_no_changed_legacy_fields():
    assert FEEDBACK != EXPLORE
    assert encode(FEEDBACK)["$t"] == "verification.ExploratoryFeedbackCriteria"
    assert encode(FEEDBACK)["f"] == encode(EXPLORE)["f"]
    assert decode(loads(dumps(encode(FEEDBACK)))) == FEEDBACK
    assert type(decode(encode(EXPLORE))) is type(EXPLORE)


@pytest.mark.parametrize("bad", [{"targets": (object(),)}, {"improvements": (object(),)}, {"guards": ()}])
def test_guard_only_invariants_remain(bad):
    with pytest.raises(ValueError):
        replace(FEEDBACK, **bad)


def test_acceptance_route_iterates_only_for_explicit_opt_in():
    assert (
        route_verification(result(FEEDBACK, ATTEMPT, (PASS, PASS), Verdict.ACCEPTED, NOT_CONFIGURED), FEEDBACK)
        is VerificationRoute.COMMIT_THEN_ITERATE
    )
    assert (
        route_verification(result(EXPLORE, ATTEMPT, (PASS, PASS), Verdict.ACCEPTED, NOT_CONFIGURED), EXPLORE)
        is VerificationRoute.COMMIT_THEN_FINISH
    )


@pytest.mark.parametrize("gains", [(-1.5, -3.0), (1.5, 3.0), (-1.0, 1.0), (1.0, 0.0)])
def test_two_retained_changes_use_current_state_fresh_observations_and_history(gains):
    h = harness(*(explore(g) for g in gains), no_change, analysis=(1.5, 1.4, 1.3), request=request())
    report = h.run()
    assert len(h.decider.situations) == 3 and report.authoritative.sequence == 2
    assert len(h.renderer.requests) == 2
    assert [s.state.processing.track_gains[0].gain_db for s in h.decider.situations] == [0.0, *gains]
    assert [len(s.history.entries) for s in h.decider.situations] == [0, 1, 2]
    assert [s.observations[0].result.value for s in h.decider.situations] == [1.5, 1.4, 1.3]
    assert report.final_run.termination_reason is R.NO_CHANGE_PROPOSED
    assert report.final_run.final_project_state is FinalProjectState.ACCEPTED_EDITS_RETAINED
    assert decode(loads(dumps(encode(report)))) == report


def test_third_proposal_is_recorded_but_cannot_render():
    h = harness(explore(-1.0), explore(-2.0), explore(-3.0), analysis=(1.5, 1.4, 1.3), request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.ATTEMPT_LIMIT
    assert usage_counts(report)[:3] == (3, 2, 2)
    assert len(h.renderer.requests) == 2 and report.authoritative.sequence == 2


@pytest.mark.parametrize(
    "decision,reason",
    [(no_change, R.NO_CHANGE_PROPOSED), (abstain(AbstentionReason.NO_JUSTIFIED_ACTION), R.NO_JUSTIFIED_ACTION)],
)
def test_stop_choices_make_no_effect(decision, reason):
    h = harness(decision, analysis=(1.5,), request=request())
    report = h.run()
    assert report.final_run.termination_reason is reason and not h.renderer.requests


@pytest.mark.parametrize("value", [0.0, -0.0])
def test_exact_initial_noop_preserves_proposal_type_without_render(value):
    h = harness(explore(value), analysis=(1.5,), request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.EXPLORATORY_GAIN_UNCHANGED
    assert not h.renderer.requests and len(h.decider.situations) == 1
    assert report.authoritative.sequence == 0
    assert payloads(report, DecisionFeedback)[0].outcome.reason_code == "gain_unchanged"


@pytest.mark.parametrize("gain", [-1.5, 1.5])
def test_repeated_nonzero_absolute_gain_is_a_noop(gain):
    h = harness(explore(gain), explore(gain), analysis=(1.5, 1.4), request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.EXPLORATORY_GAIN_UNCHANGED
    assert len(h.renderer.requests) == 1 and report.authoritative.sequence == 1
    assert isinstance(h.decider.situations[1].criteria, ExploratoryFeedbackCriteria)


def test_default_still_stops_after_first_retention():
    h = harness(explore(-1.0), explore(-2.0))
    report = h.run()
    assert outcome(report) == (RunOutcome.TECHNICALLY_ACCEPTED, R.EXPLORATORY_CANDIDATE_RETAINED)
    assert len(h.decider.situations) == 1


@pytest.mark.parametrize("bad", [3.5, -3.5])
def test_out_of_bounds_is_not_clamped(bad):
    h = harness(explore(bad), no_change, analysis=(1.5,), request=request())
    report = h.run()
    assert not h.renderer.requests and report.authoritative.sequence == 0
    assert report.final_run.termination_reason is R.NO_CHANGE_PROPOSED


@pytest.mark.parametrize("values", [(1.5, 4.0), (1.5, 1.4, 4.0)])
def test_rejected_candidate_restores_last_retained_state_and_ends(values):
    h = harness(explore(-1.0), explore(-2.0), no_change, analysis=values, request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.EXPLORATORY_CANDIDATE_REJECTED
    assert report.authoritative.sequence == len(values) - 2
    assert len(h.decider.situations) == len(values) - 1
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED


@pytest.mark.parametrize("values", [(1.5, Unavailable("missing")), (1.5, 1.4, Unavailable("missing"))])
def test_uncertain_verification_stops_without_another_decision(values):
    h = harness(explore(-1.0), explore(-2.0), analysis=values, request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.VERIFICATION_INCONCLUSIVE
    assert report.authoritative.sequence == len(values) - 2
    assert len(h.decider.situations) == len(values) - 1


@pytest.mark.parametrize(
    "limits,reason",
    [
        ({"max_decision_calls": 0}, R.DECISION_CALL_LIMIT),
        ({"max_attempts": 0}, R.ATTEMPT_LIMIT),
        ({"max_render_calls": 0}, R.RENDER_CALL_LIMIT),
    ],
)
def test_zero_budgets_are_honored(limits, reason):
    h = harness(explore(-1.0), analysis=(1.5,), request=request(**limits))
    report = h.run()
    assert report.final_run.termination_reason is reason and not h.renderer.requests


def test_noop_review_can_finish_with_attempt_budget_exhausted():
    h = harness(explore(-1.0), explore(-2.0), explore(-2.0), analysis=(1.5, 1.4, 1.3), request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.EXPLORATORY_GAIN_UNCHANGED
    assert usage_counts(report)[:3] == (3, 2, 2)


def test_second_delta_guard_keeps_initial_baseline_not_previous_state():
    h = harness(explore(-1.0), explore(-2.0), analysis=(1.5, 0.0, -1.0), request=request())
    report = h.run()
    assert report.final_run.termination_reason is R.EXPLORATORY_CANDIDATE_REJECTED
    assert report.authoritative.sequence == 1
    assert report.authoritative.state.processing.track_gains[0].gain_db == -1.0


@pytest.mark.parametrize("gain", [-1.0, 1.0])
def test_insufficient_observation_blocks_new_mode_without_effect(gain):
    # A delta-only initial criterion still needs an available comparison baseline.
    base = request()
    base = replace(
        base,
        configuration=replace(base.configuration, criteria=replace(FEEDBACK, guards=(DELTA,))),
        measurements=(base.measurements[1],),
    )
    h = harness(explore(gain), analysis=(Unavailable("missing"),), request=base)
    report = h.run()
    assert report.final_run.termination_reason is R.REQUIRED_BASELINE_UNAVAILABLE
    assert not h.decider.situations and not h.renderer.requests


def test_schema4_cannot_select_feedback_mode(tmp_path):
    import json

    from agent_runtime_support import Setup
    from run_config_support import run_config_data
    from test_exploratory_interface import exploratory

    from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config

    setup = exploratory(Setup(tmp_path))
    # Reuse the valid schema-4 construction used by existing interface tests.
    data = run_config_data(setup)
    data["schema"] = 4
    data["diagnosis_mode"] = "screened"
    data.pop("objective_approvals", None)
    data["run"]["criteria"] = encode(FEEDBACK)
    path = tmp_path / "feedback.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ConfigError, match="run.criteria"):
        load_run_config(path, setup.config)


def test_durable_daw_feedback_resumes_twice_without_repeating_writes(tmp_path):
    from daw_continuation_support import DEFINITION, SELECTOR, limits
    from restart_support import close, durable, reopen

    from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId
    from autonomous_mixing.core.records.observation import MeasuredScalar
    from autonomous_mixing.core.records.run_report import RunSuspended
    from autonomous_mixing.core.records.verification import AbsoluteGuard, ComparisonOperator
    from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement

    guard = AbsoluteGuard(ConditionId("ceiling"), SELECTOR, ComparisonOperator.LE, MeasuredScalar(0.0, "dBFS"))
    criteria = ExploratoryFeedbackCriteria(CriteriaId("feedback"), "1", (), (), (guard,))
    options = dict(
        criteria=criteria,
        measurements=(ConditionMeasurement(guard.condition_id, DEFINITION),),
        diagnosis=__import__("test_exploratory_core").NoCandidates(),
        budget=limits(max_decision_calls=3, max_attempts=2, max_daw_writes=2),
    )
    handles = []
    try:
        a = durable(tmp_path, decisions=(explore(0.0),), fresh=True, **options)
        handles.append(a)
        first = a.start()
        assert isinstance(first, RunSuspended)
        close(a)
        handles.remove(a)
        b = durable(
            tmp_path, decisions=(lambda s, n: explore(-1.0)(s, n + 100),), fresh=False, identity_start=1000, **options
        )
        handles.append(b)
        reloaded = reopen(b)
        assert isinstance(reloaded.request.configuration.criteria, ExploratoryFeedbackCriteria)
        second = b.resume(reloaded, b.operator_export(reloaded, 0.4))
        assert isinstance(second, RunSuspended)
        assert len(b.world.host.volumes.writes) == 2
        close(b)
        handles.remove(b)
        c = durable(tmp_path, decisions=(no_change,), fresh=False, identity_start=2000, **options)
        handles.append(c)
        current = reopen(c)
        report = c.resume(current, c.operator_export(current, 0.3))
        assert report.authoritative.sequence == 2 and report.final_run.usage.decision_calls == 3
        assert len(c.world.host.volumes.writes) == 2
        assert len(c.decider.situations[0].history.entries) == 2
        assert report.final_run.termination_reason is R.NO_CHANGE_PROPOSED
    finally:
        for handle in handles:
            close(handle)


def test_daw_noop_uses_daw_coordinate_not_offline_processing(tmp_path):
    from daw_continuation_support import DEFINITION, SELECTOR, Continuation

    from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId
    from autonomous_mixing.core.records.observation import MeasuredScalar
    from autonomous_mixing.core.records.verification import AbsoluteGuard, ComparisonOperator
    from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement

    guard = AbsoluteGuard(ConditionId("ceiling"), SELECTOR, ComparisonOperator.LE, MeasuredScalar(0.0, "dBFS"))
    criteria = ExploratoryFeedbackCriteria(CriteriaId("feedback"), "1", (), (), (guard,))
    h = Continuation(
        tmp_path,
        decisions=(explore(0.0), explore(0.0)),
        criteria=criteria,
        measurements=(ConditionMeasurement(guard.condition_id, DEFINITION),),
        diagnosis=__import__("test_exploratory_core").NoCandidates(),
    )
    try:
        suspended = h.start()
        report = h.resume(suspended, h.operator_export(suspended, 0.4))
        assert report.final_run.termination_reason is R.EXPLORATORY_GAIN_UNCHANGED
        assert len(h.sent("set_gain_db")) == 1 and report.authoritative.sequence == 1
        current = h.decider.situations[-1]
        selected = current.state.daw.tracks[0].selected_gain_db
        bounds = current.capabilities.gain_actions[0].bounds
        assert not bounds.minimum_db <= selected <= bounds.maximum_db  # cut-only window excludes its no-op
    finally:
        h.close()


@pytest.mark.parametrize("gains", [(-1.5, -3.0), (1.5, 3.0), (-1.5, 1.5)])
def test_two_actual_synthetic_wav_renders_are_absolute_and_feed_measurements(tmp_path, monkeypatch, gains):
    import test_offline_gain_closed_loop as offline
    from test_exploratory_core import NoCandidates

    from autonomous_mixing.core.records.identifiers import ConditionId, CriteriaId
    from autonomous_mixing.core.records.observation import MeasuredScalar
    from autonomous_mixing.core.records.verification import AbsoluteGuard, ComparisonOperator
    from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement

    real = offline.run

    def configured(q, **collaborators):
        guard = replace(q.configuration.criteria.guards[0], maximum_absolute_delta=MeasuredScalar(10.0, "dBFS"))
        ceiling = AbsoluteGuard(
            ConditionId("ceiling"), guard.selector, ComparisonOperator.LE, MeasuredScalar(0.0, "dBFS")
        )
        criteria = ExploratoryFeedbackCriteria(CriteriaId("feedback"), "1", (), (), (ceiling, guard))
        definition = q.measurements[0].definition
        q = replace(
            q,
            configuration=replace(
                q.configuration,
                criteria=criteria,
                budget_limits=replace(q.configuration.budget_limits, max_decision_calls=3),
            ),
            measurements=tuple(ConditionMeasurement(g.condition_id, definition) for g in (ceiling, guard)),
            policy=replace(q.policy, gain_permissions=(TrackGainPermission(T1, -3.0, 3.0),)),
        )
        collaborators["diagnosis_source"] = NoCandidates()
        collaborators["journal"] = offline.InMemoryRunJournal(q.run_id, offline.AcceptedReference(q.initial_state, 0))
        return real(q, **collaborators)

    monkeypatch.setattr(offline, "run", configured)
    monkeypatch.setattr(offline, "propose", explore)
    project, report, analyzer, decider = offline.execute(tmp_path / "render", gains=gains)
    assert report.authoritative.sequence == 2 and len(analyzer.calls) == 3
    assert len(decider.situations) == 3
    values = [
        next(
            o.result.value
            for o in r.value.observations
            if o.metric == offline.SAMPLE_PEAK_DBFS and o.scope.track_ids == (T1,)
        )
        for _, r in analyzer.calls
    ]
    assert values[1] - values[0] == pytest.approx(gains[0], abs=1e-10)
    assert values[2] - values[0] == pytest.approx(gains[1], abs=1e-10)
    assert report.authoritative.state.processing.track_gains[0].gain_db == gains[1]
    assert len(decider.situations[2].history.entries) == 2
    assert project.source_hashes()


def test_provider_failure_stops_without_another_call_or_render():
    from autonomous_mixing.core.records.results import PortFailure, PortFailureCode

    h = harness(
        lambda s, n: PortFailure(PortFailureCode.UNAVAILABLE, "scripted failure", False),
        analysis=(1.5,),
        request=request(),
    )
    report = h.run()
    assert report.final_run.termination_reason is R.DECISION_FAILED
    assert len(h.decider.situations) == 1 and not h.renderer.requests
