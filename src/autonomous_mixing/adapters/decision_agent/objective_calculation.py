"""Frozen objective-calculation interface context and its public packet section (C2b, ADR-068 Proposed).

Adapter-local, record-only: no C1/stage import, filesystem, clock or provider access. The context exists for the
owned offline gain-objective run in BOTH modes, so the selection is read from the stored binding, never inferred from
whether a service or a numeric observation is present. Its request and settings are never serialized into the packet;
only ``objective_calculation_section`` writes public fields, using the existing aliases.
"""

from dataclasses import dataclass

from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.decision import Situation
from autonomous_mixing.core.records.decision_exchange import AliasKind
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.objective_calculation import OBJECTIVE_GAIN_ALGORITHM, ObjectiveGainCalculation
from autonomous_mixing.core.records.objectives import ObjectiveEvidence
from autonomous_mixing.core.records.provider_run import OfflineObjectiveAgentBinding
from autonomous_mixing.core.records.verification import AcceptanceCriteria

OBJECTIVE_CALCULATION_MEANING = (
    "This section is a host calculation for the declared approved numerical objective under a linear same-stem RMS "
    "model. It does not choose a musical target, diagnose a problem, grant permission or report a measured outcome. "
    "The offered gain is an absolute setting, not a delta; zero is a reset when the current setting is nonzero. A "
    "central offer is optional information, not a required proposal or the only admissible amount. A currently met "
    "target has no offered gain. Unavailable or unsupported results supply no offer, without changing the existing "
    "decision options. Diagnostic projections can fail a condition or be outside bounds. not_projected does not mean "
    "pass; combined and delta guards remain unresolved. Failed improvement predictions remain separate from the "
    "verifier's target and guard rules. Projected conditions do not establish complete acceptance. Existing checks "
    "and fresh render measurements decide the outcome. Cite the original observation aliases; this calculation is "
    "not a new measurement."
)


def _criteria_ids(criteria) -> tuple:
    return tuple(c.condition_id for c in (*criteria.targets, *criteria.improvements, *criteria.guards))


@dataclass(frozen=True)
class ObjectiveCalculationContext:
    """The full frozen owner request and the configured service: ``None`` exactly when the stored selection is off."""

    request: RunRequest
    calculator: object | None

    def __post_init__(self) -> None:
        if (
            type(self.request) is not RunRequest
            or type(self.request.provider_binding) is not OfflineObjectiveAgentBinding
        ):
            raise ValueError(
                "an objective calculation context needs a run request bound to the offline objective owner"
            )
        request = self.request
        if request.daw_session is not None or request.initial_state.daw is not None:
            raise ValueError("an objective calculation context cannot control a DAW session")
        if (
            request.processing_spec.eq_rule is not None
            or request.renderer_capabilities.bell_eq is not None
            or request.policy.eq_permissions
            or request.initial_state.equalization is not None
        ):
            raise ValueError("an objective calculation context supports the gain interface only, not EQ")
        criteria = request.configuration.criteria
        if type(criteria) is not AcceptanceCriteria or len(criteria.targets) != 1:
            raise ValueError("an objective calculation context needs plain criteria with one target (no feedback)")
        selection = request.provider_binding.objective_calculator
        service = self.calculator
        if selection is None:
            if service is not None:
                raise ValueError("the stored objective calculator selection is disabled; a service is refused")
            return
        if service is None:
            raise ValueError("the selected objective calculator service is missing; no request is sent without it")
        algorithm = getattr(service, "algorithm", None)
        if type(algorithm) is not VersionRef or algorithm != selection:
            raise ValueError("the objective calculator service implements another algorithm than the stored selection")
        if not callable(getattr(service, "calculate", None)):
            raise ValueError("the objective calculator service must provide calculate(situation, objectives)")

    @property
    def enabled(self) -> bool:
        return self.calculator is not None

    @property
    def selection(self) -> VersionRef | None:
        return self.request.provider_binding.objective_calculator

    def validate(self, situation: Situation, objectives) -> None:
        """Bind one call to the frozen request: run, project, the single approved target and, exactly, the fixed
        context, controller, scope, criteria and budget limits. State, observations, history and usage may evolve."""
        require_instance(situation, Situation, "situation")
        request = self.request
        configuration = request.configuration
        if situation.run_id != request.run_id:
            raise ValueError("the decision situation belongs to another run than the frozen run request")
        if situation.state.project_id != request.initial_state.project_id:
            raise ValueError("the decision situation belongs to another project than the frozen run request")
        for name, frozen in (
            ("context", configuration.context),
            ("controller", configuration.controller),
            ("scope", configuration.scope),
            ("criteria", configuration.criteria),
            ("limits", configuration.budget_limits),
        ):
            if getattr(situation, name) != frozen:
                raise ValueError(f"the decision situation's {name} differs from the frozen run request")
        objectives = tuple(objectives)
        if len(objectives) != 1:
            raise ValueError(f"the owned objective interface needs exactly one objective evidence ({len(objectives)})")
        (evidence,) = objectives
        require_instance(evidence, ObjectiveEvidence, "objective evidence")
        (target,) = configuration.criteria.targets
        approval = evidence.approval
        if (approval.condition_id, approval.metric, approval.scope, approval.operator, approval.threshold) != (
            target.condition_id,
            target.selector.metric,
            target.selector.scope,
            target.operator,
            target.threshold,
        ):
            raise ValueError("the objective evidence does not name the frozen request's approved target")

    def calculate(self, situation: Situation, objectives) -> ObjectiveGainCalculation | None:
        """A fresh report for exactly this call when selected, else ``None`` without any invocation."""
        objectives = tuple(objectives)
        self.validate(situation, objectives)
        if self.calculator is None:
            return None
        result = self.calculator.calculate(situation, objectives)
        _check_report(result, self.selection, situation, objectives[0])
        return result


