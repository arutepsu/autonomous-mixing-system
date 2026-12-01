"""Deeply nested stored JSON is a store error in every durable reader, and the reader releases its connection.

Found in the B1 reviews (2026-12-01): a parser's ``RecursionError`` is neither a ``ValueError`` nor a store error, so it
escaped, crashed ``daw status`` and could leave a database held. The stores here are disposable copies produced by one
simulated screened run (synthetic files, labelled transports); every damaged row keeps a consistent fingerprint, so the
decoder itself is what is tested. Independent of the hypothesis runtime.
"""

import json
import os
import sqlite3
from pathlib import Path

import pytest
from agent_runtime_support import Setup
from test_daw_cli_status import apply_guards, files

from autonomous_mixing.adapters.fl_studio import journal as fl_journal
from autonomous_mixing.adapters.fl_studio import serialization
from autonomous_mixing.adapters.fl_studio.journal import JournalError, SqliteCommandJournal
from autonomous_mixing.adapters.journal import decision_exchange, sqlite_run
from autonomous_mixing.adapters.journal.decision_exchange import DecisionExchangeStoreError, SqliteDecisionExchangeStore
from autonomous_mixing.adapters.journal.record_codec import decode, loads
from autonomous_mixing.adapters.journal.sqlite_run import RunStoreError, SqliteRunJournal
from autonomous_mixing.core.records.run_report import RunSuspended
from autonomous_mixing.drivers.cli import main

DEEP = '{"a":' * 100000 + "1" + "}" * 100000
LIMIT = 1 << 24


def nested(levels=100000):
    value = 1
    for _ in range(levels):
        value = [value]
    return value


@pytest.fixture
def run(tmp_path):
    setup = Setup(tmp_path)
    with setup.create() as runtime:
        assert isinstance(runtime.start(), RunSuspended)
    return setup


def execute(path, statement, values):
    connection = sqlite3.connect(path)
    try:
        with connection:
            changed = connection.execute(statement, values).rowcount
    finally:
        connection.close()
    assert changed == 1, statement


def first(path, columns, table, order):
    connection = sqlite3.connect(path)
    try:
        return connection.execute(f"SELECT {columns} FROM {table} ORDER BY {order} LIMIT 1").fetchone()
    finally:
        connection.close()


def damage_run_store(path):
    execute(path, "UPDATE events SET record_json = ?, fingerprint = ? WHERE seq = (SELECT MIN(seq) FROM events)",
            (DEEP, sqlite_run._fingerprint(DEEP)))  # fmt: skip


def damage_audit(path):
    execute(path, "UPDATE phases SET record_json = ?, fingerprint = ? WHERE position = (SELECT MIN(position) FROM phases)",
            (DEEP, decision_exchange._fingerprint(DEEP)))  # fmt: skip


def damage_ledger(path):
    kind, entry, subject = first(path, "entry_kind, entry_id, subject_command_id", "ledger", "seq")
    digest = fl_journal._ledger_fingerprint(kind, entry, subject, DEEP)
    execute(path, "UPDATE ledger SET record_json = ?, fingerprint = ? WHERE entry_id = ? AND entry_kind = ?",
            (DEEP, digest, entry, kind))  # fmt: skip


def damage_command(column):
    def damage(path):
        command_id, request, command = first(path, "command_id, request_json, command_json", "commands", "rowid")
        values = {"request_json": request, "command_json": command, "outcome_json": None, column: DEEP}
        digest = fl_journal._fingerprint(values["request_json"], values["command_json"])
        execute(path, f"UPDATE commands SET {column} = ?, fingerprint = ? WHERE command_id = ?",
                (DEEP, digest, command_id))  # fmt: skip

    return damage


FL_DAMAGE = {
    "ledger record": damage_ledger,
    "command request": damage_command("request_json"),
    "wire command": damage_command("command_json"),
    "command outcome": damage_command("outcome_json"),
}


def assert_released(path: Path):
    """Nothing holds the database (the caller keeps the raised error, and so every frame it refers to, alive)."""
    connection = sqlite3.connect(path, timeout=0, isolation_level=None)
    try:
        connection.execute("BEGIN EXCLUSIVE")
        connection.execute("ROLLBACK")
    finally:
        connection.close()
    moved = path.with_name(path.name + ".moved")
    os.replace(path, moved)  # refused by Windows while any handle is open
    os.replace(moved, path)


