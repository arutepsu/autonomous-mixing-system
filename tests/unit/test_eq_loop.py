"""E2c full coordinator loops with explicitly scripted decisions and synthetic collaborator data."""

from dataclasses import replace

import pytest
from test_coordinator import abstain, no_change
from test_eq_execution import BOUNDS, SETTING
from test_exploratory_core import T1, explore, harness
from test_exploratory_feedback import request

from autonomous_mixing.adapters.journal.record_codec import decode, encode
from autonomous_mixing.core.records.decision import AbstentionReason
from autonomous_mixing.core.records.equalization import SetTrackBellEq, TrackEqPermission
from autonomous_mixing.core.records.mix import EqRule
from autonomous_mixing.core.records.observation import Unavailable
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.termination import TerminationReason as R


def configured(**limits):
    r = request(**limits)
    return replace(
        r,
        policy=replace(r.policy, eq_permissions=(TrackEqPermission(T1, BOUNDS),)),
        renderer_capabilities=replace(r.renderer_capabilities, bell_eq=BOUNDS),
        processing_spec=replace(r.processing_spec, eq_rule=EqRule.RBJ_PEAKING_SOS_ZERO_STATE_TRUNCATED_BEFORE_GAIN),
    )


def eq(gain=3.0, frequency=1000.0, q=1.0, track=T1):
    def respond(situation, number=1):
        response = explore(0.0)(situation, number)
        decision = response.value.decision
        action = replace(decision.outcome.action, operation=SetTrackBellEq(track, frequency, gain, q))
        return replace(
            response,
            value=replace(response.value, decision=replace(decision, outcome=replace(decision.outcome, action=action))),
        )

    return respond


@pytest.mark.parametrize("second", [eq(-2.0, 500.0, 2.0), explore(-1.0), eq(0.0)])
def test_retained_eq_then_second_action_preserves_chain_and_history(second):
    h = harness(eq(), second, no_change, analysis=(1.5, 1.4, 1.3), request=configured())
    report = h.run()
    assert report.authoritative.sequence == 2
    assert report.final_run.termination_reason is R.NO_CHANGE_PROPOSED
    assert len(h.renderer.requests) == 2
    before = h.decider.situations[1]
    assert before.state.equalization.tracks[0].setting == SETTING
    assert len(h.decider.situations[2].history.entries) == 2
    assert decode(encode(report)) == report
    final = report.authoritative.state
    plan = h.renderer.requests[-1].plan
    assert plan.target_eq == (None if final.equalization is None else final.equalization.tracks[0].setting)


@pytest.mark.parametrize("choices", [(eq(), eq()), (eq(0.0),), (eq(), eq(0.0), eq(0.0))])
def test_unchanged_eq_stops_without_an_extra_render(choices):
    h = harness(*choices, analysis=(1.5, 1.4, 1.3), request=configured(max_decision_calls=4, max_attempts=3))
    report = h.run()
    assert report.final_run.termination_reason.value == "exploratory_eq_unchanged"
    assert len(h.renderer.requests) == len(choices) - 1


@pytest.mark.parametrize("values", [(1.5, 1.4, 4.0), (1.5, 1.4, Unavailable("fixture unavailable"))])
def test_second_eq_failure_restores_previously_retained_eq_and_gain(values):
    h = harness(eq(), eq(-2.0), analysis=values, request=configured())
    report = h.run()
    assert report.authoritative.sequence == 1
    assert report.authoritative.state.equalization.tracks[0].setting == SETTING
    assert report.authoritative.state.processing.track_gains == h.decider.situations[1].state.processing.track_gains
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED


@pytest.mark.parametrize(
    "limits,reason",
    [
        ({"max_attempts": 0}, R.ATTEMPT_LIMIT),
        ({"max_render_calls": 0}, R.RENDER_CALL_LIMIT),
        ({"max_decision_calls": 0}, R.DECISION_CALL_LIMIT),
    ],
)
def test_eq_honors_existing_budgets(limits, reason):
    h = harness(eq(), request=configured(**limits), analysis=(1.5,))
    report = h.run()
    assert report.final_run.termination_reason is reason
    assert not h.renderer.requests


def test_eq_outside_advertised_renderer_bounds_does_not_render():
    r = configured()
    r = replace(r, renderer_capabilities=replace(r.renderer_capabilities, bell_eq=replace(BOUNDS, maximum_db=1.0)))
    h = harness(eq(), no_change, analysis=(1.5,), request=r)
    report = h.run()
    assert not h.renderer.requests and report.authoritative.sequence == 0


@pytest.mark.parametrize("choice", [no_change, abstain(AbstentionReason.NO_JUSTIFIED_ACTION)])
def test_normal_stop_choices_remain_available_with_eq(choice):
    h = harness(choice, analysis=(1.5,), request=configured())
    report = h.run()
    assert report.authoritative.sequence == 0 and not h.renderer.requests


