"""Control stems: tracks re-exported only to check that they stayed unchanged (ADR-047, Proposed).

Real adapters over tiny synthetic WAVs (unit-test data only) and a fake FL host; labelled doubles for decisions,
diagnosis and the provider. T1 is the bound track and T2 the control track: nothing here declares T2 to depend on T1.
The 0.1 dB guard is a structural fixture value, not a calibrated or musical threshold.
"""

import hashlib
import re
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf
from agent_runtime_support import SAMPLE_PEAK_DBFS, SPAN, Setup, provider_config, source_of
from daw_continuation_support import (
    ACCEPT,
    ALIGNMENT,
    CRITERIA,
    DEFINITION,
    FL_EXPORT,
    FRAMES,
    INTERMEDIATE,
    RATE,
    SESSION,
    SPEC,
    Continuation,
    other_manifest,
    write_wav,
)
from daw_export_support import CHECKPOINT, M1, export_request, outputs, routing
from daw_export_support import T1 as X1
from daw_export_support import T2 as X2
from daw_export_support import T3 as X3
from restart_support import close, durable, reopen
from run_config_support import run_config_data, write_run_config
from test_coordinator import T1, T2, no_change, propose
from test_daw_cli_start import DB, NORMALIZED, make_env
from test_daw_cli_start import start as cli_start

import autonomous_mixing.core.admission.daw_correction as preflight_module
from autonomous_mixing.adapters.dsp_analysis.file_analyzer import ANALYZER, SAMPLE_RMS_DBFS
from autonomous_mixing.adapters.journal.record_codec import decode, dumps, encode, loads
from autonomous_mixing.core.records.actions import ExecutionReceipt
from autonomous_mixing.core.records.admission import AdmissionRejectionCode, PreflightCode
from autonomous_mixing.core.records.artifacts import ArtifactKind
from autonomous_mixing.core.records.daw_correction import (
    DawContinuationDisposition,
    DawContinuationFinished,
    DawContinuationRefusalCode,
    DawContinuationRefused,
)
from autonomous_mixing.core.records.daw_export import (
    DawControlledRoutingDeclaration,
    DawDependencyStatus,
    DawImportRejected,
    DawImportRejectionCode,
    DawImportVerified,
    DawRoutingDeclaration,
    RoutingUnknownError,
    daw_control_tracks,
    daw_export_coverage_problem,
    daw_identical_control_tracks,
    daw_required_outputs,
)
from autonomous_mixing.core.records.identifiers import ArtifactId, ConditionId, TrackId, VersionRef
from autonomous_mixing.core.records.observation import AnalysisScope, MeasuredScalar, TimeRange
from autonomous_mixing.core.records.run import FinalProjectState
from autonomous_mixing.core.records.run_report import RunReport, RunSuspended
from autonomous_mixing.core.records.run_trace import OperationKind, OperationObserved
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.core.records.verification import (
    BaselineReference,
    CheckStatus,
    DeltaGuard,
    MetricSelector,
    VerificationResult,
)
from autonomous_mixing.core.records.verification_assessment import ConditionMeasurement
from autonomous_mixing.core.records.verification_evidence import MeasurementDefinition, SourceRequirement
from autonomous_mixing.drivers.agent_runtime import DawAgentRuntime
from autonomous_mixing.drivers.daw_commands import describe_outcome, status
from autonomous_mixing.drivers.daw_runtime import load_run_config

GUARD = ConditionId("control-guard")
T2_DEFINITION = MeasurementDefinition(
    MetricSelector(SAMPLE_RMS_DBFS, AnalysisScope((T2,), TimeRange(0.0, 1.0))), "dBFS", SPEC, ANALYZER, ALIGNMENT,
    (SourceRequirement(ArtifactKind.STEM, (T2,), FL_EXPORT, RATE, 2, 0.0, FRAMES),),
)  # fmt: skip
GUARDED = replace(CRITERIA, guards=(DeltaGuard(GUARD, T2_DEFINITION.selector, BaselineReference.INITIAL,
                                               MeasuredScalar(0.1, "dBFS")),))  # fmt: skip
