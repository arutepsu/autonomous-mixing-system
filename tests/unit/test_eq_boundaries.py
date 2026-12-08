"""E2c unsupported routes remain explicit; all fixtures are simulated."""

from dataclasses import replace

import pytest
from test_daw_control_contract import gate, make_admitted, make_state
from test_eq_execution import BOUNDS, eq_state, request
from test_objective_proposals import evidence_for, objective_decision, objective_situation

from autonomous_mixing.adapters.decision_agent.request import PacketLimits, build_decision_packet
from autonomous_mixing.core.admission.daw import resolve_daw_gain
from autonomous_mixing.core.admission.decision_gate import assess_decision
from autonomous_mixing.core.records.daw_control import DawApplyRejected, DawGateCode
from autonomous_mixing.core.records.decision_gate import ObjectiveGateCode, ObjectiveNotEstablished
from autonomous_mixing.core.records.equalization import AvailableTrackEq, BellEqSetting, SetTrackBellEq


def test_objective_gain_direction_is_not_reused_for_eq():
    s = objective_situation()
    response = objective_decision(s)
    d = response.decision
    action = replace(d.outcome.action, operation=SetTrackBellEq(d.outcome.action.operation.track_id, 1000.0, -3.0, 1.0))
    response = replace(response, decision=replace(d, outcome=replace(d.outcome, action=action)))
    result = assess_decision(s, response, (evidence_for(s),))
    assert isinstance(result, ObjectiveNotEstablished)
    assert result.code is ObjectiveGateCode.UNSUPPORTED_OPERATION


def test_daw_gate_and_coordinate_mapper_explicitly_refuse_eq():
    admitted = make_admitted()
    operation = SetTrackBellEq(admitted.action.operation.track_id, 1000.0, 3.0, 1.0)
    admitted = replace(admitted, action=replace(admitted.action, operation=operation))
    result = gate(admitted)
    assert isinstance(result, DawApplyRejected) and result.code is DawGateCode.UNSUPPORTED_OPERATION
    state = make_state()
    with pytest.raises(ValueError, match="EQ"):
        resolve_daw_gain(
            admitted.action,
            state=state,
            observed_fader=state.confirmed_fader,
            normalized_tolerance=0.001,
            db_tolerance=0.01,
        )


@pytest.mark.parametrize("which", ["capability", "state"])
def test_current_provider_interface_cannot_silently_hide_eq(which):
    r = request()
    s = r.decision_request
    if which == "capability":
        target = r.decision.outcome.action.operation.track_id
        s = replace(s, capabilities=replace(s.capabilities, eq_actions=(AvailableTrackEq(target, BOUNDS),)))
    else:
        s = replace(s, state=eq_state(s.state, ("t2", BellEqSetting(1000.0, 3.0, 1.0))))
    with pytest.raises(ValueError, match="EQ.*interface"):
        build_decision_packet(s, limits=PacketLimits(1 << 20))
