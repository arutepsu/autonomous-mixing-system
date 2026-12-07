"""R5B: owned programmatic DAW agent composition, used by ``daw start`` (R5C C2). No save/export or installation.

The caller supplies producer configuration via a typed RunRequest factory. Only external transports, clock and
identities are injectable; measurement, diagnosis, audit, admission, verification and recovery remain real.
"""

import hashlib
import json
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import replace

from autonomous_mixing.adapters.audio_io.integrity import check_resolved_wav_integrity
from autonomous_mixing.adapters.audio_io.limits import AudioReadLimits
from autonomous_mixing.adapters.audio_io.locations import resolve_artifact_location
from autonomous_mixing.adapters.decision_agent.claude import ClaudeDecisionMaker
from autonomous_mixing.adapters.decision_agent.config import ClaudeConfig
from autonomous_mixing.adapters.decision_agent.coverage import (
    HypothesisCoverageContext,
    MaskingCoverageContext,
    mapping_sha256,
)
from autonomous_mixing.adapters.decision_agent.prompt import PROMPT, config_from_identity, provider_identity
from autonomous_mixing.adapters.decision_agent.response import RESPONSE_SCHEMA
from autonomous_mixing.adapters.decision_agent.transport import ClaudeMessagesTransport
from autonomous_mixing.adapters.dsp_analysis.analysis_router import AnalysisRouter
from autonomous_mixing.adapters.dsp_analysis.directional_analysis import ANALYZER as P1_ANALYZER
from autonomous_mixing.adapters.dsp_analysis.directional_analysis import DirectionalMaskingAnalyzer
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import ANALYZER as LEVEL_ANALYZER
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import SAMPLE_PEAK_DBFS, SAMPLE_RMS_DBFS, FileAudioAnalyzer
from autonomous_mixing.adapters.dsp_analysis.masking_preparation import (
    MaskingPreparer,
    PreparationStoreError,
    dist10_long_band_fft_bins,
    load_prepared_plan,
)
from autonomous_mixing.adapters.dsp_analysis.partitions import LONG_BINS
from autonomous_mixing.adapters.fl_studio.controller import FlStudioParameterController
from autonomous_mixing.adapters.fl_studio.journal import JournalError, SqliteCommandJournal
from autonomous_mixing.adapters.fl_studio.transport import WinMMTransport
from autonomous_mixing.adapters.journal.decision_exchange import DecisionExchangeStoreError, SqliteDecisionExchangeStore
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode
from autonomous_mixing.adapters.journal.sqlite_run import RunStoreBusy, RunStoreError, SqliteRunJournal
from autonomous_mixing.adapters.rendering.export_handoff import FileExportHandoff
from autonomous_mixing.adapters.rendering.state_integrity import FileStateIntegrityInspector
from autonomous_mixing.adapters.rendering.workspaces import WorkspaceRoot
from autonomous_mixing.core.loop.coordinator import resume_daw, run_daw
from autonomous_mixing.core.loop.restart import reopen_daw_run
from autonomous_mixing.core.ports.coordinator_runtime import IdentitySource, RunClock
from autonomous_mixing.core.records.acceptance import AcceptedReference
from autonomous_mixing.core.records.artifacts import ArtifactKind
from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.daw_export import daw_required_outputs
from autonomous_mixing.core.records.decision_exchange import canonical_json
from autonomous_mixing.core.records.identifiers import RunId, VersionRef
from autonomous_mixing.core.records.invariants import require_instance
from autonomous_mixing.core.records.masking_diagnosis import (
    EXPERIMENTAL_DIAGNOSIS_METRICS,
    ExperimentalMaskingDiagnosisJob,
    ExperimentalMaskingDiagnosisPolicy,
    ExperimentalMaskingHypothesisPolicy,
    experimental_diagnosis_method,
    experimental_hypothesis_method,
    measurement_policy_of,
)
from autonomous_mixing.core.records.masking_measurement import (
    P1_FLOAT64_PROFILE,
    P1_PARTIAL_COMPLETION_REPORT,
    P1_PARTIAL_METRICS,
    MaskingMeasurementPlan,
    MaskingPreparationRequest,
    bound_specification,
)
from autonomous_mixing.core.records.objectives import (
    ApprovedObjective,
    ObjectiveApprovalSet,
    validate_objective_approvals,
)
from autonomous_mixing.core.records.observation import AnalysisScope
from autonomous_mixing.core.records.provider_run import DawAgentBinding, DawHypothesisAgentBinding
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run_report import RunSuspended
from autonomous_mixing.core.records.verification import ExploratoryFeedbackCriteria, MetricSelector
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition
from autonomous_mixing.drivers.daw_runtime import (
    DIAGNOSIS_MODES,
    HYPOTHESIS_MODE,
    MASKING_REPORTING,
    SCREENED_MODE,
    ConfigError,
    DawToolConfig,
    SystemClock,
    UuidIdentitySource,
    load_config,
)
from autonomous_mixing.drivers.decision_evidence import ConfiguredDecisionEvidenceSource
from autonomous_mixing.drivers.diagnosis_runtime import ConfiguredDiagnosisSource

