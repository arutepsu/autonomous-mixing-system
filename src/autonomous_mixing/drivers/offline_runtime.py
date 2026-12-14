"""Owned audited offline gain/bell-EQ/ducking composition.

Typed library entry point only; no CLI, MIDI, plugin control, reference input or fault detector. External provider
transport, clock and identities are injectable. Analysis/rendering/admission/verification/recovery remain real.
Reopen verifies recorded evidence for inspection only; the existing offline coordinator never resumes a run.
"""

import json
from collections.abc import Mapping
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path

from autonomous_mixing.adapters.decision_agent.claude import ClaudeDecisionMaker
from autonomous_mixing.adapters.decision_agent.config import ClaudeConfig
from autonomous_mixing.adapters.decision_agent.dynamics import dynamics_interface_of
from autonomous_mixing.adapters.decision_agent.equalization import (
    ContextualInterfaceContext,
    MixedInterfaceContext,
    ProblemInterfaceContext,
    eq_interface_of,
)
from autonomous_mixing.adapters.decision_agent.prompt import config_from_identity, interface_versions, provider_identity
from autonomous_mixing.adapters.decision_agent.transport import ClaudeMessagesTransport
from autonomous_mixing.adapters.dsp_analysis.analysis_router import AnalysisRouter
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import (
    ANALYZER,
    BAND_ANALYZER,
    FileAudioAnalyzer,
    FileBandSpectrumAnalyzer,
)
from autonomous_mixing.adapters.dsp_analysis.file_descriptive import ANALYZER as MB1_ANALYZER
from autonomous_mixing.adapters.dsp_analysis.file_descriptive import FileDescriptiveAnalyzer
from autonomous_mixing.adapters.dsp_analysis.file_ducking import ANALYZER as DUCKING_ANALYZER
from autonomous_mixing.adapters.dsp_analysis.file_ducking import (
    CURRENT_PAIR_ANALYZER,
    PROCESSING_ANALYZER,
    FileCurrentPairAnalyzer,
    FileDuckingAnalyzer,
    FileProcessingControlAnalyzer,
    current_pair_definitions_for,
    definitions_for,
    processing_control_definitions_for,
)
from autonomous_mixing.adapters.journal.decision_exchange import SqliteDecisionExchangeStore
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.adapters.rendering.run_renderer import FileRunRenderer
from autonomous_mixing.adapters.rendering.state_integrity import FileStateIntegrityInspector
from autonomous_mixing.core.loop.coordinator import run
from autonomous_mixing.core.loop.transitions import derive_candidate_project_state
from autonomous_mixing.core.records.acceptance import AcceptedReference
from autonomous_mixing.core.records.actions import ExecutionReceipt
from autonomous_mixing.core.records.analysis import AnalysisResponse
from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.decision import DecisionResponse, ProposeVerificationAction
from autonomous_mixing.core.records.decision_exchange import canonical_json
from autonomous_mixing.core.records.feedback import ActionFeedback, DecisionFeedback
from autonomous_mixing.core.records.invariants import require_instance, require_text
from autonomous_mixing.core.records.provider_run import OfflineAgentBinding
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run import AttemptDisposition, CorrectionAttempt
from autonomous_mixing.core.records.run_trace import DispatchIntent, OperationKind, OperationObserved, TerminalSnapshot
from autonomous_mixing.core.records.verification import (
    AssessmentMode,
    BoundProblemFeedbackCriteria,
    CheckStatus,
    ProblemFeedbackCriteria,
    VerificationResult,
)
from autonomous_mixing.core.records.verification_assessment import (
    TargetedVerificationAssessment,
    VerificationAssessment,
)
from autonomous_mixing.core.records.verification_evidence import StateEvidence
from autonomous_mixing.core.verification.assessment import assess_verification
from autonomous_mixing.drivers.decision_evidence import ConfiguredDecisionEvidenceSource
from autonomous_mixing.drivers.offline_descriptive import DescriptiveDiagnosis as _DescriptiveDiagnosis
from autonomous_mixing.drivers.public_runtime import verify_public_bundle


