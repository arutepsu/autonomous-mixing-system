"""Driver freezing, reload and labelling of producer-approved objectives, Increment 2 (ADR-046, Proposed).

Real internal components over synthetic numerical WAVs (unit-test data only); the provider and the FL device are
labelled transport doubles. No live provider, MIDI device or export. Objective-driven outcomes are engineering
outcomes: whether a declared measured objective was met within the declared criteria, never a masking correction or a
claim of perceptual improvement.
"""

import hashlib
import json
from datetime import datetime, timezone

import pytest
from agent_runtime_support import Setup, harness_approval, provider_config
from run_config_support import run_config_data, write_run_config

from autonomous_mixing.adapters.journal.record_codec import encode
from autonomous_mixing.core.records.decision import ProposeObjectiveAction
from autonomous_mixing.core.records.decision_gate import ReadyForAdmission
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.objectives import ObjectiveApprovalSet
from autonomous_mixing.core.records.run_report import RunSuspended
from autonomous_mixing.drivers.agent_runtime import DawAgentRuntime, RuntimeRefusal
from autonomous_mixing.drivers.daw_commands import describe_outcome
from autonomous_mixing.drivers.daw_runtime import ConfigError, load_run_config

RUNTIME = "run-1.runtime"


def objective_dir(setup):
    return setup.config.run_store_dir / RUNTIME / "objectives"


def started(tmp_path, **kwargs):
    setup = Setup(tmp_path, approvals=(harness_approval(),), gains=(0.0,), **kwargs)
    with setup.create() as runtime:
        result = runtime.start()
        binding = runtime.request.provider_binding
    return setup, result, binding


def reopen(setup, **kwargs):
    opened = []
    runtime = DawAgentRuntime.reopen(
        config=setup.config, run_id=setup.request_id, provider_config=provider_config(), api_key="unit-test-only",
        clock=setup.clock, identities=setup.identities,
        provider_transport_factory=kwargs.get("provider", lambda *a: opened.append(a) or setup.provider),
        fl_transport_factory=kwargs.get("fl", lambda journal: opened.append(journal) or setup.fl_factory(journal)),
    )  # fmt: skip
    return runtime, opened


# --- freezing at create ---------------------------------------------------------------------------------------------


def test_create_freezes_the_approvals_and_the_provider_sees_an_unmet_objective(tmp_path):
    setup, result, binding = started(tmp_path)
    assert isinstance(result, RunSuspended), result
    settings = json.loads(binding.runtime_settings)
    (frozen,) = objective_dir(setup).iterdir()
    digest = hashlib.sha256(frozen.read_bytes()).hexdigest()
    assert settings["objective_approvals_sha256"] == digest and frozen.name == f"{digest}.json"
    (recorded,) = [e.payload for e in result.trace.events if isinstance(e.payload, ObjectiveApprovalSet)]
    assert recorded.approvals == (harness_approval(),)
    packet = setup.provider.calls[0]
    (entry,) = packet["approved_objectives"]
    assert entry["status"] == "unmet" and packet["decision_options"]["propose_objective_action"]["available"]
    (route,) = [e.payload for e in result.trace.events if isinstance(e.payload, ReadyForAdmission)]
    assert isinstance(route.decision.outcome, ProposeObjectiveAction)
    text = describe_outcome(result, run_id="run-1", tool_path="tool.json")
    assert "objective-driven engineering action" in text and "not a masking correction" in text


def test_a_run_without_approvals_keeps_its_previous_binding_and_artifacts(tmp_path):
    setup = Setup(tmp_path)
    with setup.create() as runtime:
        settings = json.loads(runtime.request.provider_binding.runtime_settings)
    assert "objective_approvals_sha256" not in settings and not objective_dir(setup).exists()


