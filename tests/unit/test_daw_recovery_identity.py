"""``daw recover`` refuses a store that is not the requested run's, in the preview and in the execution (ADR-051).

Disposable stores of real crashed child processes and simulated FL hosts only; no live recovery, MIDI or provider. Every
refusal must come before any FL access, recorded authorization or dispatch, and must leave nothing open or changed. The
options, fingerprints, charges and accepted-edit protection of a run under its own ID are pinned by ``test_daw_cli.py``.
"""

import json
import shutil
from types import SimpleNamespace

import pytest
from test_coordinator import propose
from test_daw_cli import RUN, crashed, simulated
from test_daw_cli_status import files
from test_deeply_nested_stores import assert_released
from test_hypothesis_runtime import child, make, rewrite, started_in_a_child, suspended

from autonomous_mixing.adapters.fl_studio.journal import SqliteCommandJournal
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal
from autonomous_mixing.core.records.decision_evidence import DecisionEvidenceRejected, DecisionEvidenceVerified
from autonomous_mixing.core.records.results import PortFailure, PortFailureCode
from autonomous_mixing.core.records.run_restart import OperatorRecoveryAuthorization
from autonomous_mixing.drivers import daw_commands
from autonomous_mixing.drivers.cli import main
from autonomous_mixing.drivers.daw_commands import RecoveryRefused
from autonomous_mixing.drivers.daw_runtime import load_config

MISMATCH = "stored run ID does not match the requested run ID"
UNBOUND = "provider decision evidence exists without a provider binding"
COPY = "copied"
PHASES = pytest.mark.parametrize("phase", ["preview", "execution"])


def copy_of(config, name=COPY):
    shutil.copyfile(config.store_path(RUN), config.store_path(name))


def forbid_fl(monkeypatch):
    """Any FL access fails the test: the facts, the opener, the journal itself and the operation."""

    def reached(*args, **kwargs):
        raise AssertionError("a refused recovery reached FL access or an operation")

    monkeypatch.setattr(daw_commands, "open_fl", reached)
    monkeypatch.setattr(daw_commands, "perform", reached)
    monkeypatch.setattr(SqliteCommandJournal, "__init__", reached)


def call(config, phase, run_id, fingerprint="0" * 64, index=0, factory=None):
    if phase == "preview":
        return daw_commands.recover_view(config, run_id)

    def no_transport():
        raise AssertionError("a refused recovery constructed a transport")

    return daw_commands.recover_apply(config, run_id, fingerprint, index, "labelled-operator",
                                      transport_factory=factory or no_transport)  # fmt: skip


def authorizations(config, run_id=RUN):
    store = SqliteRunJournal.open_read_only(config.store_path(run_id))
    try:
        events = store.snapshot().value.events
    finally:
        store.close()
    return [e.payload for e in events if isinstance(e.payload, OperatorRecoveryAuthorization)]


def assert_refused(monkeypatch, config, phase, run_id, reason, **kwargs):
    """Refused for ``reason`` before FL access, with every file byte-identical and nothing left open."""
    before = files(config.path.parent)
    with monkeypatch.context() as guarded:
        forbid_fl(guarded)
        with pytest.raises(RecoveryRefused, match=reason) as held:
            call(config, phase, run_id, **kwargs)
    for path in (*config.run_store_dir.glob("*.sqlite"), config.fl_journal):
        assert_released(path)  # while the error, and so every frame it refers to, is kept alive
    assert held.value is not None
    assert files(config.path.parent) == before


@pytest.fixture
def interrupted(tmp_path):
    """A non-provider run interrupted after its write: a restoration is permitted under its own ID."""
    return load_config(crashed(tmp_path))


# --- copied stores --------------------------------------------------------------------------------------------------------


@PHASES
def test_a_copied_interrupted_store_is_refused(interrupted, monkeypatch, phase):
    copy_of(interrupted)
    assert_refused(monkeypatch, interrupted, phase, COPY, MISMATCH)


