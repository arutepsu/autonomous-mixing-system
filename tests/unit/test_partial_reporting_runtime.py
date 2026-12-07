"""Owned-runtime partial masking reporting (ADR-060, Proposed; P2 groups B and D).

Synthetic numerical exports, labelled simulated FL and provider doubles only; no live provider, MIDI device or study
audio. Scripted decisions demonstrate contract behavior; no test asserts that a model should cut, boost or reach any
amount. Partial values are combinatorial completions of an experimental classification, not perceptual evidence.
"""

import hashlib
import json
import re
from dataclasses import replace

import numpy as np
import pytest
from agent_runtime_support import Setup, provider_config
from masking_support import ALIGNMENT
from test_claude_decision_maker import ABSTAIN, NO_CHANGE
from test_daw_cli_continue import export, proceed
from test_daw_cli_start import DB, NORMALIZED, RUN, make_env, start
from test_exploratory_interface import exploratory, trial
from test_feedback_runtime import data, feedback
from test_hypothesis_runtime import reopen, scripted, writes

from autonomous_mixing.adapters.decision_agent.coverage import HypothesisCoverageContext, MaskingCoverageContext
from autonomous_mixing.adapters.decision_agent.response import ResponseLimits, parse_decision_response
from autonomous_mixing.adapters.dsp_analysis.masking_preparation import dist10_long_band_fft_bins
from autonomous_mixing.adapters.dsp_analysis.partitions import LONG_BINS
from autonomous_mixing.adapters.journal import record_codec
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceVerified
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.masking_diagnosis import (
    EXPERIMENTAL_DIAGNOSIS_METRICS,
    ExperimentalMaskingHypothesisPolicy,
    measurement_policy_of,
)
from autonomous_mixing.core.records.masking_measurement import P1_PARTIAL_COMPLETION_REPORT, P1_PARTIAL_METRICS
from autonomous_mixing.core.records.observation import AnalysisScope, Unavailable
from autonomous_mixing.core.records.results import Success
from autonomous_mixing.core.records.run_report import RunSuspended
from autonomous_mixing.core.records.termination import TerminationReason as R
from autonomous_mixing.core.records.verification import MetricSelector
from autonomous_mixing.drivers.agent_runtime import DawAgentRuntime, RuntimeRefusal, partial_reporting_of
from autonomous_mixing.drivers.cli import main

SELECTION = "partial_completion_v1"
PARTIAL = tuple(m for m, _ in P1_PARTIAL_METRICS)
ROBUST = VersionRef("p1.experimental.robust_exceedance_cells", "1")
RUN_METRIC = VersionRef("p1.experimental.longest_robust_run_seconds", "1")
# Pinned with the pre-P2 driver modules (2026-12-07): structural record encodings of a feedback create without the
# selection. The prepared digest and artifact content hashes depend on the temporary root, so paths are normalized and
# every 64-hex digest is replaced by its first-appearance index (which digests are equal stays pinned, their values not);
# any change to legacy assembly's fields, values or digest-equality pattern changes these.
LEGACY_REQUEST = {
    "screened": "6d3560d11484111e168834fd105a70a718d0f33d075536e3ea0f17db7142fc2c",
    "interaction_hypotheses": "92c6aa8f44742d9420fa3a43e54d03a41ecf3258fd647b493419c875abc0f209",
}


def create(setup, **extra):
    """``Setup.create`` with extra keywords (the selection) and counting external factories."""
    from masking_support import LIMIT

    return DawAgentRuntime.create(
        config=setup.config,
        run_id=setup.request_id,
        preparation=setup.preparation,
        request_factory=extra.pop("request_factory", setup.request),
        provider_config=provider_config(),
        api_key="unit-test-only",
        max_evidence_bytes=LIMIT,
        max_audit_record_bytes=LIMIT,
        known_alignments=frozenset({ALIGNMENT.method}),
        clock=setup.clock,
        identities=setup.identities,
        provider_transport_factory=lambda config, key: setup.provider,
        fl_transport_factory=setup.fl_factory,
        **({"diagnosis_mode": setup.diagnosis_mode} if setup.diagnosis_mode is not None else {}),
        **extra,
    )