def _settings(roots, limits, maximum):
    require_instance(limits, ProcessingLimits, "processing limits")
    if type(maximum) is not int or maximum < 1:
        raise ValueError("max audit record bytes must be a positive integer")
    if not isinstance(roots, Mapping):
        raise ValueError("offline roots must be a mapping")
    roots = dict(roots)
    if not roots:
        raise ValueError("offline roots must not be empty")
    for key, path in roots.items():
        require_text(key, "root key")
        require_text(path, "root path")
    return {
        "schema": 1,
        "roots": roots,
        "max_file_bytes": limits.max_file_bytes,
        "max_decoded_bytes": limits.max_decoded_bytes,
        "max_audit_record_bytes": maximum,
    }


def _validate(request, settings, *, controller_policy=None):
    if "public_bundle" in settings:
        recorded = settings["public_bundle"]
        if (
            verify_public_bundle(
                request, settings["roots"], recorded["manifest_path"], controller_policy=controller_policy
            )
            != recorded
        ):
            raise ValueError("public intake receipt changed")
    require_instance(request, RunRequest, "run request")
    structured = request.configuration.context.structured
    if structured is not None:
        allowed_constraints = {
            request.policy.reference,
            request.renderer_capabilities.reference,
            request.processing_spec.reference,
        }
        criteria = request.configuration.criteria
        from autonomous_mixing.core.records.identifiers import VersionRef

        allowed_constraints.add(VersionRef(criteria.criteria_id.value, criteria.version))
        for fact in structured.facts:
            if fact.kind.value == "constraint":
                for assertion in fact.assertions:
                    if assertion.value.reference not in allowed_constraints:
                        raise ValueError("context constraint reference is not an executable constraint of this run")
    if request.daw_session is not None or request.initial_state.daw is not None:
        raise ValueError("offline runtime cannot control a DAW session")
    dynamics = dynamics_interface_of(request)
    context = eq_interface_of(request)
    if context is None and dynamics is None:
        raise ValueError("offline EQ runtime requires the stored EQ processing rule")
    allowed = (ANALYZER, BAND_ANALYZER, MB1_ANALYZER)
    ducking = dynamics or (
        context
        if isinstance(context, MixedInterfaceContext)
        or isinstance(context, ProblemInterfaceContext)
        and context.processing.ducking_rule is not None
        else None
    )
    if ducking is not None:
        analyzer = (
            PROCESSING_ANALYZER
            if isinstance(context, (ContextualInterfaceContext, ProblemInterfaceContext))
            else CURRENT_PAIR_ANALYZER
            if isinstance(context, MixedInterfaceContext)
            else DUCKING_ANALYZER
        )
        allowed = (*allowed, analyzer)
        if isinstance(context, (ContextualInterfaceContext, ProblemInterfaceContext)):
            allowed = (*allowed, CURRENT_PAIR_ANALYZER)
        (pair,) = ducking.policy.ducking_permissions
        inputs = {g.track_id: g.input_artifact for g in request.initial_state.processing.track_gains}
        if not {pair.target_track_id, pair.control_track_id} <= inputs.keys():
            raise ValueError("dynamics runtime requires both fixed stem inputs")
        definition_factory = (
            processing_control_definitions_for
            if isinstance(context, (ContextualInterfaceContext, ProblemInterfaceContext))
            else current_pair_definitions_for
            if isinstance(context, MixedInterfaceContext)
            else definitions_for
        )
        expected = definition_factory(
            inputs[pair.target_track_id], inputs[pair.control_track_id],
            specification=request.configuration.analysis_spec.ref, alignment=request.alignment,
        )  # fmt: skip
        actual = tuple(d for d in request.analysis_definitions if d.analyzer == analyzer)
        if set(actual) != set(expected) or (
            not isinstance(request.configuration.criteria, ProblemFeedbackCriteria)
            and any(m.definition.analyzer == analyzer for m in request.measurements)
        ):
            raise ValueError("dynamics measurements must bind the frozen pair and remain descriptive")
    if any(d.analyzer not in allowed for d in request.analysis_definitions):
        raise ValueError("offline runtime supports only declared level, band-spectrum and MB1 analyzers")
    required = {request.output_root_key, *(b.root_key for b in request.root_bindings)}
    if not required <= settings["roots"].keys():
        raise ValueError("a required audio root is not configured")
    return context, dynamics


