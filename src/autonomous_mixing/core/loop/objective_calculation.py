"""Pure read-only objective arithmetic. Composes core stages but never admits, dispatches or accepts an action."""

import operator

from autonomous_mixing.core.admission.capabilities import build_action_capability_view
from autonomous_mixing.core.records.admission import ActionAdmissionPolicy
from autonomous_mixing.core.records.artifacts import ArtifactKind
from autonomous_mixing.core.records.capabilities import RendererCapabilities
from autonomous_mixing.core.records.decision import Situation
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.invariants import (
    require_finite,
    require_finite_result,
    require_instance,
    require_tuple_of,
)
from autonomous_mixing.core.records.mix import GainRule, LevelPolicy, NumericalPrecision, ProcessingSpec
from autonomous_mixing.core.records.objective_calculation import (
    OBJECTIVE_GAIN_ALGORITHM,
    ObjectiveGainCalculation,
    ObjectiveGainInputs,
    ObjectiveGainProjection,
    ObjectiveGainReason,
    ObjectiveGainStatus,
    ProjectedConditionStatus,
    ProjectedObjectiveCondition,
)
from autonomous_mixing.core.records.objectives import (
    ObjectiveEvidence,
    ObjectiveEvidenceContradiction,
    validate_objective_approvals,
)
from autonomous_mixing.core.records.observation import MeasuredScalar
from autonomous_mixing.core.records.verification import (
    AbsoluteGuard,
    CheckStatus,
    ComparisonOperator,
    DeltaGuard,
    ImprovementCondition,
    ImprovementDirection,
    TargetCondition,
)
from autonomous_mixing.core.records.verification_evidence import EvidenceUnavailable, EvidenceUnavailableCode
from autonomous_mixing.core.verification.assessment import assess_verification
from autonomous_mixing.core.verification.evidence import match_evidence

_RMS = VersionRef("audio.sample_rms_dbfs", "1")
_COMPARISONS = {
    ComparisonOperator.LE: operator.le,
    ComparisonOperator.LT: operator.lt,
    ComparisonOperator.GE: operator.ge,
    ComparisonOperator.GT: operator.gt,
}
_MATCH_REASONS = {
    EvidenceUnavailableCode.MISSING: ObjectiveGainReason.MEASUREMENT_MISSING,
    EvidenceUnavailableCode.AMBIGUOUS: ObjectiveGainReason.MEASUREMENT_AMBIGUOUS,
    EvidenceUnavailableCode.SETTINGS_MISMATCH: ObjectiveGainReason.SETTINGS_MISMATCH,
    EvidenceUnavailableCode.INVALID_SOURCE: ObjectiveGainReason.INVALID_SOURCE,
    EvidenceUnavailableCode.SUBJECT_MISMATCH: ObjectiveGainReason.SUBJECT_MISMATCH,
    EvidenceUnavailableCode.SOURCE_METADATA_MISMATCH: ObjectiveGainReason.SOURCE_METADATA_MISMATCH,
    EvidenceUnavailableCode.UNAVAILABLE_RESULT: ObjectiveGainReason.RESULT_UNAVAILABLE,
    EvidenceUnavailableCode.UNIT_MISMATCH: ObjectiveGainReason.UNIT_MISMATCH,
}


def _failure(reason, *, unsupported=False, inputs=None, projection=None):
    return ObjectiveGainCalculation(
        OBJECTIVE_GAIN_ALGORITHM,
        ObjectiveGainStatus.UNSUPPORTED if unsupported else ObjectiveGainStatus.UNAVAILABLE,
        reason,
        inputs,
        None,
        projection,
    )


def _number(compute):
    try:
        return require_finite_result(compute, "objective arithmetic")
    except ValueError:
        return None