# --- decoders ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", [DEEP, "[" * 100000 + "]" * 100000, "[" * 100000], ids=["object", "array", "unclosed"])
def test_the_record_codec_and_fl_decoder_report_deep_nesting_as_a_value_error(text):
    for parse in (loads, serialization._loads):
        with pytest.raises(ValueError, match="nested"):
            parse(text)


def test_deep_values_are_a_value_error_where_they_are_rebuilt_or_written():
    for use in (decode, fl_journal._dumps):
        with pytest.raises(ValueError, match="nested"):
            use(nested())


def test_ordinary_nesting_is_still_read():
    text = "[" * 50 + "]" * 50
    assert loads(text) == serialization._loads(text) == json.loads(text)
    assert json.loads(fl_journal._dumps(nested(50))) == nested(50)


# --- stores -----------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("opener", [SqliteRunJournal.open, SqliteRunJournal.open_read_only])
def test_a_run_store_is_refused_and_released(run, opener):
    path = run.config.store_path("run-1")
    damage_run_store(path)
    with pytest.raises(RunStoreError, match="nested") as held:
        opener(path)
    assert_released(path)
    assert held.value is not None


def test_an_audit_store_is_refused_and_released(run):
    path = run.config.run_store_dir / "run-1.runtime" / "decisions.sqlite"
    damage_audit(path)
    with pytest.raises(DecisionExchangeStoreError, match="nested") as held:
        SqliteDecisionExchangeStore.open(path, run_id=run.request_id, max_record_bytes=LIMIT)
    assert_released(path)
    assert held.value is not None


@pytest.mark.parametrize("read_only", [True, False])
@pytest.mark.parametrize("case", sorted(FL_DAMAGE))
def test_an_fl_journal_is_refused_and_released(run, case, read_only):
    path = run.config.fl_journal
    FL_DAMAGE[case](path)
    before = path.read_bytes()
    with pytest.raises(JournalError) as held:
        SqliteCommandJournal(path, session_key=run.config.session_key, read_only=read_only)
    assert_released(path)
    assert held.value is not None and path.read_bytes() == before


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
@pytest.mark.parametrize("read_only", [True, False])
def test_an_unexpected_failure_while_opening_an_fl_journal_also_releases_it(run, monkeypatch, read_only, error):
    path = run.config.fl_journal

    def fail(self):
        raise error("labelled unexpected failure")

    with monkeypatch.context() as patched:
        patched.setattr(SqliteCommandJournal, "_entries", fail)
        with pytest.raises(error, match="labelled") as held:
            SqliteCommandJournal(path, session_key=run.config.session_key, read_only=read_only)
    assert_released(path)
    assert held.value is not None
    SqliteCommandJournal(path, session_key=run.config.session_key).close()


# --- daw status and the read-only recovery view -----------------------------------------------------------------------------


@pytest.mark.parametrize("case", sorted(FL_DAMAGE))
def test_status_shows_fl_facts_as_unavailable_and_releases_every_database(run, monkeypatch, capsys, case):
    FL_DAMAGE[case](run.config.fl_journal)
    before = files(run.root)
    with monkeypatch.context() as guarded:
        apply_guards(guarded)
        assert main(["daw", "status", "--config", str(run.config.path), "--json"]) == 4
        (shown,) = json.loads(capsys.readouterr().out)
        assert main(["daw", "status", "--config", str(run.config.path)]) == 4
        plain = capsys.readouterr().out
    assert shown["run_id"] == "run-1" and shown["fl"]["available"] is False and shown["fl"]["problem"]
    assert shown["recorded_state"]["classification"] != "suspended_resumable"
    assert "run-1: provider_evidence_unavailable" in plain
    assert files(run.root) == before
    for path in (run.config.fl_journal, run.config.store_path("run-1")):
        assert_released(path)


def test_status_lists_a_deeply_nested_run_store_beside_a_readable_one(run, monkeypatch, capsys):
    good = run.config.store_path("run-1")
    deep = good.with_name("deep.sqlite")
    deep.write_bytes(good.read_bytes())
    damage_run_store(deep)
    apply_guards(monkeypatch)
    main(["daw", "status", "--config", str(run.config.path), "--json"])
    shown = {row["run_id"]: row for row in json.loads(capsys.readouterr().out)}
    assert shown["deep"]["classification"] in ("unavailable", "unreadable")
    assert shown["run-1"]["classification"] == "provider_evidence_unavailable"
    assert_released(deep)