def build_offline_components(request, roots, limits, *, clock, identities):
    """Shared measured/rendered/verified path for model and configured-rule decisions."""
    read = dict(max_file_bytes=limits.max_file_bytes, max_decoded_bytes=limits.max_decoded_bytes)
    routes = {
        ANALYZER: FileAudioAnalyzer(roots, clock=clock, identities=identities, **read),
        BAND_ANALYZER: FileBandSpectrumAnalyzer(roots, clock=clock, identities=identities, **read),
        MB1_ANALYZER: FileDescriptiveAnalyzer(roots, clock=clock, identities=identities, **read),
    }
    dynamics = dynamics_interface_of(request)
    eq_context = eq_interface_of(request)
    ducking = dynamics or (
        eq_context
        if isinstance(eq_context, MixedInterfaceContext)
        or isinstance(eq_context, ProblemInterfaceContext)
        and eq_context.processing.ducking_rule is not None
        else None
    )
    if ducking is not None:
        (permission,) = ducking.policy.ducking_permissions
        analyzer = (
            PROCESSING_ANALYZER
            if isinstance(eq_context, (ContextualInterfaceContext, ProblemInterfaceContext))
            else CURRENT_PAIR_ANALYZER
            if isinstance(eq_context, MixedInterfaceContext)
            else DUCKING_ANALYZER
        )
        factory = (
            FileProcessingControlAnalyzer
            if isinstance(eq_context, (ContextualInterfaceContext, ProblemInterfaceContext))
            else FileCurrentPairAnalyzer
            if isinstance(eq_context, MixedInterfaceContext)
            else FileDuckingAnalyzer
        )
        extra = {}
        if isinstance(eq_context, (ContextualInterfaceContext, ProblemInterfaceContext)):
            fixed = next(
                g.input_artifact
                for g in request.initial_state.processing.track_gains
                if g.track_id == permission.control_track_id
            )
            extra["control_root_key"] = next(
                b.root_key for b in request.root_bindings if b.artifact_id == fixed.artifact_id
            )
            routes[CURRENT_PAIR_ANALYZER] = FileCurrentPairAnalyzer(
                roots, permission=permission, alignment=request.alignment, clock=clock, identities=identities, **read
            )
        routes[analyzer] = factory(
            roots, permission=permission, alignment=request.alignment,
            clock=clock, identities=identities, **read, **extra,
        )  # fmt: skip
    analyzer = AnalysisRouter(routes)
    renderer = FileRunRenderer(roots, limits=ProcessingLimits(**read))
    inspector = FileStateIntegrityInspector(roots, **read)
    return analyzer, renderer, inspector