def structural(value, *roots):
    """The record encoding with local roots normalized and digests replaced by their first-appearance index."""
    text = record_codec.dumps(record_codec.encode(value))
    forms = {form for root in roots for form in (str(root), str(root.resolve()))}
    for form in sorted(forms, key=len, reverse=True):
        for escaped in (form.replace("\\", "\\" * 4), form.replace("\\", "\\" * 2), form):
            text = text.replace(escaped, "<ROOT>")
    assert "Temp" not in text
    seen = {}
    return re.sub(r"[0-9a-f]{64}", lambda m: f"<H{seen.setdefault(m.group(), len(seen))}>", text)


def normalized_sha(request, root):
    return hashlib.sha256(structural(request, root).encode()).hexdigest()


def aliased(document):
    """A packet section with aliases and digests replaced by their first-appearance index (both depend on the root)."""
    seen = {}
    text = re.sub(r"\b([a-z]+)-[0-9a-f]{12}\b", lambda m: f"{m.group(1)}-<{seen.setdefault(m.group(), len(seen))}>",
                  json.dumps(document, sort_keys=True))  # fmt: skip
    return re.sub(r"[0-9a-f]{64}", lambda m: f"<H{seen.setdefault(m.group(), len(seen))}>", text)


def coverage_of(runtime):
    return runtime.decision_maker.coverage


def section(packet):
    (direction,) = packet["partial_completion_report"]["directions"]
    return direction


# --- B5/B6/B7: assembly -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_legacy_create_is_unchanged_from_the_pre_p2_pin(tmp_path, mode):
    setup = feedback(Setup(tmp_path, diagnosis_mode=mode))
    with setup.create() as runtime:
        assert normalized_sha(runtime.request, tmp_path) == LEGACY_REQUEST[mode]
        assert coverage_of(runtime).partial_report is None


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_selection_adds_six_definitions_per_job_and_keeps_the_frozen_policy(tmp_path, mode):
    legacy_root, selected_root = tmp_path / "legacy", tmp_path / "selected"
    legacy_root.mkdir()
    selected_root.mkdir()
    with feedback(Setup(legacy_root, diagnosis_mode=mode)).create() as runtime:
        legacy = runtime.request
    with create(feedback(Setup(selected_root, diagnosis_mode=mode)), masking_reporting=SELECTION) as runtime:
        selected = runtime.request
        assert coverage_of(runtime).partial_report == P1_PARTIAL_COMPLETION_REPORT
        assert runtime.evidence._coverage == coverage_of(runtime)
    policy = measurement_policy_of(selected.provider_binding.diagnosis_policy)
    (job,) = policy.jobs
    assert [(d.selector.metric, d.unit) for d in job.measurements] == list(EXPERIMENTAL_DIAGNOSIS_METRICS)
    added = selected.analysis_definitions[len(legacy.analysis_definitions) :]
    base = job.measurements[0]
    assert added == tuple(
        replace(base, selector=MetricSelector(metric, base.selector.scope), unit=unit)
        for metric, unit in P1_PARTIAL_METRICS
    )
    legacy_part = selected.analysis_definitions[: len(legacy.analysis_definitions)]
    assert structural(legacy_part, selected_root) == structural(legacy.analysis_definitions, legacy_root)
    assert selected.configuration.analysis_spec.metric_ids == (*legacy.configuration.analysis_spec.metric_ids, *PARTIAL)
    # nothing else is stored for the selection: binding, policy, settings and mapping digest are unchanged
    fields = ("provider", "prompt", "response_schema")
    assert [getattr(selected.provider_binding, f) for f in fields] == [
        getattr(legacy.provider_binding, f) for f in fields
    ]
    assert structural(selected.provider_binding.diagnosis_policy, selected_root) == structural(
        legacy.provider_binding.diagnosis_policy, legacy_root
    )
    assert (
        json.loads(selected.provider_binding.runtime_settings).keys()
        == json.loads(legacy.provider_binding.runtime_settings).keys()
    )
    assert getattr(selected.provider_binding, "mapping_sha256", None) == getattr(
        legacy.provider_binding, "mapping_sha256", None
    )
    assert partial_reporting_of(selected) == P1_PARTIAL_COMPLETION_REPORT and partial_reporting_of(legacy) is None


def test_invalid_selection_value_is_refused_before_any_runtime_directory(tmp_path):
    setup = feedback(Setup(tmp_path))
    with pytest.raises(ValueError, match="masking reporting"):
        create(setup, masking_reporting="partial_completion_v2")
    assert not (setup.config.run_store_dir / (setup.request_id.value + ".runtime")).exists()
    assert not setup.config.store_path(setup.request_id.value).exists()


def test_selection_with_other_criteria_is_refused_before_provider_or_midi(tmp_path):
    setup = exploratory(Setup(tmp_path))
    opened = []
    original_fl = setup.fl_factory

    def fl(journal):
        opened.append("midi")
        return original_fl(journal)

    setup.fl_factory = fl
    with pytest.raises(ValueError, match="feedback"):
        create(setup, masking_reporting=SELECTION)
    assert opened == [] and setup.provider.calls == []
    assert not setup.config.store_path(setup.request_id.value).exists()


# --- B8: recovering the selection from stored definitions ----------------------------------------------------------------


@pytest.fixture(scope="module")
def selected_request(tmp_path_factory):
    setup = feedback(Setup(tmp_path_factory.mktemp("selected")))
    with create(setup, masking_reporting=SELECTION) as runtime:
        return runtime.request


def _without(request, metric):
    return tuple(d for d in request.analysis_definitions if d.selector.metric != metric)


def _changed(request, metric, **changes):
    return tuple(replace(d, **changes) if d.selector.metric == metric else d for d in request.analysis_definitions)


def _cross_pair(request):
    (d,) = [d for d in request.analysis_definitions if d.selector.metric == PARTIAL[0]]
    scope = d.selector.scope
    moved = AnalysisScope(tuple(reversed(scope.track_ids)), scope.time_range)
    return (*_without(request, PARTIAL[0]), replace(d, selector=MetricSelector(PARTIAL[0], moved)))


MISMATCHED = [
    ("five of six", lambda q: _without(q, PARTIAL[2])),
    ("wrong unit", lambda q: _changed(q, PARTIAL[0], unit="fraction")),
    ("wrong specification", lambda q: _changed(q, PARTIAL[1], analysis_spec=VersionRef("other.spec", "1"))),
    ("wrong analyzer", lambda q: _changed(q, PARTIAL[1], analyzer=VersionRef("autonomous_mixing.other", "1"))),
    ("wrong alignment", lambda q: _changed(q, PARTIAL[3], alignment=VersionRef("other.alignment", "1"))),
    (
        "reordered sources",
        lambda q: tuple(
            replace(d, sources=tuple(reversed(d.sources))) if d.selector.metric == PARTIAL[4] else d
            for d in q.analysis_definitions
        ),
    ),  # fmt: skip
    ("cross-pair scope", _cross_pair),
]


@pytest.mark.parametrize("label,change", MISMATCHED)
def test_incomplete_or_mismatched_stored_definitions_are_refused(selected_request, label, change):
    definitions = change(selected_request)
    # a removed definition also leaves the requested metrics, so the core RunRequest accepts the shape and the
    # refusal under test is partial_reporting_of's own
    defined = {d.selector.metric for d in definitions}
    configuration = selected_request.configuration
    spec = configuration.analysis_spec
    metrics = tuple(m for m in spec.metric_ids if m not in PARTIAL or m in defined)
    try:
        tampered = replace(
            selected_request,
            configuration=replace(configuration, analysis_spec=replace(spec, metric_ids=metrics)),
            analysis_definitions=definitions,
        )
    except ValueError:
        pytest.skip(f"{label}: the core RunRequest itself refuses this shape")
    with pytest.raises(RuntimeRefusal, match="supplemental partial-masking definitions"):
        partial_reporting_of(tampered)


def test_legacy_request_has_no_selection(selected_request):
    configuration = selected_request.configuration
    spec = configuration.analysis_spec
    legacy = replace(
        selected_request,
        configuration=replace(
            configuration, analysis_spec=replace(spec, metric_ids=tuple(m for m in spec.metric_ids if m not in PARTIAL))
        ),
        analysis_definitions=tuple(
            d for d in selected_request.analysis_definitions if d.selector.metric not in PARTIAL
        ),
    )
    assert partial_reporting_of(legacy) is None


# --- D17-D20: behavior with synthetic exports ---------------------------------------------------------------------------


