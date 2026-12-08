"""Owned audited offline gain/bell-EQ composition (bounded-EQ E2f).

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
from autonomous_mixing.adapters.decision_agent.equalization import eq_interface_of
from autonomous_mixing.adapters.decision_agent.prompt import config_from_identity, interface_versions, provider_identity
from autonomous_mixing.adapters.decision_agent.transport import ClaudeMessagesTransport
from autonomous_mixing.adapters.dsp_analysis.analysis_router import AnalysisRouter
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import (
    ANALYZER,
    BAND_ANALYZER,
    FileAudioAnalyzer,
    FileBandSpectrumAnalyzer,
)
from autonomous_mixing.adapters.journal.decision_exchange import SqliteDecisionExchangeStore
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal
from autonomous_mixing.adapters.rendering.gain_mix import ProcessingLimits
from autonomous_mixing.adapters.rendering.run_renderer import FileRunRenderer
from autonomous_mixing.adapters.rendering.state_integrity import FileStateIntegrityInspector
from autonomous_mixing.core.loop.coordinator import run
from autonomous_mixing.core.ports.coordinator_runtime import validate_diagnosis_response
from autonomous_mixing.core.records.acceptance import AcceptedReference
from autonomous_mixing.core.records.coordinator_runtime import RunRequest
from autonomous_mixing.core.records.decision_exchange import canonical_json
from autonomous_mixing.core.records.diagnosis import (
    DiagnosisCoverage,
    DiagnosisCoverageStatus,
    DiagnosisReport,
    ProblemFamily,
)
from autonomous_mixing.core.records.identifiers import DiagnosisCoverageId
from autonomous_mixing.core.records.invariants import require_instance, require_text
from autonomous_mixing.core.records.provider_run import OfflineAgentBinding
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run_trace import TerminalSnapshot
from autonomous_mixing.drivers.decision_evidence import ConfiguredDecisionEvidenceSource


class _DescriptiveDiagnosis:
    """Explicit absence of configured methods, not a detector or an all-clear."""

    def __init__(self, identities):
        self.identities = identities

    def diagnose(self, request):
        report = DiagnosisReport(
            request.state.project_id,
            request.state.revision,
            tuple(
                DiagnosisCoverage(
                    DiagnosisCoverageId(self.identities.next_token()),
                    family,
                    request.scope,
                    DiagnosisCoverageStatus.UNAVAILABLE,
                    None,
                    "No fault-diagnosis method is configured in this descriptive offline run. Measurements may inform exploration; this is not an all-clear.",
                )
                for family in ProblemFamily
            ),
            (),
        )
        validate_diagnosis_response(request, report)
        return Success(report)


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


def _validate(request, settings):
    require_instance(request, RunRequest, "run request")
    if request.daw_session is not None or request.initial_state.daw is not None:
        raise ValueError("offline runtime cannot control a DAW session")
    context = eq_interface_of(request)
    if context is None:
        raise ValueError("offline EQ runtime requires the stored EQ processing rule")
    if any(d.analyzer not in (ANALYZER, BAND_ANALYZER) for d in request.analysis_definitions):
        raise ValueError("offline runtime supports only declared level and band-spectrum analyzers")
    required = {request.output_root_key, *(b.root_key for b in request.root_bindings)}
    if not required <= settings["roots"].keys():
        raise ValueError("a required audio root is not configured")
    return context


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
    ):
        require_instance(request, RunRequest, "run request")
        require_instance(provider_config, ClaudeConfig, "provider configuration")
        require_text(api_key, "provider credential")
        if request.provider_binding is not None:
            raise ValueError("new offline request must not already have a provider binding")
        settings = _settings(roots, limits, max_audit_record_bytes)
        context = _validate(request, settings)
        prompt, schema = interface_versions(context)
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
            set(settings) != {"schema", "roots", "max_file_bytes", "max_decoded_bytes", "max_audit_record_bytes"}
            or type(settings["schema"]) is not int
            or settings["schema"] != 1
        ):
            raise ValueError("unsupported offline runtime settings")
        checked = _settings(
            settings["roots"],
            ProcessingLimits(settings["max_file_bytes"], settings["max_decoded_bytes"]),
            settings["max_audit_record_bytes"],
        )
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
        roots = settings["roots"]
        read = dict(max_file_bytes=settings["max_file_bytes"], max_decoded_bytes=settings["max_decoded_bytes"])
        self.analyzer = AnalysisRouter(
            {
                ANALYZER: FileAudioAnalyzer(roots, clock=self.clock, identities=self.identities, **read),
                BAND_ANALYZER: FileBandSpectrumAnalyzer(roots, clock=self.clock, identities=self.identities, **read),
            }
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
            eq_context=eq_interface_of(self.request),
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