def _validate_problem_report(request, snapshot):
    """Cross-record membership checks, not waveform reanalysis or database authenticity."""

    def unique(items, key, label):
        found = {}
        for item in items:
            identity = key(item)
            if identity in found:
                raise ValueError(f"duplicate {label} association")
            found[identity] = item
        return found

    payloads = [e.payload for e in snapshot.events]
    assessments = unique(
        (p for p in payloads if isinstance(p, VerificationAssessment)), lambda p: p.result_id, "assessment"
    )
    results = unique(
        (p for p in payloads if isinstance(p, VerificationResult)), lambda p: p.validation_result_id, "result"
    )
    if assessments.keys() != results.keys():
        raise ValueError("missing assessment/result association")
    attempts = [p for p in payloads if isinstance(p, CorrectionAttempt)]
    unique(attempts, lambda p: p.attempt_id, "attempt")
    by_result = unique(
        (p for p in attempts if p.validation is not None), lambda p: p.validation.validation_result_id, "attempt/result"
    )
    committed = unique(
        (c.event for c in snapshot.acceptances), lambda p: p.verification.validation_result_id, "acceptance/result"
    )
    feedbacks = unique(
        (
            p
            for p in payloads
            if isinstance(p, DecisionFeedback)
            and isinstance(p.outcome, ActionFeedback)
            and p.outcome.verification is not None
        ),
        lambda p: p.outcome.verification.validation_result_id,
        "feedback/result",
    )
    receipts = unique((p for p in payloads if isinstance(p, ExecutionReceipt)), lambda p: p.execution_id, "execution")
    evidence = {}
    evidence_positions = {}
    renders = {}
    decisions = []
    for position, payload in enumerate(payloads):
        if isinstance(payload, OperationObserved):
            event = next((e for e in snapshot.events if e.event_id == payload.intent_id), None)
            if event is None or not isinstance(event.payload, DispatchIntent):
                raise ValueError("recorded observation has no dispatch")
            intent = event.payload
            if payload.operation is OperationKind.ANALYZE and isinstance(payload.outcome, AnalysisResponse):
                bundle = StateEvidence(intent.request.state, payload.outcome.observations, request.alignment)
                revision = bundle.state.revision
                if revision in evidence and evidence[revision] != bundle:
                    raise ValueError("ambiguous recorded state evidence")
                evidence[revision] = bundle
                evidence_positions[revision] = position
            if payload.operation is OperationKind.RENDER and intent.execution_id in receipts:
                renders[intent.attempt_id] = (intent, receipts[intent.execution_id])
            if payload.operation is OperationKind.DECIDE and isinstance(payload.outcome, DecisionResponse):
                decisions.append(payload.outcome.decision)
    decisions = unique(decisions, lambda d: d.decision_id, "decision")
    assessment_positions = {p.result_id: i for i, p in enumerate(payloads) if isinstance(p, VerificationAssessment)}
    for cid, assessment in assessments.items():
        if assessment.criteria != request.configuration.criteria or assessment.measurements != request.measurements:
            raise ValueError("report assessment differs from frozen criteria or measurements")
        if assess_verification(assessment) != results[cid]:
            raise ValueError("report cannot reproduce recorded assessment")
        for bundle in (assessment.assessed, assessment.before, assessment.initial):
            if bundle is not None and (
                evidence.get(bundle.state.revision) != bundle
                or evidence_positions[bundle.state.revision] >= assessment_positions[cid]
            ):
                raise ValueError("report evidence differs from its recorded analysis/state")
        if assessment.mode is AssessmentMode.INITIAL:
            if assessment.assessed.state != request.initial_state or cid in by_result:
                raise ValueError("initial assessment is not the recorded runtime initial state")
            continue
        attempt = by_result.get(cid)
        feedback = feedbacks.get(cid)
        if attempt is not None:
            if (
                attempt.run_id != request.run_id
                or attempt.validation != results[cid]
                or assessment.assessed.state != attempt.candidate_state
                or assessment.before.state != attempt.before_state
            ):
                raise ValueError("report assessment does not match its actual attempt and baselines")
            decision_id, action_id = attempt.decision_id, attempt.action_id
        else:
            # Inconclusive verification/recovery legitimately records feedback without a CorrectionAttempt.
            if feedback is None or feedback.outcome.verification != results[cid] or cid in committed:
                raise ValueError("missing actual attempt or terminal feedback association")
            render = renders.get(feedback.outcome.attempt_id)
            if (
                render is None
                or render[0].request.before.state != assessment.before.state
                or feedback.candidate_revision != assessment.assessed.state.revision
                or feedback.before_revision != assessment.before.state.revision
                or render[1].execution_id != feedback.outcome.execution_id
            ):
                raise ValueError("feedback differs from the actual render and candidate")
            candidate = assessment.assessed.state
            derived = derive_candidate_project_state(
                assessment.before.state,
                render[1],
                feedback.outcome.action,
                candidate.audio.checkpoint_id,
                candidate.snapshot.captured_at,
            )
            if derived != candidate:
                raise ValueError("feedback candidate does not follow from the recorded execution")
            decision_id, action_id = feedback.decision_id, feedback.outcome.action.action_id
        if assessment.initial is None or assessment.initial.state != request.initial_state:
            raise ValueError("report initial evidence is not the actual runtime initial state")
        decision = decisions.get(decision_id)
        if decision is None or not isinstance(decision.outcome, ProposeVerificationAction):
            raise ValueError("attempt has no recorded verification proposal")
        if decision.outcome.action.action_id != action_id:
            raise ValueError("attempt differs from its recorded action")
        if attempt is not None:
            candidate = assessment.assessed.state
            derived = derive_candidate_project_state(
                attempt.before_state,
                attempt.execution,
                decision.outcome.action,
                candidate.audio.checkpoint_id,
                candidate.snapshot.captured_at,
            )
            if derived != candidate:
                raise ValueError("attempt candidate does not follow from its recorded proposal")
        if isinstance(request.configuration.criteria, BoundProblemFeedbackCriteria):
            if (
                not isinstance(assessment, TargetedVerificationAssessment)
                or assessment.selected_target_ids != decision.outcome.target_ids
            ):
                raise ValueError("selected targets differ from the admitted proposal")
        acceptance = committed.get(cid)
        if attempt is not None and attempt.disposition is AttemptDisposition.ACCEPTED:
            if (
                acceptance is None
                or acceptance.assessment != assessment
                or acceptance.verification != results[cid]
                or acceptance.execution != attempt.execution
                or acceptance.expected.state != attempt.before_state
                or acceptance.attempt_id != attempt.attempt_id
                or acceptance.decision_id != attempt.decision_id
                or acceptance.action != decision.outcome.action
            ):
                raise ValueError("retention does not match the recorded acceptance chain")
        elif acceptance is not None:
            raise ValueError("unretained attempt has an acceptance")
    if not set(by_result) <= set(results) or not set(committed) <= set(by_result):
        raise ValueError("orphaned attempt/acceptance result")
    head = snapshot.initial.state
    for attempt in attempts:
        if attempt.before_state != head:
            raise ValueError("attempt does not start from the previous accepted state")
        if attempt.disposition is AttemptDisposition.ACCEPTED:
            head = attempt.candidate_state
    if head != snapshot.accepted.state:
        raise ValueError("report retention differs from the accepted-state head")