MEASURED = (ConditionMeasurement(ConditionId("tg"), DEFINITION), ConditionMeasurement(ConditionId("im"), DEFINITION),
            ConditionMeasurement(GUARD, T2_DEFINITION))  # fmt: skip
UNCHANGED = 0.3  # the fixture's baseline amplitude of every stem


def db(delta):
    """The baseline amplitude changed by ``delta`` dB."""
    return UNCHANGED * 10 ** (delta / 20)


def controlled(controls=(T2,), dependents=(), status=DawDependencyStatus.DECLARED):
    return DawControlledRoutingDeclaration(VersionRef("routing", "1"), status, dependents, (), controls)


OPTIONS = dict(criteria=GUARDED, measurements=MEASURED, definitions=(DEFINITION, T2_DEFINITION),
               session=replace(SESSION, routing=controlled()))  # fmt: skip


@pytest.fixture
def harness(tmp_path):
    made = []

    def make(**kwargs):
        made.append(Continuation(tmp_path, **{**OPTIONS, **kwargs}))
        return made[-1]

    yield make
    for item in made:
        item.close()


def payloads(result, kind):
    return [e.payload for e in result.trace.events if isinstance(e.payload, kind)]


def codes(result, kind):
    found = [getattr(e.payload, "code", None) for e in result.trace.events]
    return [code for code in found if isinstance(code, kind)]


def suspend(h):
    result = h.start()
    assert isinstance(result, RunSuspended), result
    return result


def request_of(suspended):
    return suspended.checkpoint_event.payload.awaiting.request


def stem_of(state, track):
    (found,) = [a for a in state.audio.artifacts if a.kind is ArtifactKind.STEM and a.source_track_ids == (track,)]
    return found


def guard_status(result):
    return [c for v in payloads(result, VerificationResult) for c in v.checks if c.condition_id == GUARD][-1].status


# --- the record ------------------------------------------------------------------------------------------------------


def test_the_existing_routing_record_keeps_its_exact_stored_form():
    stored = (
        '{"$t":"daw_export.DawRoutingDeclaration","f":{"dependent_track_ids":[{"$t":"identifiers.TrackId",'
        '"f":{"value":"t2"}}],"effect_notes":[],"reference":{"$t":"identifiers.VersionRef","f":{"name":"routing",'
        '"version":"1"}},"status":{"$e":"daw_export.DawDependencyStatus","v":"declared"}}}'
    )
    assert dumps(encode(routing())) == stored
    assert decode(loads(stored)) == routing() and type(decode(loads(stored))) is DawRoutingDeclaration
    assert daw_control_tracks(routing()) == ()


def test_a_controlled_declaration_round_trips_as_its_own_type_and_never_equals_the_base():
    record = controlled()
    again = decode(loads(dumps(encode(record))))
    assert again == record and type(again) is DawControlledRoutingDeclaration
    assert daw_control_tracks(record) == (T2,)
    assert record != DawRoutingDeclaration(record.reference, record.status, record.dependent_track_ids, ())
    assert record.dependent_track_ids == ()  # a control track is never a declared dependent


@pytest.mark.parametrize(
    "build",
    [
        lambda: controlled(controls=()),  # without controls the existing record is used
        lambda: controlled(controls=(T2, T2)),
        lambda: controlled(controls=("t2",)),
        lambda: controlled(controls=[T2]),
        lambda: controlled(controls=(T2,), dependents=(T2,)),  # an affected track is not a control
    ],
)
def test_invalid_control_declarations_are_refused(build):
    with pytest.raises(ValueError):
        build()


def test_the_bound_track_cannot_be_its_own_control():
    with pytest.raises(ValueError, match="control"):
        replace(SESSION, routing=controlled(controls=(T1,)))
    assert "control" in daw_export_coverage_problem(CHECKPOINT, X1, controlled(controls=(X1,)), outputs())


def test_a_session_refuses_a_control_track_without_exactly_one_current_stem(harness):
    with pytest.raises(ValueError, match="control"):
        harness(decisions=(), session=replace(SESSION, routing=controlled(controls=(TrackId("t9"),))))