def test_an_original_fingerprint_cannot_authorize_recovery_through_the_copy(interrupted, monkeypatch, tmp_path):
    copy_of(interrupted)
    view = daw_commands.recover_view(interrupted, RUN)
    (restore,) = [i for i, o in enumerate(view["options"]) if o["operation"] == "restore"]
    world, factory = simulated(tmp_path)
    fader = world.host.volumes[2]
    before = files(tmp_path)
    with pytest.raises(RecoveryRefused, match=MISMATCH):
        call(interrupted, "execution", COPY, view["fingerprint"], restore, factory)
    assert world.sent == [] and world.host.volumes[2] == fader
    assert authorizations(interrupted, COPY) == authorizations(interrupted) == []
    assert files(tmp_path) == before
    # The refusal consumed nothing: the original keeps its view and its one authorized restoration.
    assert daw_commands.recover_view(interrupted, RUN) == view
    call(interrupted, "execution", RUN, view["fingerprint"], restore, factory)
    assert [m["type"] for m in world.sent if m["type"] != "inspect"] == ["restore_gain"]
    assert len(authorizations(interrupted)) == 1 and authorizations(interrupted, COPY) == []


def test_a_fingerprint_shown_before_the_copy_existed_is_refused_through_it_too(interrupted, monkeypatch):
    view = daw_commands.recover_view(interrupted, RUN)
    copy_of(interrupted)
    for index in range(len(view["options"])):
        assert_refused(monkeypatch, interrupted, "execution", COPY, MISMATCH, fingerprint=view["fingerprint"],
                       index=index)  # fmt: skip


@PHASES
def test_the_identity_is_compared_exactly(interrupted, monkeypatch, phase):
    """A casing variant opens the same file on a case-insensitive file system; it is still not the recorded ID."""
    if not interrupted.store_path(RUN.upper()).exists():
        copy_of(interrupted, RUN.upper())
    assert_refused(monkeypatch, interrupted, phase, RUN.upper(), MISMATCH)


@PHASES
@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_a_copied_suspended_provider_store_is_refused_not_called_resumable(tmp_path, monkeypatch, phase, mode):
    setup, _ = suspended(tmp_path, mode=mode)
    copy_of(setup.config)
    assert_refused(monkeypatch, setup.config, phase, COPY, MISMATCH)
    assert daw_commands.recover_view(setup.config, RUN)["classification"] == "suspended_resumable"


# --- provider evidence without a provider binding --------------------------------------------------------------------------


@PHASES
def test_a_stripped_interrupted_provider_store_is_refused(tmp_path, monkeypatch, phase):
    started_in_a_child(tmp_path)
    crashed_child, _ = child(tmp_path, "continue", crash="after_continuation_started")
    assert crashed_child.returncode == 77, crashed_child.stderr
    config = load_config(tmp_path / "daw-session.json")
    bound = daw_commands.recover_view(config, RUN)  # control: under its binding the options are unchanged
    assert [o["operation"] for o in bound["options"]] == ["restore", "inspect_integrity", "close"]
    rewrite(SimpleNamespace(config=config), lambda binding: None)
    assert_refused(monkeypatch, config, phase, RUN, UNBOUND, fingerprint=bound["fingerprint"])


@PHASES
@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_a_stripped_suspended_store_is_refused_not_called_resumable(tmp_path, monkeypatch, phase, mode):
    setup, _ = suspended(tmp_path, mode=mode)
    rewrite(setup, lambda binding: None)
    assert_refused(monkeypatch, setup.config, phase, RUN, UNBOUND)


@PHASES
@pytest.mark.parametrize("mode", ["screened", "interaction_hypotheses"])
def test_rejected_provider_evidence_alone_requires_the_binding(tmp_path, monkeypatch, phase, mode):
    setup = make(tmp_path, mode=mode, objective=False)
    with setup.create() as runtime:
        runtime.decision_maker = SimpleNamespace(decide=lambda situation, objectives=(): propose(-1.0)(situation, 1))
        report = runtime.start()
    kinds = {type(e.payload) for e in report.trace.events}
    assert DecisionEvidenceRejected in kinds and DecisionEvidenceVerified not in kinds
    assert daw_commands.recover_view(setup.config, RUN)["classification"] == "finished"  # control: bound
    rewrite(setup, lambda binding: None)
    assert_refused(monkeypatch, setup.config, phase, RUN, UNBOUND)


