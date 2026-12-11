"""Owned audited offline gain-objective composition (C2a, ADR-067 Proposed).

A typed library entry point only (no CLI). One producer-approved single-stem RMS target drives the existing prompt-7 /
packet-6 / response-schema-4 gain interface on real offline rendering, level measurement and verification. Diagnosis
is explicitly descriptive-only. The objective calculator is disabled: only an explicit ``None`` selection is valid and
no C1 calculation is computed or sent. Provider transport, clock and identities are injectable; nothing else is.

Reopen is inspection only: it verifies the frozen request, the frozen approvals, the trace and the trace-referenced
audit exchanges with the adapter's stored-row checks, and never constructs a transport, resumes or resends. It does
not claim complete orphan detection in the audit store or operating-system-level read-only database access.
"""

import hashlib
import json
import math
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

from autonomous_mixing.adapters.decision_agent.claude import ClaudeDecisionMaker
from autonomous_mixing.adapters.decision_agent.config import ClaudeConfig
from autonomous_mixing.adapters.decision_agent.equalization import eq_interface_of
from autonomous_mixing.adapters.decision_agent.prompt import config_from_identity, interface_versions, provider_identity
from autonomous_mixing.adapters.decision_agent.transport import ClaudeMessagesTransport
from autonomous_mixing.adapters.dsp_analysis.analysis_router import AnalysisRouter
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import (
    ANALYZER,
    SAMPLE_PEAK_DBFS,
    SAMPLE_RMS_DBFS,
    FileAudioAnalyzer,
)
from autonomous_mixing.adapters.journal.decision_exchange import SqliteDecisionExchangeStore
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.adapters.rendering.run_renderer import FileRunRenderer
from autonomous_mixing.adapters.rendering.state_integrity import FileStateIntegrityInspector
from autonomous_mixing.core.loop.coordinator import run
from autonomous_mixing.core.records.acceptance import AcceptedReference
from autonomous_mixing.core.records.artifacts import ArtifactKind
from autonomous_mixing.core.records.coordinator_runtime import ClockReading, RunRequest
from autonomous_mixing.core.records.decision_exchange import canonical_json
from autonomous_mixing.core.records.invariants import require_instance, require_text
from autonomous_mixing.core.records.objectives import (
    ApprovedObjective,
    ObjectiveApprovalSet,
    validate_objective_approvals,
)
from autonomous_mixing.core.records.observation import TimeRange
from autonomous_mixing.core.records.provider_run import OfflineObjectiveAgentBinding
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run_trace import TerminalSnapshot
from autonomous_mixing.core.records.verification import AcceptanceCriteria, ComparisonOperator
from autonomous_mixing.drivers.decision_evidence import ConfiguredDecisionEvidenceSource
from autonomous_mixing.drivers.offline_descriptive import DescriptiveDiagnosis
from autonomous_mixing.drivers.offline_runtime import _settings as _base_settings

SETTINGS_KEYS = frozenset(
    {
        "schema",
        "roots",
        "max_file_bytes",
        "max_decoded_bytes",
        "max_audit_record_bytes",
        "created_at_utc",
        "objective_approvals_sha256",
    }
)
_OPERATORS = (ComparisonOperator.LE, ComparisonOperator.GE)
_LEVEL_METRICS = frozenset({SAMPLE_RMS_DBFS, SAMPLE_PEAK_DBFS})


def _approvals_text(approvals) -> str:
    return dumps(encode(tuple(approvals)))


def _created_at(text) -> datetime:
    """The recorded creation instant; only the canonical UTC ISO text written at creation is accepted."""
    require_text(text, "created_at_utc")
    try:
        value = datetime.fromisoformat(text)
    except ValueError as error:
        raise ValueError(f"created_at_utc is not an ISO timestamp: {text!r}") from error
    if value.utcoffset() != timedelta(0) or value.isoformat() != text:
        raise ValueError(f"created_at_utc is not canonical UTC ISO text: {text!r}")
    return value