# --- the one required-output calculation ---------------------------------------------------------------------------------


def test_required_outputs_are_the_target_dependents_controls_and_master_in_order():
    stem, mix = ArtifactKind.STEM, ArtifactKind.MIX
    assert daw_required_outputs(X1, routing(dependents=())) == ((stem, X1), (mix, X1))
    assert daw_required_outputs(X1, routing()) == ((stem, X1), (stem, X2), (mix, X1))
    both = controlled(controls=(X3,), dependents=(X2,))
    assert daw_required_outputs(X1, both) == ((stem, X1), (stem, X2), (stem, X3), (mix, X1))


def control_output(**changes):
    fields = dict(artifact_id=ArtifactId("x3"), replaces=ArtifactId("s3"), source_track_ids=(X3,),
                  file_name="kick.wav", **changes)  # fmt: skip
    return replace(outputs()[1], **fields)


def test_coverage_requires_exactly_the_declared_control_stems():
    declared = controlled(controls=(X3,))
    bass, pad, master = outputs()
    kick = control_output()
    assert daw_export_coverage_problem(CHECKPOINT, X1, declared, (bass, kick, master)) is None
    assert export_request(routing=declared, outputs=(bass, kick, master)).outputs[1] == kick
    for wrong in ((bass, master), (bass, kick, pad, master), (bass, pad, master), (bass, kick, kick, master)):
        assert daw_export_coverage_problem(CHECKPOINT, X1, declared, wrong) is not None
    # the same files stay outside the existing declaration's affected set
    assert daw_export_coverage_problem(CHECKPOINT, X1, routing(dependents=()), (bass, kick, master)) is not None


def test_unknown_routing_still_raises_with_controls():
    with pytest.raises(RoutingUnknownError):
        daw_export_coverage_problem(CHECKPOINT, X1, controlled(status=DawDependencyStatus.UNKNOWN), outputs())


@pytest.mark.parametrize("kind", [ArtifactKind.GROUP, ArtifactKind.MIX])
def test_a_member_that_would_keep_an_outdated_copy_of_a_control_is_refused(kind):
    # a group or second mix holding the control, not the target, would be retained beside the fresh control stem
    stale = replace(M1, artifact_id=ArtifactId("g1"), kind=kind, source_track_ids=(X2, X3))
    before = replace(CHECKPOINT, artifacts=(*CHECKPOINT.artifacts, stale))
    bass, _, master = outputs()
    problem = daw_export_coverage_problem(before, X1, controlled(controls=(X3,)), (bass, control_output(), master))
    assert problem is not None and "control" in problem
    assert daw_export_coverage_problem(before, X1, routing(dependents=()), (bass, master)) is None  # unchanged


# --- why the extension exists --------------------------------------------------------------------------------------------


def test_without_a_control_the_stem_guard_compares_the_retained_file_with_itself(harness):
    # The limitation that motivates ADR-047: whatever happened to T2 in the DAW, its old file stays the evidence.
    h = harness(decisions=(propose(0.0),), session=SESSION)
    suspended = suspend(h)
    assert all(T2 not in o.source_track_ids for o in request_of(suspended).outputs if o.kind is ArtifactKind.STEM)
    report = h.resume(suspended, h.operator_export(suspended, ACCEPT))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET
    assert stem_of(report.authoritative.state, T2) == stem_of(h.initial, T2)
    assert guard_status(report) is CheckStatus.PASS


# --- the complete path ---------------------------------------------------------------------------------------------------


def test_the_export_requests_a_fresh_control_stem(harness):
    h = harness(decisions=(propose(0.0),))
    request = request_of(suspend(h))
    assert [(o.kind, o.source_track_ids, o.file_name) for o in request.outputs] == [
        (ArtifactKind.STEM, (T1,), "01-stem.wav"),
        (ArtifactKind.STEM, (T2,), "02-stem.wav"),
        (ArtifactKind.MIX, (T1, T2), "03-master.wav"),
    ]
    assert request.routing == controlled() and request.routing.dependent_track_ids == ()