def _prepare(situation, objectives, policy, renderer, processing_spec):
    require_instance(situation, Situation, "calculation situation")
    require_tuple_of(objectives, ObjectiveEvidence, "calculation objectives", nonempty=False, distinct=False)
    require_instance(policy, ActionAdmissionPolicy, "calculation policy")
    require_instance(renderer, RendererCapabilities, "calculation renderer")
    require_instance(processing_spec, ProcessingSpec, "calculation processing specification")
    state = situation.state
    if state.daw is not None:
        return _failure(ObjectiveGainReason.UNSUPPORTED_NATIVE, unsupported=True)
    if (
        state.equalization is not None
        or policy.eq_permissions
        or renderer.bell_eq is not None
        or processing_spec.eq_rule is not None
    ):
        return _failure(ObjectiveGainReason.UNSUPPORTED_EQ, unsupported=True)
    if (
        processing_spec.precision is not NumericalPrecision.FLOAT64
        or processing_spec.gain_rule is not GainRule.DB_AMPLITUDE
        or processing_spec.level_policy is not LevelPolicy.PRESERVE
    ):
        return _failure(ObjectiveGainReason.UNSUPPORTED_PROCESSING, unsupported=True)
    if len(objectives) != 1:
        return _failure(ObjectiveGainReason.OBJECTIVE_COUNT, unsupported=True)
    (evidence,) = objectives
    approval = evidence.approval
    if (
        approval.metric != _RMS
        or approval.operator not in (ComparisonOperator.LE, ComparisonOperator.GE)
        or approval.threshold.unit != "dBFS"
        or approval.scope.frequency_range is not None
    ):
        return _failure(ObjectiveGainReason.UNSUPPORTED_OBJECTIVE, unsupported=True)
    validate_objective_approvals((approval,), situation.criteria, state.snapshot)
    assessment = evidence.assessment
    if assessment is None:
        return _failure(ObjectiveGainReason.UNASSESSED)
    observed = assessment.assessed.observations
    current = situation.observations
    if (
        assessment.assessed.state != state
        or assessment.criteria != situation.criteria
        or len(observed) != len(current)
        or {o.observation_id: o for o in observed} != {o.observation_id: o for o in current}
    ):
        raise ValueError(
            "objective calculation assessment is not bound to the exact current state, criteria and observations"
        )
    if assess_verification(assessment) != evidence.result:
        raise ObjectiveEvidenceContradiction("objective calculation result does not reproduce from its assessment")
    definitions = {m.condition_id: m.definition for m in assessment.measurements}
    definition = definitions[approval.condition_id]
    matched = match_evidence(definition, assessment.assessed)
    if isinstance(matched, EvidenceUnavailable):
        return _failure(_MATCH_REASONS[matched.code])
    observation = matched.observation
    if len(observation.artifact_ids) != 1 or len(definition.sources) != 1:
        return _failure(ObjectiveGainReason.UNSUPPORTED_SOURCE, unsupported=True)
    artifact = state.audio.artifact_for(observation.artifact_ids[0])
    if artifact.kind is not ArtifactKind.STEM:
        return _failure(ObjectiveGainReason.UNSUPPORTED_SOURCE, unsupported=True)
    end = _number(lambda: artifact.timeline_start_seconds + artifact.frame_count / artifact.sample_rate_hz)
    if end is None:
        return _failure(ObjectiveGainReason.UNREPRESENTABLE)
    if (
        approval.scope.time_range.start_seconds != artifact.timeline_start_seconds
        or approval.scope.time_range.end_seconds != end
    ):
        return _failure(ObjectiveGainReason.UNSUPPORTED_WINDOW, unsupported=True)
    caps = build_action_capability_view(
        state=state, scope=situation.scope, context=situation.context, policy=policy, renderer=renderer
    )
    if caps != situation.capabilities:
        raise ValueError("calculation capability values differ from policy, renderer, scope or context")
    gain = next((g for g in state.processing.track_gains if g.track_id == approval.track_id), None)
    if gain is None:
        return _failure(ObjectiveGainReason.CURRENT_GAIN_MISSING)
    control = next((c for c in caps.gain_actions if c.track_id == approval.track_id), None)
    met = _COMPARISONS[approval.operator](observation.result.value, approval.threshold.value)
    if evidence.check.status is not (CheckStatus.PASS if met else CheckStatus.FAIL):
        raise ObjectiveEvidenceContradiction("objective calculation check contradicts matched RMS")
    inputs = ObjectiveGainInputs(
        state.project_id,
        state.revision,
        approval.condition_id,
        approval.metric,
        approval.scope,
        (observation.observation_id,),
        gain.gain_db,
        observation.result.value,
        approval.threshold.value,
        approval.operator,
        met,
        None if control is None else control.bounds.minimum_db,
        None if control is None else control.bounds.maximum_db,
    )
    return {"inputs": inputs, "criteria": situation.criteria, "definitions": definitions, "definition": definition}


def _pending(condition_id, reason):
    return ProjectedObjectiveCondition(condition_id, ProjectedConditionStatus.NOT_PROJECTED, None, None, reason)