@PHASES
def test_a_copied_and_stripped_store_is_refused_for_its_identity_first(tmp_path, monkeypatch, phase):
    setup, _ = suspended(tmp_path)
    rewrite(setup, lambda binding: None)
    copy_of(setup.config)
    assert_refused(monkeypatch, setup.config, phase, COPY, MISMATCH)


# --- snapshot failures and released resources --------------------------------------------------------------------------------


@PHASES
def test_an_unavailable_snapshot_is_a_refusal_and_not_an_attribute_error(interrupted, monkeypatch, phase):
    failure = PortFailure(PortFailureCode.UNAVAILABLE, "labelled snapshot failure", False)
    with monkeypatch.context() as patched:
        patched.setattr(SqliteRunJournal, "snapshot", lambda self: failure)
        assert_refused(patched, interrupted, phase, RUN, "run store snapshot is unavailable: labelled")


@PHASES
def test_an_unexpected_snapshot_error_releases_the_store(interrupted, monkeypatch, phase):
    def fail(self):
        raise RuntimeError("labelled")

    with monkeypatch.context() as patched:
        patched.setattr(SqliteRunJournal, "snapshot", fail)
        forbid_fl(patched)
        with pytest.raises(RuntimeError, match="labelled") as held:
            call(interrupted, phase, RUN)
    assert_released(interrupted.store_path(RUN))
    assert held.value is not None


@PHASES
@pytest.mark.parametrize("stage", ["restart_facts", "run_view"])
def test_a_failure_after_the_fl_journal_opened_releases_both_databases(interrupted, monkeypatch, phase, stage):
    def fail(*args, **kwargs):
        raise RecoveryRefused("labelled refusal")

    with monkeypatch.context() as patched:
        patched.setattr(daw_commands, stage, fail)
        with pytest.raises(RecoveryRefused, match="labelled") as held:
            call(interrupted, phase, RUN)
    for path in (interrupted.store_path(RUN), interrupted.fl_journal):
        assert_released(path)
    assert held.value is not None


@PHASES
@pytest.mark.parametrize("stage", ["unreadable store", "orphan_view"])
def test_a_refused_orphan_view_releases_the_fl_journal(interrupted, monkeypatch, phase, stage):
    if stage == "unreadable store":
        (interrupted.run_store_dir / "garbage.sqlite").write_bytes(b"not a database")

    def fail(*args, **kwargs):
        raise RecoveryRefused("labelled refusal")

    before = files(interrupted.path.parent)
    with monkeypatch.context() as patched:
        if stage == "orphan_view":
            patched.setattr(daw_commands, "orphan_view", fail)
        with pytest.raises(RecoveryRefused) as held:
            call(interrupted, phase, None)
    assert_released(interrupted.fl_journal)
    assert held.value is not None and files(interrupted.path.parent) == before


def test_status_releases_the_fl_journal_when_its_facts_fail(interrupted, monkeypatch):
    def fail(*args, **kwargs):
        raise RecoveryRefused("labelled refusal")

    with monkeypatch.context() as patched:
        patched.setattr(daw_commands, "restart_facts", fail)
        (row,) = daw_commands.status(interrupted, RUN)
    assert row["classification"] == "unavailable"
    assert_released(interrupted.fl_journal)


# --- the command line ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("as_json", [True, False])
@pytest.mark.parametrize("authorize", [True, False])
def test_the_cli_refuses_a_copy_with_exit_4_and_no_option(interrupted, monkeypatch, capsys, authorize, as_json):
    view = daw_commands.recover_view(interrupted, RUN)
    copy_of(interrupted)
    before = files(interrupted.path.parent)
    forbid_fl(monkeypatch)
    args = ["daw", "recover", "--config", str(interrupted.path), "--run-id", COPY]
    if authorize:
        args += ["--authorize", view["fingerprint"], "--operation", "0", "--operator", "labelled"]
    assert main([*args, *(["--json"] if as_json else [])]) == 4
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == f"refused: {MISMATCH}\n"
    assert files(interrupted.path.parent) == before


def test_the_original_keeps_its_complete_preview_beside_a_copy(interrupted, capsys):
    alone = daw_commands.recover_view(interrupted, RUN)
    copy_of(interrupted)
    args = ["daw", "recover", "--config", str(interrupted.path), "--run-id", RUN, "--json"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == json.loads(json.dumps(alone))