def verification_report_of(request, snapshot):
    """Recorded verification dimensions for either controller; no DSP, provider or private reference."""
    require_instance(request, RunRequest, "recorded run request")
    if snapshot.run_id != request.run_id or snapshot.initial.state != request.initial_state:
        raise ValueError("verification report request does not match the recorded run")
    recorded = [e.payload for e in snapshot.events if isinstance(e.payload, RunRequest)]
    if snapshot.events and recorded != [request]:
        raise ValueError("verification report request differs from the frozen trace request")
    if isinstance(request.configuration.criteria, ProblemFeedbackCriteria):
        _validate_problem_report(request, snapshot)
    assessments = {
        e.payload.result_id: e.payload for e in snapshot.events if isinstance(e.payload, VerificationAssessment)
    }
    attempts = {
        e.payload.validation.validation_result_id: e.payload
        for e in snapshot.events
        if isinstance(e.payload, CorrectionAttempt) and e.payload.validation is not None
    }
    rows = []
    for event in snapshot.events:
        result = event.payload
        if not isinstance(result, VerificationResult):
            continue
        assessment = assessments.get(result.validation_result_id)
        if (
            assessment is None
            or assessment.criteria != request.configuration.criteria
            or assess_verification(assessment) != result
        ):
            raise ValueError("verification report cannot reproduce the recorded assessment")
        attempt = attempts.get(result.validation_result_id)
        by_id = {c.condition_id: c for c in result.checks}
        criteria = assessment.criteria

        def group(conditions):
            checks = [by_id[c.condition_id] for c in conditions]
            if not checks:
                return "not_configured"
            if any(c.status is CheckStatus.UNAVAILABLE for c in checks):
                return "insufficient_evidence"
            if any(c.status is CheckStatus.FAIL for c in checks):
                return "fail"
            if all(c.status is CheckStatus.NOT_APPLICABLE for c in checks):
                return "not_applicable"
            return "pass"

        rows.append(
            {
                "selected_targets": [c.value for c in getattr(assessment, "selected_target_ids", ())],
                "result_id": result.validation_result_id.value,
                "revision": assessment.assessed.state.revision.value,
                "mode": result.mode.value,
                "execution_status": "not_requested"
                if result.mode is AssessmentMode.INITIAL
                else "unestablished"
                if attempt is None or attempt.execution is None
                else attempt.execution.status.value,
                "retained": attempt is not None and attempt.disposition is AttemptDisposition.ACCEPTED,
                "verdict": result.verdict.value,
                "target_status": result.target_status.value,
                "improvement_status": group(criteria.improvements),
                "preservation_status": group(criteria.guards),
                "preservation_scope": "configured guards only; no claim of unmeasured characteristics",
                "residual_evidence": group(criteria.targets),
                "checks": [
                    {
                        "condition_id": c.condition_id.value,
                        "status": c.status.value,
                        "evidence_ids": [i.value for i in c.evidence_ids],
                    }
                    for c in result.checks
                ],
                "meaning": "Declared task evidence, not proof of calibrated detection or perceptual improvement.",
            }
        )
    # Failed executions may have only ActionFeedback, with no candidate assessment or CorrectionAttempt.
    for event in snapshot.events:
        entry = event.payload
        if not isinstance(entry, DecisionFeedback) or not isinstance(entry.outcome, ActionFeedback):
            continue
        feedback = entry.outcome
        if feedback.verification is not None or feedback.execution_status is None:
            continue
        rows.append(
            {
                "result_id": None,
                "revision": None if entry.candidate_revision is None else entry.candidate_revision.value,
                "mode": "attempt",
                "execution_status": feedback.execution_status.value,
                "retained": False,
                "verdict": "not_assessed",
                "target_status": "unknown",
                "improvement_status": "insufficient_evidence",
                "preservation_status": "insufficient_evidence",
                "preservation_scope": "no complete verification assessment",
                "residual_evidence": "insufficient_evidence",
                "checks": [],
                "meaning": "Execution did not establish a verifiable candidate; no improvement or preservation claim.",
            }
        )
    return tuple(rows)