@pytest.mark.parametrize("delta", [0.2, -0.2])
def test_a_control_change_beyond_the_guard_rejects_the_candidate_and_restores_the_fader(harness, delta):
    h = harness(decisions=(propose(0.0), no_change))
    suspended = suspend(h)
    report = h.resume(suspended, h.operator_export(suspended, ACCEPT, stems={T2: db(delta)}))  # the target is met
    assert isinstance(report, RunReport), report
    assert guard_status(report) is CheckStatus.FAIL
    (finished,) = payloads(report, DawContinuationFinished)
    assert finished.disposition is not DawContinuationDisposition.ACCEPTED
    assert len(h.sent("restore_gain")) == 1  # the existing exact-target recovery
    assert report.final_run.final_project_state is FinalProjectState.RESTORED_TO_LAST_ACCEPTED
    assert report.authoritative.sequence == 0 and report.verified.state == h.initial
    assert stem_of(report.verified.state, T2) == stem_of(h.initial, T2)


@pytest.mark.parametrize("delta", [0.0, 0.05, -0.05])
def test_an_unchanged_or_smaller_change_follows_the_existing_guard_and_is_accepted(harness, delta):
    h = harness(decisions=(propose(0.0),))
    suspended = suspend(h)
    report = h.resume(suspended, h.operator_export(suspended, ACCEPT, stems={T2: db(delta)}))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET
    assert guard_status(report) is CheckStatus.PASS
    (receipt,) = payloads(report, ExecutionReceipt)
    assert [a.value for a in receipt.superseded_artifact_ids] == ["s1", "s2", "mix"]
    fresh = stem_of(report.authoritative.state, T2)  # the candidate carries the fresh control stem
    assert fresh.artifact_id == request_of(suspended).outputs[1].artifact_id
    assert fresh.location.endswith("02-stem.wav") and fresh in receipt.candidate_artifacts
    assert len(h.sent("restore_gain")) == 0


@pytest.mark.parametrize("problem", ["missing", "channels", "frames", "undeclared"])
def test_a_missing_or_incompatible_control_file_is_refused_at_import(harness, problem):
    h = harness(decisions=(propose(0.0),))
    suspended = suspend(h)
    manifest = h.operator_export(suspended, ACCEPT, extra="04-stem.wav" if problem == "undeclared" else None)
    control = request_of(suspended).outputs[1]
    path = h.exports / request_of(suspended).workspace.directory_token / control.file_name
    if problem == "missing":
        path.unlink()
    elif problem != "undeclared":
        wrong = write_wav(path, UNCHANGED, **({"channels": 1} if problem == "channels" else {"frames": FRAMES - 1}))
        files = tuple(replace(f, content_hash=wrong) if f.artifact_id == control.artifact_id else f
                      for f in manifest.files)  # fmt: skip
        manifest = replace(manifest, files=files)
    report = h.resume(suspended, manifest)
    assert isinstance(report, RunReport), report
    (observed,) = [o.outcome for o in payloads(report, OperationObserved) if o.operation is OperationKind.EXPORT_IMPORT]
    assert isinstance(observed, DawImportRejected)
    if problem in ("channels", "frames"):
        assert observed.code is DawImportRejectionCode.DIMENSIONS
    assert report.authoritative.sequence == 0 and payloads(report, ExecutionReceipt) == []
    assert len(h.sent("restore_gain")) == 1


def test_preflight_without_one_control_stem_is_a_rejection_not_a_write(harness, monkeypatch):
    h = harness(decisions=(propose(0.0), no_change))
    real = preflight_module.daw_required_outputs

    def without_the_control_stem(target, declared):
        return tuple((kind, TrackId("gone") if track == T2 else track) for kind, track in real(target, declared))

    monkeypatch.setattr(preflight_module, "daw_required_outputs", without_the_control_stem)
    report = h.start()
    assert codes(report, PreflightCode) == [PreflightCode.UNSUPPORTED_DEPENDENCY]
    assert h.sent("set_gain_db") == []


# --- protection ----------------------------------------------------------------------------------------------------------


def test_a_protected_control_is_exported_and_verified_but_never_edited(harness):
    h = harness(decisions=(propose(0.0, T2), propose(0.0)), protected=(T2,))
    suspended = suspend(h)  # the first proposal (on the protected control) is rejected, the second is written
    assert codes(suspended, AdmissionRejectionCode) == [AdmissionRejectionCode.PROTECTED_TRACK]
    assert len(h.sent("set_gain_db")) == 1
    report = h.resume(suspended, h.operator_export(suspended, ACCEPT))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET
    assert guard_status(report) is CheckStatus.PASS
    assert stem_of(report.authoritative.state, T2) != stem_of(h.initial, T2)


# --- suspension, restart, later rounds -----------------------------------------------------------------------------------


@pytest.mark.parametrize("delta, reason", [(0.0, R.CANDIDATE_CRITERIA_MET), (0.2, R.NO_CHANGE_PROPOSED)])
def test_a_durable_restart_keeps_the_control_export(tmp_path, delta, reason):
    first = durable(tmp_path, decisions=(propose(0.0),), fresh=True, **OPTIONS)
    try:
        suspended = suspend(first)
    finally:
        close(first)
    second = durable(tmp_path, decisions=(no_change, no_change), fresh=False, identity_start=1000, **OPTIONS)
    try:
        reloaded = reopen(second)
        assert isinstance(reloaded, RunSuspended) and reloaded.checkpoint_event == suspended.checkpoint_event
        assert type(request_of(reloaded).routing) is DawControlledRoutingDeclaration
        manifest = second.operator_export(reloaded, ACCEPT, stems={T2: db(delta)})
        report = second.resume(reloaded, manifest)
        assert isinstance(report, RunReport) and report.final_run.termination_reason is reason
        assert guard_status(report) is (CheckStatus.FAIL if delta else CheckStatus.PASS)
        assert len(second.sent("restore_gain")) == (1 if delta else 0)
        assert second.resume(reloaded, manifest).code is DawContinuationRefusalCode.ALREADY_CONTINUED
    finally:
        close(second)


def test_later_rounds_replace_the_accepted_control_and_compare_with_the_initial_one(harness):
    h = harness(decisions=(propose(0.0), propose(-0.5), no_change))
    first = suspend(h)
    manifest = h.operator_export(first, INTERMEDIATE, stems={T2: db(0.06)})  # inside the guard
    second = h.resume(first, manifest)
    assert isinstance(second, RunSuspended), second
    accepted = stem_of(second.checkpoint_event.payload.accepted.state, T2)
    assert accepted.artifact_id == request_of(first).outputs[1].artifact_id
    (control,) = [o for o in request_of(second).outputs if o.source_track_ids == (T2,)]
    assert control.replaces == accepted.artifact_id and control.artifact_id != accepted.artifact_id
    duplicate = h.resume(first, manifest)
    assert isinstance(duplicate, DawContinuationRefused)
    assert duplicate.code is DawContinuationRefusalCode.ALREADY_CONTINUED
    assert h.resume(first, other_manifest(manifest)).code is DawContinuationRefusalCode.MANIFEST_CONFLICT
    # +0.12 dB from the initial stem, but only +0.06 dB from the accepted one: the INITIAL guard still decides
    report = h.resume(second, h.operator_export(second, ACCEPT * 0.5, stems={T2: db(0.12)}))
    assert isinstance(report, RunReport), report
    assert guard_status(report) is CheckStatus.FAIL
    assert report.authoritative.sequence == 1 and len(h.sent("restore_gain")) == 1
    assert stem_of(report.authoritative.state, T2) == accepted  # the accepted fresh control is retained