def test_eq_noop_review_can_finish_with_attempt_budget_exhausted():
    h = harness(
        eq(), eq(-2.0), eq(-2.0), analysis=(1.5, 1.4, 1.3), request=configured(max_attempts=2, max_decision_calls=3)
    )
    report = h.run()
    assert report.final_run.termination_reason is R.EXPLORATORY_EQ_UNCHANGED
    assert len(h.renderer.requests) == 2


# --- stopping versus absolute gain (2026-12-08 specification, section 4) ------------------------------------------------
# Scripted controls that pin EXISTING behaviour: they passed before the prompt-9 wording change and test software
# semantics only, never that a model follows the wording. A retained nonzero EQ slot is present in every row.


def _gain(state):
    return state.processing.track_gains[0].gain_db


def _slot(state):
    return None if state.equalization is None else state.equalization.tracks[0].setting


def _prepared(current):
    """Retain the EQ slot, then (for a nonzero current gain) a gain edit, so the decision under test sees both."""
    return (eq(),) if current == 0.0 else (eq(), explore(current))


@pytest.mark.parametrize(
    "current,target",
    [(-1.5, 0.0), (1.5, 0.0), (-1.5, -2.5), (1.5, 2.5)],
    ids=["reset-up-from-negative", "reset-down-from-positive", "additional-cut", "additional-boost"],
)
def test_different_absolute_gain_renders_as_absolute_and_keeps_eq(current, target):
    setup = _prepared(current)
    h = harness(*setup, explore(target), no_change, analysis=(1.5, 1.4, 1.3, 1.2),
                request=configured(max_decision_calls=4, max_attempts=3))  # fmt: skip
    report = h.run()
    asked = h.decider.situations[len(setup)].state
    assert (_gain(asked), _slot(asked)) == (current, SETTING)
    assert len(h.renderer.requests) == len(setup) + 1
    plan = h.renderer.requests[-1].plan
    # Absolute, not a delta: a delta reading would render current + target (for example -1.5 instead of 0).
    assert plan.requested_gain_db == target and plan.target_eq == SETTING
    final = report.authoritative.state
    assert (_gain(final), _slot(final)) == (target, SETTING)
    assert report.authoritative.sequence == len(setup) + 1
    assert report.final_run.termination_reason is R.NO_CHANGE_PROPOSED


@pytest.mark.parametrize("current", [-1.5, 0.0], ids=["repeat-negative", "repeat-zero"])
def test_exact_repeat_of_current_gain_is_the_existing_stop_without_render(current):
    from test_coordinator import payloads

    from autonomous_mixing.core.records.feedback import DecisionFeedback

    setup = _prepared(current)
    h = harness(*setup, explore(current), analysis=(1.5, 1.4, 1.3),
                request=configured(max_decision_calls=4, max_attempts=3))  # fmt: skip
    report = h.run()
    assert len(h.renderer.requests) == len(setup)
    assert report.final_run.termination_reason is R.EXPLORATORY_GAIN_UNCHANGED
    assert payloads(report, DecisionFeedback)[-1].outcome.reason_code == "gain_unchanged"
    final = report.authoritative.state
    assert (_gain(final), _slot(final)) == (current, SETTING)
    assert report.authoritative.sequence == len(setup)


@pytest.mark.parametrize(
    "choice,reason",
    [(no_change, R.NO_CHANGE_PROPOSED), (abstain(AbstentionReason.NO_JUSTIFIED_ACTION), R.NO_JUSTIFIED_ACTION)],
    ids=["no_change", "abstain-control"],
)
def test_keep_state_choices_keep_nonzero_gain_and_eq_without_render(choice, reason):
    setup = _prepared(-1.5)
    h = harness(*setup, choice, analysis=(1.5, 1.4, 1.3), request=configured(max_decision_calls=4, max_attempts=3))
    report = h.run()
    assert len(h.renderer.requests) == len(setup)
    assert report.final_run.termination_reason is reason
    final = report.authoritative.state
    assert (_gain(final), _slot(final)) == (-1.5, SETTING)
    assert report.authoritative.sequence == len(setup)


def test_uncertain_render_restores_last_retained_eq():
    from test_coordinator import Renderer

    from autonomous_mixing.core.records.actions import ExecutionIssue, ExecutionStatus
    from autonomous_mixing.core.records.rendering import RenderFailure

    renderer = Renderer(
        {2: RenderFailure(ExecutionStatus.UNCERTAIN, ExecutionIssue("scripted", "unknown synthetic render result"))}
    )
    h = harness(eq(), eq(-2.0), analysis=(1.5, 1.4), request=configured(), renderer=renderer)
    report = h.run()
    assert report.authoritative.sequence == 1
    assert report.authoritative.state.equalization.tracks[0].setting == SETTING
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED
