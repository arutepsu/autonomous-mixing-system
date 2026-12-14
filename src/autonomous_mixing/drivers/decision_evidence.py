"""Read-only R5A provenance checks; owns no provider transport, DSP, coordinator or journal writes."""

from autonomous_mixing.adapters.decision_agent.config import ClaudeConfig
from autonomous_mixing.adapters.decision_agent.coverage import (
    HypothesisCoverageContext,
    MaskingCoverageContext,
    mapping_sha256,
)
from autonomous_mixing.adapters.decision_agent.dynamics import dynamics_interface_of
from autonomous_mixing.adapters.decision_agent.equalization import EqInterfaceContext, eq_interface_of
from autonomous_mixing.adapters.decision_agent.objective_calculation import ObjectiveCalculationContext
from autonomous_mixing.adapters.decision_agent.prompt import build_claude_request, interface_versions, provider_identity
from autonomous_mixing.core.loop.objectives import objective_evidence_at
from autonomous_mixing.core.records.analysis import AnalysisResponse
from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.daw_correction import DawCorrectionSuspended
from autonomous_mixing.core.records.decision import DecisionResponse
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceRejected, DecisionEvidenceVerified
from autonomous_mixing.core.records.decision_exchange import ExchangeFound, call_key_of
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.masking_diagnosis import measurement_policy_of
from autonomous_mixing.core.records.objectives import ObjectiveApprovalSet
from autonomous_mixing.core.records.provider_run import (
    HypothesisProviderRunBinding,
    OfflineObjectiveAgentBinding,
    ProviderRunBinding,
)
from autonomous_mixing.core.records.results import PortFailure, Success
from autonomous_mixing.core.records.run_trace import DispatchIntent, OperationKind, OperationObserved
from autonomous_mixing.core.records.verification_evidence import StateEvidence


class ConfiguredDecisionEvidenceSource:
    """Rebuild the full exact R4 request, including public payload and withheld local binding.

    analysis_verifier is the configured directional analyzer (verify_evidence); no second file reader or database.
    It is required when a stored response contains P1 observations. Constructor performs no I/O.
    coverage (ADR-048) must hold exactly the run binding's frozen diagnosis policy.
    objective_context (C2b, ADR-068) is required exactly for the offline objective owner, in both selection modes, and
    must carry that exact binding; every verification reprojects with it and so recalculates a selected report.
    """

    def __init__(
        self,
        *,
        binding: ProviderRunBinding,
        config: ClaudeConfig,
        audit,
        analysis_verifier=None,
        coverage=None,
        eq_context=None,
        objective_context=None,
        dynamics_context=None,
    ):
        require_instance(binding, ProviderRunBinding, "provider binding")
        if type(binding) is OfflineObjectiveAgentBinding:
            if type(objective_context) is not ObjectiveCalculationContext:
                raise ValueError("the offline objective owner requires its objective calculation context")
            if objective_context.request.provider_binding != binding:
                raise ValueError("the objective calculation context's binding differs from the frozen run binding")
        elif objective_context is not None:
            raise ValueError("an objective calculation context is accepted only for the offline objective owner")
        require_instance(config, ClaudeConfig, "provider config")
        if eq_context is not None:
            require_instance(eq_context, EqInterfaceContext, "EQ context")
        prompt, schema = interface_versions(eq_context, dynamics_context)
        if (binding.provider, binding.prompt, binding.response_schema) != (provider_identity(config), prompt, schema):
            raise ValueError("provider configuration differs from frozen run binding")
        if isinstance(binding, HypothesisProviderRunBinding):
            require_instance(coverage, HypothesisCoverageContext, "hypothesis coverage")
            if mapping_sha256(coverage) != binding.mapping_sha256:
                raise ValueError("coverage band mapping differs from the frozen run binding")
        if coverage is not None:
            require_instance(coverage, MaskingCoverageContext, "coverage")
            if coverage.policy != binding.diagnosis_policy:
                raise ValueError("coverage policy differs from the frozen run binding")
        self._eq_context = eq_context
        self._dynamics_context = dynamics_context
        self._objective_context = objective_context
        self._coverage = coverage
        self._binding, self._config, self._audit, self._analysis = binding, config, audit, analysis_verifier

    @property
    def binding(self):
        return self._binding

    @property
    def objective_context(self):
        return self._objective_context

    def verify(self, situation, result, objectives=()):
        """``objectives`` is the call's objective evidence (ADR-046); the rebuilt request must include the same."""
        call = call_key_of(situation)
        value = result.value if isinstance(result, Success) else result
        if not isinstance(value, (DecisionResponse, PortFailure)):
            return DecisionEvidenceRejected(call, "invalid decision port result")
        found = self._audit.read(call)
        if not isinstance(found, ExchangeFound):
            return DecisionEvidenceRejected(call, "exchange is missing or unavailable; no provider-backed use/retry")
        record = found.record
        try:
            expected = build_claude_request(
                situation,
                config=self._config,
                exchange_id=record.request.exchange_id,
                requested_at=record.request.requested_at,
                objectives=tuple(objectives),
                coverage=self._coverage,
                eq_context=self._eq_context,
                objective_context=self._objective_context,
                dynamics_context=self._dynamics_context,
            )
            if expected != record.request:
                raise ValueError("exact Situation-derived request differs from the recorded exchange")
            return DecisionEvidenceVerified(situation, value, record)
        except ValueError as error:
            return DecisionEvidenceRejected(call, str(error))

    def verify_run(self, snapshot):
        """No writes and no reconstruction of missing evidence; fail closed across both stores."""
        requests = [e.payload for e in snapshot.events if isinstance(e.payload, RunRequest)]
        if len(requests) != 1 or requests[0].provider_binding != self.binding:
            return "stored run/provider binding is missing or changed"
        try:
            if self._dynamics_context is not None and dynamics_interface_of(requests[0]) != self._dynamics_context:
                return "stored run dynamics profile, rule or capability differs from the evidence context"
            if eq_interface_of(requests[0]) != self._eq_context:
                return "stored run EQ interface selection differs from the evidence context"
        except ValueError as error:
            return str(error)
        context = self._objective_context
        if context is not None and (
            context.request != requests[0] or context.selection != requests[0].provider_binding.objective_calculator
        ):
            # Semantic comparison of the frozen request and stored selection, never service-object identity.
            return "stored run objective calculation selection or request differs from the evidence context"
        intents = {}
        proofs = {}
        rejected = set()
        approvals = ()
        prefix = []
        observed_calls = set()
        recorded_evidence = ()
        try:
            for event in snapshot.events:
                payload = event.payload
                prefix.append(payload)
                if isinstance(payload, DispatchIntent):
                    if rejected and payload.operation is OperationKind.DECIDE:
                        return "decision dispatched after rejected provider evidence; never resume or resend"
                    intents[event.event_id] = payload
                elif isinstance(payload, DecisionEvidenceRejected):
                    # The loop's fail-closed terminal record: the call's result was never used. It must close exactly
                    # one earlier decision intent and is never a substitute for verified evidence.
                    matching = [
                        i
                        for i in intents.values()
                        if i.operation is OperationKind.DECIDE and call_key_of(i.request) == payload.call
                    ]
                    if len(matching) != 1:
                        return "rejected provider evidence has no unique earlier decision intent"
                    if payload.call in rejected or payload.call in proofs:
                        return "duplicate provider evidence"
                    rejected.add(payload.call)
                elif isinstance(payload, ObjectiveApprovalSet):
                    if approvals:
                        return "the run records its objective approvals more than once"
                    approvals = payload.approvals
                elif isinstance(payload, DecisionEvidenceVerified):
                    result = payload.result if isinstance(payload.result, PortFailure) else Success(payload.result)
                    # ADR-046: the same objective evidence the loop computed from the trace before this call
                    objectives = objective_evidence_at(prefix, approvals, payload.situation.state)
                    checked = (self.verify(payload.situation, result, objectives) if objectives
                               else self.verify(payload.situation, result))  # fmt: skip
                    if checked != payload:
                        return "stored provider exchange is missing, changed or incomplete"
                    matching = [
                        i
                        for i in intents.values()
                        if i.operation is OperationKind.DECIDE and i.request == payload.situation
                    ]
                    if len(matching) != 1:
                        return "provider evidence has no unique earlier decision intent"
                    call = call_key_of(payload.situation)
                    if call in proofs:
                        return "duplicate provider evidence"
                    proofs[call] = payload
                elif isinstance(payload, DawCorrectionSuspended):
                    if payload.observations != recorded_evidence:
                        return "checkpoint observation cache differs from the exact recorded analysis evidence"
                elif isinstance(payload, OperationObserved):
                    intent = intents.get(payload.intent_id)
                    if intent is None:
                        return "evidence observation has no intent"
                    if payload.operation is OperationKind.ANALYZE and isinstance(payload.outcome, AnalysisResponse):
                        response = payload.outcome
                        state = intent.request.state
                        recorded_evidence = tuple(
                            e for e in recorded_evidence if e.state.revision != state.revision
                        ) + (StateEvidence(state, response.observations, requests[0].alignment),)
                        required = {o.observation_id for o in response.observations if o.metric.name.startswith("p1.")}
                        refs = {r.observation_id: r for r in response.evidence}
                        if required:
                            source = measurement_policy_of(self.binding.diagnosis_policy)
                            frozen_digest = source.measurement_plan.prepared_digest
                            if not required <= set(refs) or any(
                                refs[i].prepared_digest != frozen_digest for i in required
                            ):
                                return "P1 evidence associations are missing or use another frozen plan"
                            if self._analysis is None:
                                return "no configured P1 evidence verifier"
                            self._analysis.verify_evidence(response, state=intent.request.state)
                    elif payload.operation is OperationKind.DECIDE:
                        proof = proofs.get(call_key_of(intent.request))
                        if call_key_of(intent.request) in rejected:
                            return "decision observation for a call whose provider evidence was rejected"
                        if proof is None or proof.result != payload.outcome:
                            return "decision observation lacks its exact preceding provider evidence"
                        observed_calls.add(call_key_of(intent.request))
        except ValueError as error:
            return str(error)
        dispatched = {call_key_of(i.request) for i in intents.values() if i.operation is OperationKind.DECIDE}
        if dispatched != set(proofs) | rejected or set(proofs) != observed_calls:
            return "interrupted decision dispatch/proof/observation; never resume or resend"
        return None