def _check_report(result, selection, situation: Situation, evidence: ObjectiveEvidence) -> None:
    """Identity and shape of the service output (the records validate their own arithmetic); no C1 duplication."""
    if type(result) is not ObjectiveGainCalculation:
        raise ValueError("the objective calculator returned no calculation report")
    if result.algorithm != selection or selection != OBJECTIVE_GAIN_ALGORITHM:
        raise ValueError("the objective calculation report names another algorithm than the stored selection")
    approval = evidence.approval
    inputs = result.inputs
    if inputs is not None:
        current = {o.observation_id for o in situation.observations}
        if (
            inputs.project_id != situation.state.project_id
            or inputs.revision != situation.state.revision
            or inputs.objective_id != approval.condition_id
            or inputs.metric != approval.metric
            or inputs.scope != approval.scope
            or inputs.scope.track_ids != (approval.track_id,)
            or not set(inputs.evidence_ids) <= current
        ):
            raise ValueError(
                "the objective calculation report is not bound to this call's state, objective or evidence"
            )
    projection = result.projection
    if projection is not None and projection.conditions:
        ids = tuple(c.condition_id for c in projection.conditions)
        if ids != _criteria_ids(situation.criteria):
            raise ValueError("the objective calculation report's projected conditions differ from the criteria order")


def _scalar(value) -> dict | None:
    return None if value is None else {"value": value.value, "unit": value.unit}


def objective_calculation_section(calculation, approval, *, alias, scope_document) -> dict:
    """The exact public ``objective_calculation`` section: copied values, existing aliases, fixed meaning text.

    ``alias(kind, source)`` is the packet's existing alias lookup and ``scope_document(scope)`` its scope shape; both
    are internal serialization details. No rounding, margin, default, raw identifier or new alias source.
    """
    if type(calculation) is not ObjectiveGainCalculation:
        raise ValueError("objective calculation section needs a calculation report")
    inputs, projection = calculation.inputs, calculation.projection
    return {
        "algorithm": [calculation.algorithm.name, calculation.algorithm.version],
        "objective": alias(AliasKind.CONDITION, approval.condition_id),
        "track": alias(AliasKind.TRACK, approval.track_id),
        "status": calculation.status.value,
        "reason": None if calculation.reason is None else calculation.reason.value,
        "inputs": None
        if inputs is None
        else {
            "state_revision": alias(AliasKind.REVISION, inputs.revision),
            "metric": [inputs.metric.name, inputs.metric.version],
            "scope": scope_document(inputs.scope),
            "evidence_refs": sorted(alias(AliasKind.CURRENT_OBSERVATION, o) for o in inputs.evidence_ids),
            "current_application_gain_db": inputs.current_gain_db,
            "current_rms_dbfs": inputs.current_rms_dbfs,
            "target_rms_dbfs": inputs.target_rms_dbfs,
            "operator": inputs.operator.value,
            "target_met": inputs.target_met,
            "gain_bounds": None
            if inputs.minimum_gain_db is None
            else {"minimum_db": inputs.minimum_gain_db, "maximum_db": inputs.maximum_gain_db},
        },
        "offered_absolute_gain_db": calculation.offered_gain_db,
        "projection": None
        if projection is None
        else {
            "status": projection.status.value,
            "reason": None if projection.reason is None else projection.reason.value,
            "candidate_absolute_gain_db": projection.candidate_gain_db,
            "predicted_rms_dbfs": projection.predicted_rms_dbfs,
            "within_gain_bounds": projection.within_gain_bounds,
            "conditions": [
                {
                    "condition": alias(AliasKind.CONDITION, c.condition_id),
                    "status": c.status.value,
                    "predicted": _scalar(c.predicted),
                    "threshold": _scalar(c.threshold),
                    "reason": c.reason,
                }
                for c in projection.conditions
            ],
        },
        "meaning": OBJECTIVE_CALCULATION_MEANING,
    }