class OfflineAgentRuntime:
    """One create-only offline run, with durable request, trace, acceptance and provider audit stores.

    No decision/diagnosis/analyzer/renderer injection. Provider transport creation is deferred until start. Reopened
    instances never construct a provider transport and cannot start, including interrupted offline runs.
    """

    @classmethod
    def create(
        cls,
        *,
        request,
        roots,
        directory,
        provider_config,
        api_key,
        limits,
        max_audit_record_bytes,
        clock,
        identities,
        provider_transport_factory=None,
        public_bundle=None,
    ):
        require_instance(request, RunRequest, "run request")
        require_instance(provider_config, ClaudeConfig, "provider configuration")
        require_text(api_key, "provider credential")
        if request.provider_binding is not None:
            raise ValueError("new offline request must not already have a provider binding")
        settings = _settings(roots, limits, max_audit_record_bytes)
        if public_bundle is not None:
            settings.update(schema=2, public_bundle=verify_public_bundle(request, roots, public_bundle))
        context, dynamics = _validate(request, settings)
        prompt, schema = interface_versions(context, dynamics)
        binding = OfflineAgentBinding(
            provider_identity(provider_config), prompt, schema, None, canonical_json(settings)
        )
        request = replace(request, provider_binding=binding)
        # Validate dependencies before creating a directory or store.
        if not callable(getattr(clock, "read", None)) or not callable(getattr(identities, "next_token", None)):
            raise ValueError("clock and identity sources are required")
        directory = Path(directory)
        directory.mkdir(exist_ok=False)
        with (directory / "request.json").open("x", encoding="utf-8") as file:
            file.write(dumps(encode(request)))
        self = cls._assemble(directory, request, settings, provider_config, clock, identities, create=True)
        self._api_key, self._factory = api_key, provider_transport_factory
        return self

    @classmethod
    def reopen(cls, directory):
        directory = Path(directory)
        request = decode(loads((directory / "request.json").read_text(encoding="utf-8")))
        require_instance(request, RunRequest, "recorded run request")
        if type(request.provider_binding) is not OfflineAgentBinding:
            raise ValueError("not an owned offline run")
        settings = json.loads(request.provider_binding.runtime_settings)
        if (
            set(settings)
            != (
                {"schema", "roots", "max_file_bytes", "max_decoded_bytes", "max_audit_record_bytes"}
                | ({"public_bundle"} if settings.get("schema") == 2 else set())
            )
            or type(settings["schema"]) is not int
            or settings["schema"] not in (1, 2)
        ):
            raise ValueError("unsupported offline runtime settings")
        checked = _settings(
            settings["roots"],
            ProcessingLimits(settings["max_file_bytes"], settings["max_decoded_bytes"]),
            settings["max_audit_record_bytes"],
        )
        if settings["schema"] == 2:
            checked.update(schema=2, public_bundle=settings["public_bundle"])
        if checked != settings:
            raise ValueError("offline runtime settings differ")
        _validate(request, settings)
        return cls._assemble(
            directory,
            request,
            settings,
            config_from_identity(request.provider_binding.provider),
            None,
            None,
            create=False,
        )

    @classmethod
    def _assemble(cls, directory, request, settings, provider_config, clock, identities, *, create):
        stack = ExitStack()
        try:
            self = cls()
            self._stack = stack
            self._closed = False
            self._can_start = create
            self.request, self.directory, self._settings, self._config = request, directory, settings, provider_config
            self.clock, self.identities = clock, identities
            self.journal = (
                SqliteRunJournal.create(
                    directory / "run.sqlite", request.run_id, AcceptedReference(request.initial_state, 0)
                )
                if create
                else SqliteRunJournal.open_read_only(directory / "run.sqlite", run_id=request.run_id)
            )
            stack.callback(self.journal.close)
            self.audit = (SqliteDecisionExchangeStore.create if create else SqliteDecisionExchangeStore.open)(
                directory / "decisions.sqlite",
                run_id=request.run_id,
                max_record_bytes=settings["max_audit_record_bytes"],
            )
            stack.callback(self.audit.close)
            self.evidence = ConfiguredDecisionEvidenceSource(
                binding=request.provider_binding,
                config=provider_config,
                audit=self.audit,
                eq_context=eq_interface_of(request),
                dynamics_context=dynamics_interface_of(request),
            )
            snapshot = self.snapshot
            recorded = [e.payload for e in snapshot.events if isinstance(e.payload, RunRequest)]
            if snapshot.initial.state != request.initial_state or (snapshot.events and recorded != [request]):
                raise ValueError("stored trace differs from its frozen offline request")
            if snapshot.events:
                problem = self.evidence.verify_run(snapshot)
                if problem is not None:
                    raise ValueError(f"stored offline evidence cannot be verified: {problem}")
            return self
        except BaseException:
            stack.close()
            raise

    @property
    def snapshot(self):
        if self._closed:
            raise ValueError("runtime is closed")
        result = self.journal.snapshot()
        if not isinstance(result, Success):
            raise ValueError("offline run store is unavailable")
        return result.value

    @property
    def verification_report(self):
        return verification_report_of(self.request, self.snapshot)

    @property
    def classification(self):
        snapshot = self.snapshot
        if not snapshot.events:
            return "not_started"
        return "finished" if isinstance(snapshot.events[-1].payload, TerminalSnapshot) else "interrupted_offline"

    def start(self):
        if self._closed or not self._can_start:
            raise ValueError("offline run cannot be started again or resumed")
        self._can_start = False
        if self.snapshot.events or self.snapshot.acceptances:
            raise ValueError("offline start requires an empty run store")
        settings = self._settings
        _validate(self.request, settings)
        roots = settings["roots"]
        read = dict(max_file_bytes=settings["max_file_bytes"], max_decoded_bytes=settings["max_decoded_bytes"])
        self.analyzer, self.renderer, self.inspector = build_offline_components(
            self.request, roots, ProcessingLimits(**read), clock=self.clock, identities=self.identities
        )
        dynamics = dynamics_interface_of(self.request)
        transport = (self._factory or (lambda cfg, key: ClaudeMessagesTransport(cfg, api_key=key)))(
            self._config, self._api_key
        )
        self._stack.callback(transport.close)
        self.decision_maker = ClaudeDecisionMaker(
            config=self._config,
            transport=transport,
            audit=self.audit,
            clock=self.clock,
            identities=self.identities,
            eq_context=eq_interface_of(self.request),
            dynamics_context=dynamics,
        )
        return run(
            self.request,
            analyzer=self.analyzer,
            diagnosis_source=_DescriptiveDiagnosis(self.identities),
            decision_maker=self.decision_maker,
            decision_evidence=self.evidence,
            renderer=self.renderer,
            integrity_inspector=self.inspector,
            journal=self.journal,
            clock=self.clock,
            identities=self.identities,
        )

    def close(self):
        if not self._closed:
            self._closed = True
            self._stack.close()

    def __enter__(self):
        if self._closed:
            raise ValueError("runtime is closed")
        return self

    def __exit__(self, *args):
        self.close()