def cut_export(setup, suspended):
    """A synthetic export in which the masker's second half leaves the energy screen (labelled numerical fixture)."""
    original = setup.a
    k = np.arange(setup.n)
    cut = original.copy()
    cut[setup.n // 2 :] = np.rint(1 * np.sin(2 * np.pi * 1000 * k[setup.n // 2 :] / 44100)) / 32768
    setup.a = cut
    try:
        return setup.export(suspended)
    finally:
        setup.a = original


def cites_partial(gain):
    def reply(packet):
        document = trial(gain)(packet)
        document["evidence_refs"] = [section(packet)["valid_cells"]["evidence"]]
        return document

    return reply


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_fresh_partial_report_after_a_cut_export_with_legacy_aggregate_unavailable(tmp_path, mode):
    setup = feedback(Setup(tmp_path, diagnosis_mode=mode))
    scripted(setup, cites_partial(0.0), NO_CHANGE)
    with create(setup, masking_reporting=SELECTION) as runtime:
        first = runtime.start()
    assert isinstance(first, RunSuspended)
    with reopen(setup) as runtime:
        assert coverage_of(runtime).partial_report == P1_PARTIAL_COMPLETION_REPORT
        final = runtime.continue_export(runtime.suspended, cut_export(setup, runtime.suspended))
    assert final.final_run.termination_reason is R.NO_CHANGE_PROPOSED
    before, after = setup.provider.calls
    assert before["schema"][1] == after["schema"][1] == "8"
    assert section(before)["classification"] == "complete"
    report = section(after)
    assert report["classification"] in ("partial", "uninformative") and report["unknown_cells"]["value"] > 0
    current = {o["alias"]: o for o in after["observations"] if o["current"]}
    assert all(
        report[k]["evidence"] in current for k in report if isinstance(report[k], dict) and "evidence" in report[k]
    )
    assert not {e["evidence"] for e in section(before).values() if isinstance(e, dict) and "evidence" in e} & set(
        current
    )
    legacy = [o for o in after["observations"] if o["current"] and o["metric"][0] in (ROBUST.name, RUN_METRIC.name)]
    assert legacy and all(o["result"].get("unavailable") is True for o in legacy)


@pytest.mark.parametrize("reply,reason", [(NO_CHANGE, R.NO_CHANGE_PROPOSED), (ABSTAIN, R.INSUFFICIENT_EVIDENCE)])
def test_normal_stops_are_unchanged_by_reporting(tmp_path, reply, reason):
    results = {}
    for name, extra in (("legacy", {}), ("selected", {"masking_reporting": SELECTION})):
        root = tmp_path / name
        root.mkdir()
        setup = feedback(Setup(root))
        scripted(setup, reply)
        with create(setup, **extra) as runtime:
            result = runtime.start()
        results[name] = (result.final_run.termination_reason, len(writes(setup)), len(setup.provider.calls))
        packet = setup.provider.calls[0]
        results[name + "-options"] = packet["decision_options"]
        results[name + "-diagnosis"] = aliased(packet["diagnosis"])
    assert results["legacy"] == results["selected"] == (reason, 0, 1)
    assert results["legacy-options"] == results["selected-options"]
    assert results["legacy-diagnosis"] == results["selected-diagnosis"]


def test_recorded_exchange_parses_only_with_the_reporting_context(tmp_path):
    setup = feedback(Setup(tmp_path))
    scripted(setup, NO_CHANGE)
    with create(setup, masking_reporting=SELECTION) as runtime:
        result = runtime.start()
        coverage = coverage_of(runtime)
    (proof,) = [e.payload for e in result.trace.events if isinstance(e.payload, DecisionEvidenceVerified)]
    common = dict(request=proof.exchange.request, situation=proof.situation, identities=setup.identities,
                  limits=ResponseLimits(1 << 20))  # fmt: skip
    assert isinstance(parse_decision_response(proof.exchange.response, coverage=coverage, **common), Success)
    kind = HypothesisCoverageContext if isinstance(coverage.policy, ExperimentalMaskingHypothesisPolicy) else (
        MaskingCoverageContext)  # fmt: skip
    plain = kind(coverage.policy, dist10_long_band_fft_bins(), 2 * (LONG_BINS - 1))
    with pytest.raises(ValueError):
        parse_decision_response(proof.exchange.response, coverage=plain, **common)


def test_reopen_refuses_tampered_schema_five_evidence_before_provider_or_midi(tmp_path):
    setup = feedback(Setup(tmp_path))
    scripted(setup, trial(0.0), NO_CHANGE)
    with create(setup, masking_reporting=SELECTION) as runtime:
        assert isinstance(runtime.start(), RunSuspended)
    evidence = setup.config.run_store_dir / (setup.request_id.value + ".runtime") / "evidence"
    schema_five = [p for p in evidence.glob("*.json") if json.loads(p.read_bytes())["schema_version"] == 5]
    assert schema_five
    document = json.loads(schema_five[0].read_bytes())
    document["partial"]["known_robust"] += 1
    schema_five[0].write_bytes(
        json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    )
    opened = []
    with pytest.raises(RuntimeRefusal, match="evidence"):
        reopen(setup, opened)
    assert opened == []


def test_unavailable_partial_fraction_is_never_sent_as_a_value(tmp_path):
    """Control on the sent payload: an Unavailable observation is public only as ``unavailable: true``."""
    setup = feedback(Setup(tmp_path))
    scripted(setup, NO_CHANGE)
    with create(setup, masking_reporting=SELECTION) as runtime:
        runtime.start()
    packet = setup.provider.calls[0]
    for entry in section(packet).values():
        if isinstance(entry, dict) and entry.get("unavailable"):
            assert "value" not in entry
    assert not any(isinstance(o.get("result"), Unavailable) for o in packet["observations"])


USE = (
    "Supplemental descriptive report. It does not diagnose a fault or grant permission, but may inform exploratory "
    "judgement under the existing controls."
)


def test_cli_schema6_run_keeps_its_stored_selection_after_the_run_file_is_removed(tmp_path, monkeypatch, capsys):
    setup = feedback(Setup(tmp_path))
    scripted(setup, trial(0.0), NO_CHANGE)
    document = {**data(setup), "schema": 6, "masking_reporting": SELECTION}
    env = make_env(tmp_path, monkeypatch, setup=setup, data=document)
    assert start(env, accept=(NORMALIZED, DB)) == 0
    assert USE in capsys.readouterr().out
    env.run.unlink()
    export(env)
    assert proceed(env) == 0
    assert USE in capsys.readouterr().out
    assert [p["schema"][1] for p in setup.provider.calls] == ["8", "8"]
    assert main(["daw", "status", "--config", str(env.tool), "--run-id", RUN, "--json"]) == 4
    shown = json.loads(capsys.readouterr().out)
    assert shown["masking_reporting"] == {"mode": SELECTION, "meaning": USE}


# --- review follow-up: the recovered selection must equal the explicit option ---------------------------------------------


def test_factory_added_partial_definitions_without_the_option_are_refused(tmp_path):
    setup = feedback(Setup(tmp_path))
    support = EXPERIMENTAL_DIAGNOSIS_METRICS[0][0]

    def factory(plan, diagnostics):
        added = tuple(
            replace(d, selector=MetricSelector(metric, d.selector.scope), unit=unit)
            for d in diagnostics
            if d.selector.metric == support
            for metric, unit in P1_PARTIAL_METRICS
        )
        return setup.request(plan, diagnostics + added)

    opened = []
    original_fl = setup.fl_factory

    def fl(journal):
        opened.append("midi")
        return original_fl(journal)

    setup.fl_factory = fl
    with pytest.raises(ValueError, match="explicit masking reporting"):
        create(setup, request_factory=factory)
    assert opened == [] and setup.provider.calls == []
    assert not setup.config.store_path(setup.request_id.value).exists()


def test_mismatched_stored_definitions_are_labelled_unavailable(selected_request):
    from types import SimpleNamespace

    from autonomous_mixing.drivers.daw_commands import _labels, _masking_reporting

    tampered = replace(selected_request, analysis_definitions=_changed(selected_request, PARTIAL[0], unit="fraction"))
    shown = _masking_reporting(tampered)
    assert shown["mode"] == "unavailable" and "supplemental partial-masking definitions" in shown["problem"]
    lines = _labels(SimpleNamespace(request=tampered, trace=SimpleNamespace(events=())))
    (line,) = [line for line in lines if line.startswith("masking reporting")]
    assert line.startswith("masking reporting unavailable:") and "None" not in line