def _project(context, candidate):
    inputs = context["inputs"]
    predicted = _number(lambda: inputs.current_rms_dbfs + (candidate - inputs.current_gain_db))
    if predicted is None:
        return ObjectiveGainProjection(
            OBJECTIVE_GAIN_ALGORITHM,
            ObjectiveGainStatus.UNAVAILABLE,
            ObjectiveGainReason.UNREPRESENTABLE,
            inputs,
            candidate,
            None,
            None,
            (),
        )
    criteria = context["criteria"]
    checks = []
    for condition in (*criteria.targets, *criteria.improvements, *criteria.guards):
        if isinstance(condition, DeltaGuard):
            checks.append(_pending(condition.condition_id, "Delta-guard baseline projection is outside C1"))
            continue
        if isinstance(condition, TargetCondition) and condition.condition_id != inputs.objective_id:
            checks.append(_pending(condition.condition_id, "Another target is outside the chosen objective"))
            continue
        if context["definitions"][condition.condition_id] != context["definition"]:
            checks.append(_pending(condition.condition_id, "Metric, scope, settings or source definition differs"))
            continue
        if isinstance(condition, ImprovementCondition):
            value = _number(
                lambda: (
                    inputs.current_rms_dbfs - predicted
                    if condition.direction is ImprovementDirection.LOWER
                    else predicted - inputs.current_rms_dbfs
                )
            )
            if value is None:
                checks.append(_pending(condition.condition_id, "Improvement difference is not representable"))
                continue
            threshold = condition.minimum_delta
            passed = value >= threshold.value
        else:
            value = predicted
            threshold = condition.threshold
            passed = _COMPARISONS[condition.operator](value, threshold.value)
        checks.append(
            ProjectedObjectiveCondition(
                condition.condition_id,
                ProjectedConditionStatus.SATISFIED if passed else ProjectedConditionStatus.VIOLATED,
                MeasuredScalar(value, "dBFS"),
                threshold,
                "Linear same-stem RMS prediction, not a measured check",
            )
        )
    within = inputs.minimum_gain_db is not None and inputs.minimum_gain_db <= candidate <= inputs.maximum_gain_db
    return ObjectiveGainProjection(
        OBJECTIVE_GAIN_ALGORITHM,
        ObjectiveGainStatus.COMPUTED,
        None,
        inputs,
        candidate,
        predicted,
        within,
        tuple(checks),
    )


def calculate_objective_gain(
    *,
    situation: Situation,
    objectives: tuple[ObjectiveEvidence, ...],
    policy: ActionAdmissionPolicy,
    renderer: RendererCapabilities,
    processing_spec: ProcessingSpec,
) -> ObjectiveGainCalculation:
    """Offer a central gain for one supported unmet objective, or explicit met/unavailable/unsupported data.

    This is not a decision, gate, permission, measured verification result, or prediction of complete acceptance.
    """
    context = _prepare(situation, objectives, policy, renderer, processing_spec)
    if isinstance(context, ObjectiveGainCalculation):
        return context
    inputs = context["inputs"]
    if inputs.target_met:
        return ObjectiveGainCalculation(
            OBJECTIVE_GAIN_ALGORITHM, ObjectiveGainStatus.TARGET_MET, None, inputs, None, None
        )
    if inputs.minimum_gain_db is None:
        return _failure(ObjectiveGainReason.GAIN_CONTROL_MISSING, inputs=inputs)
    central = _number(lambda: inputs.current_gain_db + (inputs.target_rms_dbfs - inputs.current_rms_dbfs))
    if central is None:
        return _failure(ObjectiveGainReason.UNREPRESENTABLE, inputs=inputs)
    projection = _project(context, central)
    if projection.status is not ObjectiveGainStatus.COMPUTED:
        return _failure(projection.reason, inputs=inputs, projection=projection)
    if not projection.within_gain_bounds:
        return _failure(ObjectiveGainReason.OUTSIDE_BOUNDS, inputs=inputs, projection=projection)
    for check in projection.conditions:
        if check.condition_id == inputs.objective_id and check.status is ProjectedConditionStatus.VIOLATED:
            return _failure(ObjectiveGainReason.CENTRAL_BOUNDARY_MISS, inputs=inputs, projection=projection)
        if (
            check.condition_id in {g.condition_id for g in situation.criteria.guards if isinstance(g, AbsoluteGuard)}
            and check.status is ProjectedConditionStatus.VIOLATED
        ):
            return _failure(ObjectiveGainReason.ABSOLUTE_GUARD_CONFLICT, inputs=inputs, projection=projection)
    # Available failed improvements do not necessarily reject a reached target in the existing verifier.
    return ObjectiveGainCalculation(
        OBJECTIVE_GAIN_ALGORITHM, ObjectiveGainStatus.COMPUTED, None, inputs, central, projection
    )


def project_objective_gain(
    *,
    situation: Situation,
    objectives: tuple[ObjectiveEvidence, ...],
    policy: ActionAdmissionPolicy,
    renderer: RendererCapabilities,
    processing_spec: ProcessingSpec,
    candidate_absolute_gain_db: float,
) -> ObjectiveGainProjection:
    """Report a supplied candidate exactly, including out-of-bounds/failing checks, without rewriting or permission."""
    candidate = require_finite(candidate_absolute_gain_db, "candidate absolute gain")
    context = _prepare(situation, objectives, policy, renderer, processing_spec)
    if isinstance(context, ObjectiveGainCalculation):
        return ObjectiveGainProjection(
            OBJECTIVE_GAIN_ALGORITHM, context.status, context.reason, context.inputs, None, None, None, ()
        )
    return _project(context, candidate)