OWNED_BINDINGS = (DawAgentBinding, DawHypothesisAgentBinding)  # exact types a recorded run may be reopened with


class RuntimeRefusal(ValueError):
    """A refusal caused by stored, live or file state rather than invalid input (R5C, ADR-043 Proposed).

    Existing artifacts, configuration drift from the recorded run, an unresumable classification or unverifiable
    stored evidence. It remains a ``ValueError`` so existing callers keep working; the CLI maps it to exit 4.
    """


def _positive(value, name):
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _validate(config, run_id, provider_config, api_key, *, recorded_provider=False):
    require_instance(config, DawToolConfig, "tool configuration")
    require_instance(run_id, RunId, "run ID")
    if not (recorded_provider and provider_config is None):  # reopen may take the recorded identity instead (C3)
        require_instance(provider_config, ClaudeConfig, "provider configuration")
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("explicit provider credentials required")
    if load_config(config.path) != config:
        raise ValueError("tool configuration differs from the validated configuration file")
    config.store_path(run_id.value)  # existing bounded local run-ID validation


# ADR-046: an approved objective must be a single-stem level target whose value follows simple linear gain on that
# stem. This is a limited assumption used only for the direction check; DAW processing need not follow it.
ELIGIBLE_OBJECTIVE_METRICS = frozenset({SAMPLE_RMS_DBFS, SAMPLE_PEAK_DBFS})


def _objective_text(approvals) -> str:
    return dumps(encode(tuple(approvals)))


def _early_objective_checks(approvals, created_at) -> None:
    """Checks that need no request: record types, eligible metrics, and declarations no later than run creation."""
    approvals = tuple(approvals)
    if any(not isinstance(a, ApprovedObjective) for a in approvals):
        raise ValueError("objective approvals must be ApprovedObjective records")
    for approval in approvals:
        if approval.metric not in ELIGIBLE_OBJECTIVE_METRICS:
            raise ValueError(f"objective {approval.condition_id}: {approval.metric.name}@{approval.metric.version} is "
                             "not an eligible objective metric (single-stem sample RMS or peak in dBFS only)")  # fmt: skip
        if approval.declared_by.recorded_at > created_at:
            raise ValueError(f"objective {approval.condition_id}: the approval is declared after run creation; it must "
                             "be declared before the run is created")  # fmt: skip


def _request_objective_checks(approvals, request) -> None:
    """Exact targets of the run's criteria, each measured on its own track's stem only."""
    validate_objective_approvals(tuple(approvals), request.configuration.criteria, request.initial_state.snapshot)
    measured = {m.condition_id: m.definition for m in request.measurements}
    for approval in approvals:
        sources = measured[approval.condition_id].sources
        if (
            len(sources) != 1
            or sources[0].kind is not ArtifactKind.STEM
            or sources[0].source_track_ids != (approval.track_id,)
        ):
            raise ValueError(f"objective {approval.condition_id} must be measured on its own track's stem only")