def _check_approvals(approvals, request, created_at) -> None:
    """Exactly one approved RMS@1 dBFS ``<=``/``>=`` target, equal to the request's single target, measured on its own
    track's full stem over the full source time range and declared no later than run creation."""
    if not isinstance(approvals, tuple) or len(approvals) != 1:
        raise ValueError("C2a requires a tuple of exactly one objective approval")
    (approval,) = approvals
    require_instance(approval, ApprovedObjective, "objective approval")
    criteria = request.configuration.criteria
    if type(criteria) is not AcceptanceCriteria or len(criteria.targets) != 1:
        raise ValueError("C2a requires plain acceptance criteria with exactly one target (no exploratory criteria)")
    validate_objective_approvals(approvals, criteria, request.initial_state.snapshot)
    if approval.metric != SAMPLE_RMS_DBFS:
        raise ValueError("C2a supports only the sample RMS dBFS objective metric")
    if approval.operator not in _OPERATORS or approval.threshold.unit != "dBFS":
        raise ValueError("C2a supports only <= or >= RMS objectives in dBFS")
    if approval.declared_by.recorded_at > created_at:
        raise ValueError("the objective approval is declared after run creation")
    measured = {m.condition_id: m.definition for m in request.measurements}
    definition = measured.get(approval.condition_id)
    if definition is None:
        raise ValueError("the approved objective has no configured measurement")
    sources = definition.sources
    if (
        definition.analyzer != ANALYZER
        or definition.selector.metric != SAMPLE_RMS_DBFS
        or definition.unit != "dBFS"
        or len(sources) != 1
        or sources[0].kind is not ArtifactKind.STEM
        or sources[0].source_track_ids != (approval.track_id,)
    ):
        raise ValueError("the objective must be measured as sample RMS on its own track's stem only")
    full = TimeRange(sources[0].timeline_start_seconds, _source_end(sources[0]))
    scope = definition.selector.scope
    if scope.frequency_range is not None or scope.time_range != full or scope.track_ids != (approval.track_id,):
        raise ValueError("the objective must cover the full band and the full source time range")
    if approval.track_id not in {p.track_id for p in request.policy.gain_permissions}:
        raise ValueError("the objective track has no gain permission")
    # The recorded current application gain is required; a missing state is never defaulted to 0 dB.
    if approval.track_id not in {g.track_id for g in request.initial_state.processing.track_gains}:
        raise ValueError("the objective track has no recorded current application gain state")


def _source_end(source) -> float:
    """End of the declared source span; unrepresentable derived arithmetic is a configuration error, not clamped."""
    try:
        end = source.timeline_start_seconds + source.frame_count / source.sample_rate_hz
    except OverflowError as error:
        raise ValueError("the objective source duration is not representable") from error
    if not math.isfinite(end):
        raise ValueError("the objective source duration is not finite")
    return end


def _check_level_job(definition) -> None:
    """The FileAudioAnalyzer's static job contract, stated here so creation refuses before any allocation."""
    scope = definition.selector.scope
    if (
        definition.analyzer != ANALYZER
        or definition.selector.metric not in _LEVEL_METRICS
        or definition.unit != "dBFS"
        or scope.frequency_range is not None
        or len(definition.sources) != 1
        or set(definition.sources[0].source_track_ids) != set(scope.track_ids)
    ):
        metric = definition.selector.metric
        raise ValueError(
            f"{metric.name}@{metric.version} is not a supported level job (full-band sample RMS/peak in dBFS from "
            "exactly one source whose contributors equal the selector's tracks)"
        )


def _validate_request(request, settings) -> None:
    require_instance(request, RunRequest, "run request")
    if request.daw_session is not None or request.initial_state.daw is not None:
        raise ValueError("offline objective runtime cannot control a DAW session")
    if (
        request.processing_spec.eq_rule is not None
        or request.renderer_capabilities.bell_eq is not None
        or request.policy.eq_permissions
        or request.initial_state.equalization is not None
        or eq_interface_of(request) is not None
    ):
        raise ValueError("offline objective runtime supports gain only, not EQ")
    if not request.policy.gain_permissions:
        raise ValueError("offline objective runtime requires a gain permission")
    for definition in (*request.analysis_definitions, *(m.definition for m in request.measurements)):
        _check_level_job(definition)
    required = {request.output_root_key, *(b.root_key for b in request.root_bindings)}
    if not required <= settings["roots"].keys():
        raise ValueError("a required audio root is not configured")


