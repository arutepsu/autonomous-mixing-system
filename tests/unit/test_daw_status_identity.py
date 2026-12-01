"""Read-only status refuses store-identity/provenance contradictions; synthetic simulated runs only."""

import json
import shutil

import pytest
from test_daw_cli_status import apply_guards, files
from test_hypothesis_runtime import rewrite, status, suspended

from autonomous_mixing.drivers import daw_commands


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
@pytest.mark.parametrize("as_json", [True, False])
@pytest.mark.parametrize("damage", ["copied", "stripped"])
def test_status_refuses_local_identity_or_provider_binding_contradictions(
    tmp_path, monkeypatch, capsys, mode, as_json, damage
):
    setup, _ = suspended(tmp_path, mode=mode)
    selected = "run-1"
    if damage == "copied":
        selected = "copied"
        shutil.copyfile(setup.config.store_path("run-1"), setup.config.store_path(selected))
        reason = "stored run ID does not match the requested run ID"
    else:
        rewrite(setup, lambda binding: None)
        reason = "provider decision evidence exists without a provider binding"
    before = files(tmp_path)
    apply_guards(monkeypatch)
    calls = []
    original = daw_commands._fl_facts

    def spy(*args, **kwargs):
        calls.append("FL")
        return original(*args, **kwargs)

    monkeypatch.setattr(daw_commands, "_fl_facts", spy)
    args = ["--run-id", selected, *(["--json"] if as_json else [])]
    assert status(setup, *args) == 4
    output = capsys.readouterr().out
    if as_json:
        shown = json.loads(output)
        assert shown["run_id"] == selected
        assert shown["classification"] == "unavailable"
        assert reason in shown["explanation"]
        assert not {"provider", "recorded_state", "awaiting_export"} & shown.keys()
    else:
        assert f"{selected}: unavailable" in output and reason in output
        assert "suspended_resumable" not in output and "then run" not in output
    assert calls == []
    assert files(tmp_path) == before


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_copied_store_does_not_hide_the_original_provider_run(tmp_path, monkeypatch, capsys, mode):
    setup, _ = suspended(tmp_path, mode=mode)
    shutil.copyfile(setup.config.store_path("run-1"), setup.config.store_path("copied"))
    before = files(tmp_path)
    apply_guards(monkeypatch)
    assert status(setup, "--json") == 4
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == 2
    shown = {row["run_id"]: row for row in rows}
    assert set(shown) == {"copied", "run-1"}
    assert shown["copied"]["classification"] == "unavailable"
    assert shown["run-1"]["classification"] == "provider_evidence_unavailable"
    assert files(tmp_path) == before


@pytest.mark.parametrize(
    "stem",
    ["run-1 - Copy", "run-1 (1)", "run-1.bak", "x" * 65],
    ids=["explorer-copy", "numbered-copy", "backup", "too-long"],
)
@pytest.mark.parametrize("as_json", [True, False])
def test_ordinary_copy_filenames_do_not_abort_the_listing(tmp_path, monkeypatch, capsys, stem, as_json):
    setup, _ = suspended(tmp_path)
    shutil.copyfile(setup.config.store_path("run-1"), setup.config.run_store_dir / (stem + ".sqlite"))
    before = files(tmp_path)
    apply_guards(monkeypatch)
    assert status(setup, *(["--json"] if as_json else [])) == 4
    output = capsys.readouterr().out
    if as_json:
        rows = json.loads(output)
        assert len(rows) == 2
        shown = {r["run_id"]: r for r in rows}
        assert shown[stem]["classification"] == "unavailable"
        assert "filename" in shown[stem]["explanation"]
        assert shown["run-1"]["classification"] == "provider_evidence_unavailable"
    else:
        assert f"{stem}: unavailable" in output and "filename" in output
        assert "run-1: provider_evidence_unavailable" in output
    assert files(tmp_path) == before


@pytest.mark.parametrize("as_json", [True, False])
def test_a_non_provider_run_remains_listed_beside_an_ordinary_copy(tmp_path, monkeypatch, capsys, as_json):
    from test_daw_cli import crashed

    from autonomous_mixing.drivers.cli import main
    from autonomous_mixing.drivers.daw_runtime import load_config

    tool = crashed(tmp_path, point="none")
    config = load_config(tool)
    stem = "run-1 - Copy"
    shutil.copyfile(config.store_path("run-1"), config.run_store_dir / (stem + ".sqlite"))
    before = files(tmp_path)
    apply_guards(monkeypatch)
    assert main(["daw", "status", "--config", str(tool), *(["--json"] if as_json else [])]) == 4
    output = capsys.readouterr().out
    if as_json:
        shown = {r["run_id"]: r for r in json.loads(output)}
        assert shown[stem]["classification"] == "unavailable"
        assert shown["run-1"]["classification"] == "suspended_resumable"
    else:
        assert f"{stem}: unavailable" in output and "run-1: suspended_resumable" in output
    assert files(tmp_path) == before


@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
@pytest.mark.parametrize("as_json", [True, False])
def test_rejected_provider_evidence_still_requires_a_binding(tmp_path, monkeypatch, capsys, mode, as_json):
    from types import SimpleNamespace

    from test_coordinator import propose
    from test_hypothesis_runtime import make

    from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceRejected, DecisionEvidenceVerified

    setup = make(tmp_path, mode=mode, objective=False)
    with setup.create() as runtime:
        runtime.decision_maker = SimpleNamespace(decide=lambda situation, objectives=(): propose(-1.0)(situation, 1))
        report = runtime.start()
    assert any(isinstance(e.payload, DecisionEvidenceRejected) for e in report.trace.events)
    assert not any(isinstance(e.payload, DecisionEvidenceVerified) for e in report.trace.events)
    assert daw_commands.status(setup.config, "run-1")[0]["classification"] == "provider_evidence_unavailable"
    rewrite(setup, lambda binding: None)
    before = files(tmp_path)
    apply_guards(monkeypatch)

    def fail(*args, **kwargs):
        raise AssertionError("binding contradiction reached FL access")

    monkeypatch.setattr(daw_commands, "_fl_facts", fail)
    assert status(setup, "--run-id", "run-1", *(["--json"] if as_json else [])) == 4
    output = capsys.readouterr().out
    if as_json:
        shown = json.loads(output)
        assert shown["classification"] == "unavailable"
        assert "provider decision evidence exists without a provider binding" in shown["explanation"]
        assert not {"provider", "recorded_state", "awaiting_export"} & shown.keys()
    else:
        assert "run-1: unavailable" in output
        assert "provider decision evidence exists without a provider binding" in output
    assert files(tmp_path) == before


@pytest.mark.parametrize("name", ["run-1 - Copy", "x" * 65])
def test_invalid_operator_run_id_remains_a_configuration_error(tmp_path, monkeypatch, capsys, name):
    setup, _ = suspended(tmp_path)
    before = files(tmp_path)
    apply_guards(monkeypatch)

    def fail(*args, **kwargs):
        raise AssertionError("invalid operator run ID reached FL access")

    monkeypatch.setattr(daw_commands, "_fl_facts", fail)
    assert status(setup, "--run-id", name, "--json") == 2
    captured = capsys.readouterr()
    assert captured.err and not captured.out
    assert files(tmp_path) == before