def test_a_second_accepted_round_after_a_restart_exports_the_control_again(tmp_path):
    first = durable(tmp_path, decisions=(propose(0.0), propose(-0.5)), fresh=True, **OPTIONS)
    try:
        initial = suspend(first)
        second_stop = first.resume(initial, first.operator_export(initial, INTERMEDIATE))
        assert isinstance(second_stop, RunSuspended), second_stop
    finally:
        close(first)
    second = durable(tmp_path, decisions=(no_change,), fresh=False, identity_start=1000, **OPTIONS)
    try:
        reloaded = reopen(second)
        assert isinstance(reloaded, RunSuspended), reloaded
        report = second.resume(reloaded, second.operator_export(reloaded, ACCEPT * 0.5))
        assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET and report.authoritative.sequence == 2
        imports = payloads(report, DawImportVerified)
        controls = [v.request.outputs[1] for v in imports]
        assert [c.source_track_ids for c in controls] == [(T2,), (T2,)]
        assert controls[1].replaces == controls[0].artifact_id
    finally:
        close(second)


# --- identical bytes are a reported fact --------------------------------------------------------------------------------


@pytest.mark.parametrize("delta, identical", [(0.0, (T2,)), (0.05, ())])
def test_identical_control_bytes_are_reported_never_refused(harness, delta, identical):
    h = harness(decisions=(propose(0.0),))
    suspended = suspend(h)
    report = h.resume(suspended, h.operator_export(suspended, ACCEPT, stems={T2: db(delta)}))
    assert report.final_run.termination_reason is R.CANDIDATE_CRITERIA_MET  # equality decides nothing
    (verified,) = payloads(report, DawImportVerified)
    assert daw_identical_control_tracks(verified) == identical
    text = describe_outcome(report, run_id="run-1", tool_path="tool.json")
    (line,) = [x for x in text.splitlines() if "control stem" in x]
    assert T2.value in line and verified.request.export_id in line
    assert ("byte-identical" in line) is bool(identical)
    if identical:
        assert "compatible with a fresh export" in line and "does not prove" in line


def test_an_accepted_intermediate_round_reports_its_control_at_the_next_suspension(harness):
    h = harness(decisions=(propose(0.0), propose(-0.5)))
    first = suspend(h)
    assert "byte-identical" not in describe_outcome(first, run_id="run-1", tool_path="tool.json")
    second = h.resume(first, h.operator_export(first, INTERMEDIATE))
    assert "byte-identical" in describe_outcome(second, run_id="run-1", tool_path="tool.json")


def test_a_run_without_controls_reports_no_control_line(harness):
    h = harness(decisions=(propose(0.0),), session=SESSION)
    suspended = suspend(h)
    report = h.resume(suspended, h.operator_export(suspended, ACCEPT))
    (verified,) = payloads(report, DawImportVerified)
    assert daw_identical_control_tracks(verified) == ()
    for result in (suspended, report):
        assert "control stem" not in describe_outcome(result, run_id="run-1", tool_path="tool.json")


# --- drivers -------------------------------------------------------------------------------------------------------------


def controlled_setup(tmp_path, **kwargs):
    setup = Setup(tmp_path, **kwargs)
    setup.routing = controlled()
    return setup


def guarded_by_t2(setup):
    """The fixture run plus a 0.1 dB peak guard on the control stem."""
    original = setup.request

    def request(plan, diagnostics):
        base = original(plan, diagnostics)
        selector = MetricSelector(SAMPLE_PEAK_DBFS, AnalysisScope((T2,), SPAN))
        definition = replace(base.measurements[0].definition, selector=selector,
                             sources=(source_of(setup.artifacts[1]),))  # fmt: skip
        criteria = base.configuration.criteria
        guard = DeltaGuard(GUARD, selector, BaselineReference.INITIAL, MeasuredScalar(0.1, "dBFS"))
        return replace(
            base,
            configuration=replace(base.configuration, criteria=replace(criteria, guards=(*criteria.guards, guard))),
            measurements=(*base.measurements, ConditionMeasurement(GUARD, definition)),
            analysis_definitions=(definition, *base.analysis_definitions),
        )

    setup.request = request
    return setup