def check_recorded_approvals(snapshot, run_id, approvals) -> None:
    """A started trace records exactly one approval set, equal to the frozen approvals; an empty trace records none."""
    recorded = [e.payload for e in snapshot.events if isinstance(e.payload, ObjectiveApprovalSet)]
    if not snapshot.events:
        if recorded:
            raise ValueError("an unstarted trace must record no objective approvals")
        return
    if recorded != [ObjectiveApprovalSet(run_id, tuple(approvals))]:
        raise ValueError(
            f"the trace must record exactly one objective approval set equal to the frozen approvals ({len(recorded)} "
            "recorded)"
        )


def _frozen_approvals(directory, digest):
    folder = directory / "objectives"
    names = sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []
    if names != [f"{digest}.json"]:
        raise ValueError("the frozen objective approvals are missing or accompanied by other files")
    data = (folder / f"{digest}.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("the frozen objective approvals were altered after run creation")
    try:
        approvals = decode(loads(data.decode("utf-8")))
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError(f"the frozen objective approvals are unusable: {error}") from error
    if not isinstance(approvals, tuple) or _approvals_text(approvals) != data.decode("utf-8"):
        raise ValueError("the frozen objective approvals are not canonical")
    return approvals


class OfflineObjectiveAgentRuntime:
    """One create-only offline gain-objective run with durable request, approvals, trace, acceptance and audit stores.

    No decision/diagnosis/analyzer/renderer injection. The transport is constructed only by ``start`` on a created
    instance; an initially met target therefore ends with zero sends. Reopened instances cannot start.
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
        objective_approvals,
        objective_calculator=None,
        provider_transport_factory=None,
    ):
        # A. Every check precedes any directory, store, file or transport effect.
        if objective_calculator is not None:
            raise ValueError("C2a supports only a disabled objective calculator (explicit None)")
        require_instance(request, RunRequest, "run request")
        require_instance(provider_config, ClaudeConfig, "provider configuration")
        require_text(api_key, "provider credential")
        if request.provider_binding is not None:
            raise ValueError("new offline request must not already have a provider binding")
        if provider_transport_factory is not None and not callable(provider_transport_factory):
            raise ValueError("provider transport factory must be callable")
        if not callable(getattr(clock, "read", None)) or not callable(getattr(identities, "next_token", None)):
            raise ValueError("clock and identity sources are required")
        settings = _base_settings(roots, limits, max_audit_record_bytes)
        _validate_request(request, settings)
        if not isinstance(objective_approvals, tuple):
            raise ValueError("objective approvals must be a tuple")
        # B. The first validated clock reading is the recorded creation time.
        reading = clock.read()
        require_instance(reading, ClockReading, "clock reading")
        created_at = reading.utc
        _check_approvals(objective_approvals, request, created_at)
        # C. Frozen settings and binding.
        text = _approvals_text(objective_approvals)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        settings = {**settings, "created_at_utc": created_at.isoformat(), "objective_approvals_sha256": digest}
        _created_at(settings["created_at_utc"])
        prompt, schema = interface_versions(None)
        binding = OfflineObjectiveAgentBinding(
            provider_identity(provider_config), prompt, schema, None, canonical_json(settings), None
        )
        request = replace(request, provider_binding=binding)
        # D. Create-only files.
        directory = Path(directory)
        directory.mkdir(exist_ok=False)
        with (directory / "request.json").open("x", encoding="utf-8") as file:
            file.write(dumps(encode(request)))
        (directory / "objectives").mkdir()
        with open(directory / "objectives" / f"{digest}.json", "x", encoding="utf-8", newline="") as frozen:
            frozen.write(text)
        # E. Stores; F. deferred transport.
        self = cls._assemble(directory, request, settings, provider_config, objective_approvals, clock, identities,
                             create=True)  # fmt: skip
        self._api_key, self._factory = api_key, provider_transport_factory
        return self

    @classmethod
    def reopen(cls, directory):
        directory = Path(directory)
        request = decode(loads((directory / "request.json").read_text(encoding="utf-8")))
        require_instance(request, RunRequest, "recorded run request")
        binding = request.provider_binding
        if type(binding) is not OfflineObjectiveAgentBinding:
            raise ValueError("not an owned offline objective run")
        if binding.objective_calculator is not None or binding.diagnosis_policy is not None:
            raise ValueError("C2a supports only a disabled calculator and descriptive diagnosis")
        settings = json.loads(binding.runtime_settings)
        if set(settings) != SETTINGS_KEYS or type(settings["schema"]) is not int or settings["schema"] != 1:
            raise ValueError("unsupported offline objective runtime settings")
        checked = _base_settings(
            settings["roots"],
            ProcessingLimits(settings["max_file_bytes"], settings["max_decoded_bytes"]),
            settings["max_audit_record_bytes"],
        )
        if {k: settings[k] for k in checked} != checked:
            raise ValueError("offline objective runtime settings differ")
        created_at = _created_at(settings["created_at_utc"])
        digest = settings["objective_approvals_sha256"]
        require_text(digest, "objective approvals digest")
        _validate_request(request, settings)
        approvals = _frozen_approvals(directory, digest)
        _check_approvals(approvals, request, created_at)
        return cls._assemble(
            directory,
            request,
            settings,
            config_from_identity(binding.provider),
            approvals,
            None,
            None,
            create=False,
        )

    @classmethod
    def _assemble(cls, directory, request, settings, provider_config, approvals, clock, identities, *, create):
        stack = ExitStack()
        try:
            self = cls()
            self._stack = stack
            self._closed = False
            self._can_start = create
            self.request, self.directory, self._settings, self._config = request, directory, settings, provider_config
            self._approvals = approvals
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
                binding=request.provider_binding, config=provider_config, audit=self.audit, eq_context=None
            )
            snapshot = self.snapshot
            recorded = [e.payload for e in snapshot.events if isinstance(e.payload, RunRequest)]
            if snapshot.initial.state != request.initial_state or (snapshot.events and recorded != [request]):
                raise ValueError("stored trace differs from its frozen offline objective request")
            check_recorded_approvals(snapshot, request.run_id, approvals)
            if snapshot.events:
                problem = self.evidence.verify_run(snapshot)
                if problem is not None:
                    raise ValueError(
                        "stored offline objective evidence cannot be verified (inspection only; never resume or "
                        f"resend): {problem}"
                    )
            return self
        except BaseException:
            stack.close()
            raise

    @property
    def objectives(self):
        return self._approvals

    @property
    def snapshot(self):
        if self._closed:
            raise ValueError("runtime is closed")
        result = self.journal.snapshot()
        if not isinstance(result, Success):
            raise ValueError("offline objective run store is unavailable")
        return result.value

    @property
    def classification(self):
        snapshot = self.snapshot
        if not snapshot.events:
            return "not_started"
        return "finished" if isinstance(snapshot.events[-1].payload, TerminalSnapshot) else "interrupted_offline"

    def start(self):
        if self._closed or not self._can_start:
            raise ValueError("offline objective run cannot be started again or resumed")
        self._can_start = False
        if self.snapshot.events or self.snapshot.acceptances:
            raise ValueError("offline objective start requires an empty run store")
        settings = self._settings
        roots = settings["roots"]
        read = dict(max_file_bytes=settings["max_file_bytes"], max_decoded_bytes=settings["max_decoded_bytes"])
        self.analyzer = AnalysisRouter(
            {ANALYZER: FileAudioAnalyzer(roots, clock=self.clock, identities=self.identities, **read)}
        )
        self.renderer = FileRunRenderer(roots, limits=ProcessingLimits(**read))
        self.inspector = FileStateIntegrityInspector(roots, **read)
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
            eq_context=None,
        )
        return run(
            self.request,
            analyzer=self.analyzer,
            diagnosis_source=DescriptiveDiagnosis(self.identities),
            decision_maker=self.decision_maker,
            decision_evidence=self.evidence,
            renderer=self.renderer,
            integrity_inspector=self.inspector,
            journal=self.journal,
            clock=self.clock,
            identities=self.identities,
            objectives=self._approvals,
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