@pytest.mark.parametrize(
    "change, message",
    [
        (dict(metric=VersionRef("p1.experimental.robust_exceedance_cells", "1")), "eligible"),
        (dict(declared_by=None), "declared"),
        (dict(threshold=None), "target"),
    ],
)
def test_ineligible_late_or_mismatched_approvals_are_refused_before_any_run_store(tmp_path, change, message):
    from autonomous_mixing.core.records.context import AssertionSource
    from autonomous_mixing.core.records.observation import MeasuredScalar

    if change.get("declared_by", 0) is None:
        change = dict(declared_by=AssertionSource("producer", datetime(2030, 1, 1, tzinfo=timezone.utc)))
    if change.get("threshold", 0) is None:
        change = dict(threshold=MeasuredScalar(-11.0, "dBFS"))
    setup = Setup(tmp_path, approvals=(harness_approval(**change),))
    with pytest.raises(ValueError, match=message):
        setup.create()
    assert not setup.config.store_path("run-1").exists() and setup.world is None  # no store, no MIDI transport


def test_an_objective_whose_target_is_not_measured_on_its_own_stem_is_refused(tmp_path):
    from dataclasses import replace

    from masking_support import source_of

    setup = Setup(tmp_path, approvals=(harness_approval(),))
    original = setup.request

    def from_the_mix(plan, diagnostics):
        request = original(plan, diagnostics)
        mix = source_of(setup.artifacts[2])
        (target,) = [m for m in request.measurements if m.condition_id.value == "target"]
        on_mix = replace(target.definition, sources=(mix,))  # the t1 target measured on the master instead
        measurements = tuple(replace(m, definition=on_mix) if m.definition == target.definition else m
                             for m in request.measurements)  # fmt: skip
        definitions = tuple(d for d in request.analysis_definitions if d != target.definition) + (on_mix,)
        return replace(request, measurements=measurements, analysis_definitions=definitions)

    setup.request = from_the_mix
    with pytest.raises(ValueError, match="stem"):
        setup.create()


# --- reload ---------------------------------------------------------------------------------------------------------


def test_reopen_reloads_the_frozen_approvals_and_never_resends(tmp_path):
    setup, result, _ = started(tmp_path)
    calls = len(setup.provider.calls)
    runtime, _ = reopen(setup)
    with runtime:
        assert runtime.objectives == (harness_approval(),)
        assert runtime.suspended.checkpoint_event == result.checkpoint_event
    assert len(setup.provider.calls) == calls


@pytest.mark.parametrize("damage", ["altered", "missing", "extra"])
def test_damaged_frozen_approvals_refuse_before_provider_or_midi_construction(tmp_path, damage):
    setup, _, _ = started(tmp_path)
    (frozen,) = objective_dir(setup).iterdir()
    if damage == "altered":
        frozen.write_bytes(frozen.read_bytes().replace(b"Approved", b"approved"))
    elif damage == "missing":
        frozen.unlink()
    else:
        (objective_dir(setup) / ("0" * 64 + ".json")).write_text("[]", encoding="utf-8")
    opened = []
    with pytest.raises(RuntimeRefusal, match="approval"):
        DawAgentRuntime.reopen(config=setup.config, run_id=setup.request_id, provider_config=provider_config(),
                               api_key="unit-test-only", provider_transport_factory=lambda *a: opened.append(a),
                               fl_transport_factory=lambda *a: opened.append(a))  # fmt: skip
    assert opened == []


def test_an_approvals_directory_without_a_recorded_digest_is_refused(tmp_path):
    setup = Setup(tmp_path, silent=True)
    with setup.create() as runtime:
        runtime.start()
    objective_dir(setup).mkdir()
    opened = []
    with pytest.raises(RuntimeRefusal, match="approval"):
        DawAgentRuntime.reopen(config=setup.config, run_id=setup.request_id, provider_config=provider_config(),
                               api_key="unit-test-only", provider_transport_factory=lambda *a: opened.append(a),
                               fl_transport_factory=lambda *a: opened.append(a))  # fmt: skip
    assert opened == []


def _altered_recording(monkeypatch, alteration):
    """A genuine durable run whose start records the approval set as ``alteration`` says (test-only fault injection)."""
    from dataclasses import replace

    import autonomous_mixing.core.loop.coordinator as coordinator

    real = coordinator.record

    def record(progress, payload, *args, **kwargs):
        if not isinstance(payload, ObjectiveApprovalSet):
            return real(progress, payload, *args, **kwargs)
        if alteration == "missing":
            return (progress, None)
        if alteration == "mismatched":
            payload = replace(payload, approvals=(harness_approval(statement="Another declared statement."),))
            return real(progress, payload, *args, **kwargs)
        progress, stop = real(progress, payload, *args, **kwargs)
        assert stop is None
        return real(progress, payload, *args, **kwargs)  # duplicate

    monkeypatch.setattr(coordinator, "record", record)


@pytest.mark.parametrize("alteration, count", [("missing", 0), ("mismatched", 1), ("duplicate", 2)])
def test_a_digest_requires_exactly_one_matching_recorded_approval_set_before_any_transport(
    tmp_path, monkeypatch, alteration, count
):
    _altered_recording(monkeypatch, alteration)
    setup, result, binding = started(tmp_path)
    monkeypatch.undo()
    assert isinstance(result, RunSuspended), result  # resumable but for the recorded approvals
    assert sum(isinstance(e.payload, ObjectiveApprovalSet) for e in result.trace.events) == count
    assert "objective_approvals_sha256" in json.loads(binding.runtime_settings)
    opened, assembled = [], []
    real = DawAgentRuntime._assemble.__func__
    monkeypatch.setattr(DawAgentRuntime, "_assemble",
                        classmethod(lambda cls, *a, **k: assembled.append(1) or real(cls, *a, **k)))  # fmt: skip
    with pytest.raises(RuntimeRefusal, match="recorded objective approvals"):
        reopen(setup, provider=lambda *a: opened.append("provider") or setup.provider,
               fl=lambda journal: opened.append("fl") or setup.fl_factory(journal))  # fmt: skip
    assert opened == [] and assembled == []  # neither factory ran and nothing was assembled


def test_a_suspended_run_without_approvals_still_reopens_without_an_approval_set(tmp_path):
    setup = Setup(tmp_path)
    with setup.create() as runtime:
        suspended = runtime.start()
    assert isinstance(suspended, RunSuspended), suspended
    assert not any(isinstance(e.payload, ObjectiveApprovalSet) for e in suspended.trace.events)
    runtime, _ = reopen(setup)
    with runtime:
        assert runtime.objectives == () and runtime.suspended == suspended


# --- run file -------------------------------------------------------------------------------------------------------


def test_run_file_schema_2_declares_approvals_and_schema_1_refuses_them(tmp_path):
    setup = Setup(tmp_path)
    data = run_config_data(setup)
    data.update(schema=2, objective_approvals=[encode(harness_approval())])
    loaded = load_run_config(write_run_config(setup, data), setup.config)
    assert loaded.objective_approvals == (harness_approval(),)
    data.update(schema=1)
    with pytest.raises(ConfigError, match="objective_approvals"):
        load_run_config(write_run_config(setup, data), setup.config)
    data = run_config_data(setup)
    assert load_run_config(write_run_config(setup, data), setup.config).objective_approvals == ()
    data.update(schema=2)
    with pytest.raises(ConfigError, match="objective_approvals"):
        load_run_config(write_run_config(setup, data), setup.config)  # schema 2 requires the explicit list
    data.update(objective_approvals=[encode(harness_approval()), encode(harness_approval())])
    with pytest.raises(ConfigError, match="objective_approvals"):
        load_run_config(write_run_config(setup, data), setup.config)


def test_a_reopened_run_continues_its_export_to_a_labelled_engineering_outcome(tmp_path):
    from autonomous_mixing.core.records.run_report import RunReport
    from autonomous_mixing.core.records.termination import TerminationReason

    setup, result, _ = started(tmp_path)
    calls = len(setup.provider.calls)
    runtime, _ = reopen(setup)
    with runtime:
        report = runtime.continue_export(runtime.suspended, setup.export(runtime.suspended))
    assert isinstance(report, RunReport), report
    assert report.final_run.termination_reason is TerminationReason.CANDIDATE_CRITERIA_MET
    assert len(setup.provider.calls) == calls  # the recorded decision was never resent
    text = describe_outcome(report, run_id="run-1", tool_path="tool.json")
    assert "engineering criteria only" in text and "objective-driven engineering action" in text
    assert "masking correction" in text and "improved" not in text