@pytest.mark.parametrize("t2_gain, accepted", [(1.0, True), (10 ** (0.2 / 20), False)])
def test_the_runtime_verifies_the_fresh_control_after_a_reopen(tmp_path, t2_gain, accepted):
    setup = guarded_by_t2(controlled_setup(tmp_path, gains=(0.0,)))
    with setup.create() as runtime:
        suspended = runtime.start()
    assert isinstance(suspended, RunSuspended), suspended
    reopened = DawAgentRuntime.reopen(
        config=setup.config, run_id=setup.request_id, provider_config=provider_config(), api_key="unit-test-only",
        clock=setup.clock, identities=setup.identities, provider_transport_factory=lambda *a: setup.provider,
        fl_transport_factory=setup.fl_factory,
    )  # fmt: skip
    with reopened as runtime:
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended, t2_gain=t2_gain))
    assert isinstance(report, RunReport), report
    assert guard_status(report) is (CheckStatus.PASS if accepted else CheckStatus.FAIL)
    assert (report.authoritative.sequence == 1) is accepted
    restores = [m for m in setup.world.sent if m["type"] == "restore_gain"]
    assert len(restores) == (0 if accepted else 1)


def leaves(value, path=()):
    """Every key path and value of a packet, independent of list order (lists are ordered by generated aliases)."""
    if isinstance(value, dict):
        return [leaf for key, item in value.items() for leaf in leaves(item, (*path, scrubbed(key)))]
    if isinstance(value, list):
        return [(path, "length", len(value)), *(leaf for item in value for leaf in leaves(item, path))]
    return [(path, scrubbed(value) if isinstance(value, str) else repr(value))]


def scrubbed(text):
    return re.sub(r"[0-9a-f]{12,}", "#", text)  # generated aliases and preparation digests


def test_the_decision_packet_is_unchanged_by_a_control_declaration(tmp_path):
    packets = []
    for name, build in (("plain", Setup), ("controlled", controlled_setup)):
        (tmp_path / name).mkdir()
        setup = build(tmp_path / name)
        with setup.create() as runtime:
            runtime.start()
        packets.append(sorted(leaves(setup.provider.calls[0]), key=repr))
    assert packets[0] == packets[1]
    assert "control" not in {part for path, *_ in packets[1] for part in path}


def preflight(setup):
    DawAgentRuntime._preflight(setup.config, setup.request(SimpleNamespace(specification=SPEC), ()),
                               setup.preparation.profile)  # fmt: skip


def with_control_member(setup, **changes):
    members = tuple(replace(a, **changes) if a.artifact_id == ArtifactId("s2") else a for a in setup.artifacts)
    setup.state = replace(setup.state, audio=replace(setup.state.audio, artifacts=members))


def test_the_format_preflight_covers_the_control_baseline(tmp_path):
    setup = controlled_setup(tmp_path)
    preflight(setup)
    with_control_member(setup, render_spec=VersionRef("other", "1"))
    with pytest.raises(ValueError, match="native export"):
        preflight(setup)
    setup.routing = routing(dependents=())
    preflight(setup)  # an undeclared stem is retained, so its render spec is not checked (existing behavior)


def test_the_encoding_preflight_covers_the_control_baseline(tmp_path):
    setup = controlled_setup(tmp_path)
    path = setup.root / "inputs" / "s2.wav"
    sf.write(path, np.repeat(setup.b[:, None], 2, axis=1), 44100, subtype="FLOAT")
    with_control_member(setup, content_hash=hashlib.sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="baseline export settings"):
        preflight(setup)


def test_a_run_file_may_declare_controls(tmp_path):
    setup = controlled_setup(tmp_path)
    loaded = load_run_config(write_run_config(setup, run_config_data(setup)), setup.config)
    assert loaded.session["routing"] == controlled()


def test_the_operator_instructions_mark_control_stems_and_status_lists_them(tmp_path, monkeypatch, capsys):
    env = make_env(tmp_path, monkeypatch, setup=controlled_setup(tmp_path))
    assert cli_start(env, accept=(NORMALIZED, DB)) == 0
    out = capsys.readouterr().out
    lines = [x for x in out.splitlines() if x.strip().startswith("- ")]
    (control,) = [x for x in lines if "control stem" in x]
    assert "02-stem.wav" in control and "not edited" in control and "not a declared dependency" in control
    assert "export it again" in control
    (shown,) = status(env.setup.config, "run-1")
    assert shown["awaiting_export"]["control_tracks"] == [T2.value]