def _frozen_objectives(directory, digest, snapshot, request):
    """Reload the approvals frozen at creation (ADR-046); every mismatch refuses before any transport exists."""
    folder = directory / "objectives"
    recorded = [e.payload for e in snapshot.events if isinstance(e.payload, ObjectiveApprovalSet)]
    if digest is None:
        if folder.exists() or recorded:
            raise RuntimeRefusal("objective approval artifacts exist although the run recorded no approval digest")
        return ()
    names = sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []
    if names != [f"{digest}.json"]:
        raise RuntimeRefusal("the frozen objective approvals are missing or accompanied by other files")
    data = (folder / f"{digest}.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeRefusal("the frozen objective approvals were altered after run creation")
    try:
        approvals = decode(json.loads(data.decode("utf-8")))
        if not isinstance(approvals, tuple) or not approvals:
            raise ValueError("not a nonempty tuple of approvals")
        _request_objective_checks(approvals, request)
    except (ValueError, UnicodeDecodeError) as error:
        raise RuntimeRefusal(f"the frozen objective approvals are unusable: {error}") from error
    if len(recorded) != 1 or recorded[0].approvals != approvals:
        raise RuntimeRefusal("the run's recorded objective approvals are not exactly one set equal to the frozen "
                             f"approvals ({len(recorded)} recorded)")  # fmt: skip
    return approvals


def _settings(config, run_id, max_evidence_bytes, max_audit_record_bytes, known_alignments, objectives_digest=None):
    return canonical_json(
        {
            "schema": 1,
            "run_id": run_id.value,
            "run_store_dir": str(config.run_store_dir),
            "fl_journal": str(config.fl_journal),
            "session_key": config.session_key,
            "profile": [config.profile_reference.name, config.profile_reference.version],
            "midi": [config.midi_output, config.midi_input, config.timeout_s],
            "roots": [list(item) for item in config.roots],
            "read_limits": [config.max_file_bytes, config.max_decoded_bytes],
            "max_evidence_bytes": _positive(max_evidence_bytes, "evidence limit"),
            "max_audit_record_bytes": _positive(max_audit_record_bytes, "audit limit"),
            "known_alignments": sorted([m.name, m.version] for m in known_alignments),
            # ADR-046: present only for a run with producer approvals, so earlier bindings stay byte-identical
            **({"objective_approvals_sha256": objectives_digest} if objectives_digest is not None else {}),
        }
    )


def _require_database(path, label):
    """A recorded run's local database must exist as a database: opening a missing or empty one would create it."""
    try:
        with open(path, "rb") as stored:
            header = stored.read(16)
    except OSError as error:
        raise RuntimeRefusal(f"the {label} of the recorded run cannot be read ({type(error).__name__})") from error
    if header != b"SQLite format 3\x00":
        raise RuntimeRefusal(f"the {label} of the recorded run is not a usable database")


def _coverage(policy, partial_report=None):
    """ADR-048/050: the one coverage context of a frozen policy, from the DSP adapter's own mapping tables.

    ``partial_report`` (ADR-060) is never part of the mapping digest: it is recovered from the stored definitions."""
    kind = (
        HypothesisCoverageContext if isinstance(policy, ExperimentalMaskingHypothesisPolicy) else MaskingCoverageContext
    )
    return kind(policy, dist10_long_band_fft_bins(), 2 * (LONG_BINS - 1), partial_report=partial_report)


def _partial_definitions(policy) -> tuple[MeasurementDefinition, ...]:
    """ADR-060: per frozen job, its first diagnosis definition with only metric and unit replaced, in metric order."""
    return tuple(
        replace(base, selector=MetricSelector(metric, base.selector.scope), unit=unit)
        for base in (job.measurements[0] for job in measurement_policy_of(policy).jobs)
        for metric, unit in P1_PARTIAL_METRICS
    )


def partial_reporting_of(request: RunRequest) -> VersionRef | None:
    """ADR-060: the partial completion report a stored owned run selected, recovered from its analysis definitions.

    None when no stored definition names a partial metric. Otherwise the stored partial definitions must be exactly the
    expected ones (full contents, including analyzer, specification, alignment and ordered sources, in order);
    anything else is a ``RuntimeRefusal`` before any provider or MIDI transport exists."""
    partial = {metric for metric, _ in P1_PARTIAL_METRICS}
    present = tuple(d for d in request.analysis_definitions if d.selector.metric in partial)
    if not present:
        return None
    if present != _partial_definitions(request.provider_binding.diagnosis_policy):
        raise RuntimeRefusal("stored supplemental partial-masking definitions are incomplete or mismatched")
    return P1_PARTIAL_COMPLETION_REPORT


class DawAgentRuntime:
    """A context manager owning one prepared run and its stores/adapters. Calling create/open sends nothing.

    A fresh create reserves new artifact directories exclusively. Failures keep diagnostic artifacts and close
    opened resources; originals are never removed. reopen accepts only the recorded suspension, never resends.
    """

    @classmethod
    def create(
        cls,
        *,
        config: DawToolConfig,
        run_id: RunId,
        preparation: MaskingPreparationRequest,
        request_factory: Callable[[MaskingMeasurementPlan, tuple[MeasurementDefinition, ...]], RunRequest],
        provider_config: ClaudeConfig,
        api_key: str,
        max_evidence_bytes: int,
        max_audit_record_bytes: int,
        known_alignments: frozenset[VersionRef],
        clock: RunClock | None = None,
        identities: IdentitySource | None = None,
        provider_transport_factory: Callable | None = None,
        fl_transport_factory: Callable | None = None,
        objective_approvals: tuple[ApprovedObjective, ...] = (),
        diagnosis_mode: str = SCREENED_MODE,
        masking_reporting: str | None = None,
    ) -> "DawAgentRuntime":
        """``objective_approvals`` (ADR-046) are producer-approved targets: checked, frozen as a content-addressed file
        whose digest the binding records, recorded once in the trace at the start and reloaded on reopen.

        ``diagnosis_mode`` (ADR-051) is one of ``DIAGNOSIS_MODES``: the screened rule, or informational interaction
        hypotheses over the same prepared support, which never justify a diagnosis-based action. It is recorded only as
        the binding type; ``reopen`` takes no mode.

        ``masking_reporting`` (ADR-060) is None or ``MASKING_REPORTING``: the latter adds the six supplemental partial
        completion definitions per frozen job to the factory's input and needs explicit exploratory feedback criteria.
        It is recorded only as those stored definitions; ``reopen`` recovers it from them. An invalid value fails before
        any runtime directory exists; other criteria fail after preparation, before any provider or MIDI transport."""
        _validate(config, run_id, provider_config, api_key)
        if not isinstance(diagnosis_mode, str) or diagnosis_mode not in DIAGNOSIS_MODES:
            raise ValueError(f"diagnosis mode must be one of {DIAGNOSIS_MODES}")
        if masking_reporting is not None and masking_reporting != MASKING_REPORTING:
            raise ValueError(f"masking reporting must be None or {MASKING_REPORTING!r}")
        approvals = tuple(objective_approvals)
        require_instance(preparation, MaskingPreparationRequest, "preparation")
        if preparation.experimental_policy is None:
            raise ValueError("an explicit experimental policy is required")
        if not callable(request_factory):
            raise ValueError("a typed request factory is required")
        if not isinstance(known_alignments, frozenset) or any(not isinstance(m, VersionRef) for m in known_alignments):
            raise ValueError("known alignments must be an explicit frozenset of method references")
        clock, identities = clock or SystemClock(), identities or UuidIdentitySource()
        objective_text = _objective_text(approvals) if approvals else None
        if approvals:
            _early_objective_checks(approvals, clock.read().utc)
        digest = hashlib.sha256(objective_text.encode("utf-8")).hexdigest() if approvals else None
        settings = _settings(config, run_id, max_evidence_bytes, max_audit_record_bytes, known_alignments, digest)
        directory = config.run_store_dir / (run_id.value + ".runtime")
        if config.store_path(run_id.value).exists() or directory.exists():
            raise RuntimeRefusal("run store or runtime artifacts already exist; never overwrite/reprepare")
        if (preparation.max_file_bytes, preparation.max_decoded_bytes) != (
            config.max_file_bytes,
            config.max_decoded_bytes,
        ):
            raise ValueError("preparation and runtime read limits differ")
        directory.mkdir()
        (directory / "plans").mkdir()
        (directory / "evidence").mkdir()
        prepared = MaskingPreparer(
            dict(config.roots), store=directory / "plans", clock=clock, known_alignments=known_alignments
        ).prepare(preparation)
        if not isinstance(prepared, Success):
            raise ConfigError(f"preparation failed: {prepared}")  # the declared inputs cannot be prepared (R5C C2)
        plan = MaskingMeasurementPlan(
            bound_specification("autonomous_mixing.daw_agent_analysis", "1", prepared.value.digest),
            P1_ANALYZER,
            prepared.value.digest,
            prepared.value.plan,
        )
        jobs = []
        for job in preparation.jobs:
            support = plan.prepared.experimental_support(job.pair, job.time_range)
            scope = AnalysisScope((job.pair.masker, job.pair.target), job.time_range)
            definitions = tuple(
                MeasurementDefinition(
                    MetricSelector(metric, scope),
                    unit,
                    plan.specification,
                    P1_ANALYZER,
                    job.alignment.method,
                    (job.masker_source, job.target_source),
                )
                for metric, unit in EXPERIMENTAL_DIAGNOSIS_METRICS
            )
            jobs.append(ExperimentalMaskingDiagnosisJob(support, definitions))
        policy = ExperimentalMaskingDiagnosisPolicy(experimental_diagnosis_method(plan), plan, tuple(jobs))
        diagnostics = tuple(d for job in jobs for d in job.measurements)
        if masking_reporting is not None:
            diagnostics += _partial_definitions(policy)
        request = request_factory(plan, diagnostics)
        require_instance(request, RunRequest, "run request")
        if (
            request.run_id != run_id
            or request.initial_state != preparation.state
            or request.provider_binding is not None
        ):
            raise ValueError("request factory changed the run/start state or supplied a provider binding")
        if request.configuration.analysis_spec.ref != plan.specification or any(
            d not in request.analysis_definitions for d in diagnostics
        ):
            raise ValueError("request must include the exact prepared diagnosis definitions and specification")
        if masking_reporting is not None and not isinstance(
            request.configuration.criteria, ExploratoryFeedbackCriteria
        ):
            raise ValueError("partial masking reporting needs explicit exploratory feedback criteria")
        interface = (provider_identity(provider_config), PROMPT, RESPONSE_SCHEMA)
        if diagnosis_mode == HYPOTHESIS_MODE:
            hypotheses = ExperimentalMaskingHypothesisPolicy(experimental_hypothesis_method(policy), policy)
            mapping = mapping_sha256(_coverage(hypotheses))
            binding = DawHypothesisAgentBinding(*interface, hypotheses, mapping, settings)
        else:
            binding = DawAgentBinding(*interface, policy, settings)
        request = replace(request, provider_binding=binding)
        # ADR-060: the selection a later reopen recovers from the stored definitions must be the explicit option
        expected = None if masking_reporting is None else P1_PARTIAL_COMPLETION_REPORT
        if partial_reporting_of(request) != expected:
            raise ValueError(
                "the request's partial masking definitions differ from the explicit masking reporting option"
            )
        if plan.prepared.profile != preparation.profile:
            raise ValueError("the prepared P1 ingress profile differs from the preparation request")
        cls._preflight(config, request, plan.prepared.profile, preparation)
        if approvals:
            _request_objective_checks(approvals, request)
            (directory / "objectives").mkdir()
            with open(directory / "objectives" / f"{digest}.json", "x", encoding="utf-8", newline="") as frozen:
                frozen.write(objective_text)
        instance = cls._assemble(
            config,
            request,
            directory,
            provider_config,
            api_key,
            clock,
            identities,
            provider_transport_factory,
            fl_transport_factory,
            create=True,
            objectives=approvals,
        )
        return instance

    @classmethod
    def check(cls, *, config: DawToolConfig, request: RunRequest, preparation: MaskingPreparationRequest) -> None:
        """The pre-write check (R5C): the existing preflight rules for an unbound request, before any preparation.

        It reads the current baseline files' headers and bytes only; it creates no directory, store, journal or
        transport. ``create`` repeats the same rules after preparation. Raises ``ValueError`` on refusal.
        """
        require_instance(config, DawToolConfig, "tool configuration")
        require_instance(request, RunRequest, "run request")
        require_instance(preparation, MaskingPreparationRequest, "preparation")
        if request.provider_binding is not None:
            raise ValueError("the pre-write check takes an unbound request; it must not carry a provider binding")
        if request.initial_state != preparation.state:
            raise ValueError("the preparation and the run start from different states")
        if (preparation.max_file_bytes, preparation.max_decoded_bytes) != (config.max_file_bytes,
                                                                            config.max_decoded_bytes):  # fmt: skip
            raise ValueError("preparation and runtime read limits differ")
        cls._preflight(config, request, preparation.profile, preparation)

    @staticmethod
    def _preflight(config, request, ingress_profile, preparation=None):
        session = request.daw_session
        if session is None or session.profile != config.daw_control_profile():
            raise ValueError("run requires the exact DAW session/profile the tool configuration selects")
        roots = dict(config.roots)
        if request.output_root_key != session.export_root_key or request.output_root_key not in roots:
            raise ValueError("output root differs from the declared export root")
        if any(d.analyzer not in (P1_ANALYZER, LEVEL_ANALYZER) for d in request.analysis_definitions):
            raise ValueError("run requests an unsupported analyzer")
        if session.export_format.subtype not in (
            ("PCM_16", "DOUBLE") if ingress_profile == P1_FLOAT64_PROFILE else ("PCM_16",)
        ):
            raise ValueError("export encoding is incompatible with the prepared P1 ingress profile")
        bindings = {b.artifact_id: b.root_key for b in request.root_bindings}
        if preparation is not None and any(
            bindings.get(b.artifact_id) != b.root_key for b in preparation.root_bindings
        ):
            raise ValueError("preparation roots differ from run roots")
        required = daw_required_outputs(session.binding.track_id, session.routing)
        timeline = session.export_timeline
        for artifact in request.initial_state.audio.artifacts:
            replaced = any(artifact.kind is kind and track in artifact.source_track_ids for kind, track in required)
            if replaced and (
                artifact.render_spec,
                artifact.sample_rate_hz,
                artifact.timeline_start_seconds,
                artifact.frame_count,
            ) != (session.render_spec, timeline.sample_rate_hz, timeline.start_seconds, timeline.frame_count):
                raise ValueError("baseline is not a native export with the session's export settings")
            if bindings[artifact.artifact_id] not in roots:
                raise ValueError("a current member has no configured runtime root")
            location = resolve_artifact_location(artifact, root=roots[bindings[artifact.artifact_id]])
            checked = check_resolved_wav_integrity(
                location, max_file_bytes=config.max_file_bytes, max_decoded_bytes=config.max_decoded_bytes
            )
            if (checked.container, checked.subtype) != (session.export_format.container, session.export_format.subtype):
                raise ValueError("baseline export settings differ from the DAW session")

    @classmethod
    def reopen(
        cls,
        *,
        config: DawToolConfig,
        run_id: RunId,
        provider_config: ClaudeConfig | None = None,
        api_key: str,
        clock: RunClock | None = None,
        identities: IdentitySource | None = None,
        provider_transport_factory: Callable | None = None,
        fl_transport_factory: Callable | None = None,
    ) -> "DawAgentRuntime":
        """Reopen a recorded suspension. ``provider_config=None`` (R5C C3) rebuilds it from the recorded identity, so
        the stored run, not the caller, decides the provider settings; an explicit one must match it exactly."""
        _validate(config, run_id, provider_config, api_key, recorded_provider=True)
        clock, identities = clock or SystemClock(), identities or UuidIdentitySource()
        store = config.store_path(run_id.value)
        if store.exists():  # a missing store keeps the store's own message below
            _require_database(store, "run store")
        try:
            journal = SqliteRunJournal.open(store, run_id=run_id)
        except RunStoreBusy as error:
            raise RuntimeRefusal(f"run {run_id.value} is in use by another process") from error
        except RunStoreError as error:
            raise RuntimeRefusal(f"run store cannot be read: {error}") from error
        try:
            snapshot = journal.snapshot()
            if not isinstance(snapshot, Success) or not snapshot.value.events:
                raise RuntimeRefusal("an unstarted/unavailable run is not resumable")
            request = snapshot.value.events[0].payload
            if not isinstance(request, RunRequest) or type(request.provider_binding) not in OWNED_BINDINGS:
                raise RuntimeRefusal("run has no owned runtime configuration")
            # The stored run's recorded DAW profile must be the one this tool configuration selects (plan 2026-11-26);
            # refused before any provider or MIDI transport is constructed. Schema-1 configurations keep meaning the
            # existing profile, so existing stored runs keep their meaning.
            if request.daw_session is None or request.daw_session.profile != config.daw_control_profile():
                raise RuntimeRefusal("the stored run's DAW profile differs from the configured profile selection")
            binding = request.provider_binding
            if provider_config is None:
                try:
                    provider_config = config_from_identity(binding.provider)
                except ValueError as error:
                    raise RuntimeRefusal(f"recorded provider identity is not supported: {error}") from error
            local = json.loads(binding.runtime_settings)
            try:
                expected = _settings(
                    config,
                    run_id,
                    local["max_evidence_bytes"],
                    local["max_audit_record_bytes"],
                    frozenset(VersionRef(*m) for m in local["known_alignments"]),
                    local.get("objective_approvals_sha256"),
                )
            except (KeyError, TypeError, ValueError) as error:  # the type only: settings hold local paths
                raise RuntimeRefusal(f"the recorded runtime settings are unusable ({type(error).__name__})") from error
            if expected != binding.runtime_settings or (binding.provider, binding.prompt, binding.response_schema) != (
                provider_identity(provider_config),
                PROMPT,
                RESPONSE_SCHEMA,
            ):
                raise RuntimeRefusal("runtime/provider configuration drifted from the recorded run")
            if isinstance(binding, DawHypothesisAgentBinding) and binding.mapping_sha256 != mapping_sha256(
                _coverage(binding.diagnosis_policy)
            ):
                raise RuntimeRefusal("the model's band mapping differs from the recorded run's mapping digest")
            directory = config.run_store_dir / (run_id.value + ".runtime")
            objectives = _frozen_objectives(directory, local.get("objective_approvals_sha256"), snapshot.value, request)
            return cls._assemble(
                config,
                request,
                directory,
                provider_config,
                api_key,
                clock,
                identities,
                provider_transport_factory,
                fl_transport_factory,
                create=False,
                journal=journal,
                objectives=objectives,
                recorded=snapshot.value,
            )
        except BaseException:
            journal.close()
            raise

    def _require_evidence(self, recorded):
        """The whole stored trace against the audit, plan and raw evidence; read-only, before the FL journal opens."""
        problem = self.evidence.verify_run(recorded)
        if problem is not None:
            raise RuntimeRefusal(f"stored evidence cannot be verified: {problem}")

    def _recorded_suspension(self):
        """The recorded suspension the stored run and FL journal allow; no external transport exists yet."""
        suspended = reopen_daw_run(
            self.journal, self.controller, identities=self.identities, clock=self.clock, record_interruption=False
        )
        if not isinstance(suspended, RunSuspended):
            raise RuntimeRefusal(f"run is not resumable: {suspended.code.value}: {suspended.explanation}")
        return suspended

    @classmethod
    def _assemble(
        cls,
        config,
        request,
        directory,
        provider_config,
        api_key,
        clock,
        identities,
        provider_transport_factory,
        fl_transport_factory,
        *,
        create,
        journal=None,
        objectives=(),
        recorded=None,
    ):
        stack = ExitStack()
        try:
            self = cls()
            self._stack, self._closed = stack, False
            self.request, self.config, self.clock, self.identities = request, config, clock, identities
            self.suspended = None
            self.objectives = tuple(objectives)
            settings = json.loads(request.provider_binding.runtime_settings)
            policy = request.provider_binding.diagnosis_policy
            plan = measurement_policy_of(policy).measurement_plan
            partial_report = partial_reporting_of(request)  # ADR-060: refused before any store or transport opens
            try:
                stored = load_prepared_plan(directory / "plans", plan.prepared_digest)
            except (PreparationStoreError, OSError) as error:  # never regenerated in its place
                raise RuntimeRefusal(f"the stored preparation manifest is unusable: {error}") from error
            if stored != plan.prepared:
                raise RuntimeRefusal("the stored preparation manifest is unusable: it differs from the run")
            self.journal = journal or SqliteRunJournal.create(
                config.store_path(request.run_id.value), request.run_id, AcceptedReference(request.initial_state, 0)
            )
            stack.callback(self.journal.close)
            exchanges = directory / "decisions.sqlite"
            if not create:
                _require_database(exchanges, "decision audit")
                _require_database(config.fl_journal, "FL command journal")
            try:
                self.audit = (SqliteDecisionExchangeStore.create if create else SqliteDecisionExchangeStore.open)(
                    exchanges, run_id=request.run_id, max_record_bytes=settings["max_audit_record_bytes"]
                )
            except DecisionExchangeStoreError as error:
                if create:
                    raise
                raise RuntimeRefusal(f"the decision audit of the recorded run is unusable: {error}") from error
            stack.callback(self.audit.close)
            read = dict(max_file_bytes=config.max_file_bytes, max_decoded_bytes=config.max_decoded_bytes)
            roots = dict(config.roots)
            self.masking = DirectionalMaskingAnalyzer(
                roots,
                plans=(plan,),
                plan_store=directory / "plans",
                evidence_store=directory / "evidence",
                max_evidence_bytes=settings["max_evidence_bytes"],
                clock=clock,
                identities=identities,
                **read,
            )
            self.analyzer = AnalysisRouter(
                {
                    P1_ANALYZER: self.masking,
                    LEVEL_ANALYZER: FileAudioAnalyzer(roots, clock=clock, identities=identities, **read),
                }
            )
            self.diagnosis = ConfiguredDiagnosisSource(policy=policy, identities=identities)
            # ADR-048: one context from the frozen policy, for the request and for its provenance check
            coverage = _coverage(policy, partial_report)
            self.evidence = ConfiguredDecisionEvidenceSource(
                binding=request.provider_binding,
                config=provider_config,
                audit=self.audit,
                analysis_verifier=self.masking,
                coverage=coverage,
            )
            self.inspector = FileStateIntegrityInspector(roots, **read)
            if not create:
                self._require_evidence(recorded)
            try:
                self.fl_journal = SqliteCommandJournal(config.fl_journal, session_key=config.session_key)
            except JournalError as error:
                if create:
                    raise
                raise RuntimeRefusal(f"the FL command journal of the recorded run is unusable: {error}") from error
            stack.callback(self.fl_journal.close)
            factory = (
                (lambda: fl_transport_factory(self.fl_journal))
                if fl_transport_factory
                else (lambda: WinMMTransport(config.midi_output, config.midi_input))
            )
            self.controller = FlStudioParameterController(
                profile=request.daw_session.profile,
                journal=self.fl_journal,
                transport_factory=factory,
                timeout_s=config.timeout_s,
                clock=lambda: clock.read().monotonic_seconds,
                next_inspect_id=lambda: "inspect_" + identities.next_token(),
            )
            if not create:  # ADR-051: verified above and classified here, before any provider transport exists
                self.suspended = self._recorded_suspension()
            transport = (provider_transport_factory or (lambda cfg, key: ClaudeMessagesTransport(cfg, api_key=key)))(
                provider_config, api_key
            )
            stack.callback(transport.close)
            self.decision_maker = ClaudeDecisionMaker(
                config=provider_config,
                transport=transport,
                audit=self.audit,
                identities=identities,
                clock=clock,
                coverage=coverage,
            )
            self.export_handoff = FileExportHandoff(
                root=WorkspaceRoot(request.output_root_key, roots[request.output_root_key]),
                inventory=self._inventory,
                limits=AudioReadLimits(config.max_file_bytes, config.max_decoded_bytes),
            )
            return self
        except BaseException:
            stack.close()
            raise

    def _inventory(self, checkpoint):
        from autonomous_mixing.core.records.daw_correction import DawCorrectionSuspended

        snapshot = self.journal.snapshot()
        if not isinstance(snapshot, Success):
            raise ValueError("run inventory is unavailable")
        snapshot = snapshot.value
        states = [self.request.initial_state, *(a.accepted.state for a in snapshot.acceptances)]
        roots = {b.artifact_id: b.root_key for b in self.request.root_bindings}
        for event in snapshot.events:
            if isinstance(event.payload, DawCorrectionSuspended):
                for output in event.payload.awaiting.request.outputs:
                    roots[output.artifact_id] = self.request.output_root_key
        matches = [s for s in states if s.audio == checkpoint]
        if len(matches) != 1:
            return None
        state = matches[0]
        artifacts = {
            a.artifact_id: a
            for a in (*state.audio.artifacts, *(g.input_artifact for g in state.processing.track_gains))
        }
        locations = tuple(
            resolve_artifact_location(a, root=dict(self.config.roots)[roots[a.artifact_id]]) for a in artifacts.values()
        )
        return state, locations

    def _collaborators(self):
        if self._closed:
            raise ValueError("runtime is closed")
        return dict(
            analyzer=self.analyzer,
            diagnosis_source=self.diagnosis,
            decision_maker=self.decision_maker,
            integrity_inspector=self.inspector,
            journal=self.journal,
            clock=self.clock,
            identities=self.identities,
            daw_controller=self.controller,
            recovery_controller=self.controller,
            export_handoff=self.export_handoff,
            decision_evidence=self.evidence,
        )

    def start(self):
        extra = {"objectives": self.objectives} if self.objectives else {}
        result = run_daw(self.request, **self._collaborators(), **extra)
        self.suspended = result if isinstance(result, RunSuspended) else None
        return result

    def continue_export(self, suspended, manifest):
        if suspended.request != self.request:
            raise ValueError("continuation request differs from this runtime")
        result = resume_daw(suspended, manifest, **self._collaborators())
        self.suspended = result if isinstance(result, RunSuspended) else None
        return result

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
