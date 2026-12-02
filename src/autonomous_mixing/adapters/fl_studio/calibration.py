"""Calibration runner and evidence checks for the digest-bound plans (HT01, HT02); never enables a production profile.

The caller owns the transport. A fresh exclusive JSONL log is required; there is
no automatic restart, retry, or uncertain-outcome restoration in this helper.
``run_ht01``, ``evaluate_ht01`` and ``release_evidence`` keep their HT01 meaning; a plan is chosen only by its ID.
"""

import json
import math
import os
import re
import time
from pathlib import Path

from autonomous_mixing.adapters.fl_studio import protocol as p
from autonomous_mixing.adapters.fl_studio.exchange import exchange

_NOT_WRITTEN = {"precondition_failed", "identity_mismatch", "invalid_command", "unsupported", "error"}


def _plan(plan_id):
    plan = p.scoped_plan(plan_id)
    if plan is None:
        raise ValueError(f"unknown calibration plan {plan_id!r}")
    return plan


def _run_id(value):
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9_-]{8,32}", value) is None:
        raise ValueError("run_id must be 8-32 ASCII letters, digits, underscores or hyphens")
    return value


def _header(run_id, plan_id=p.HT01_PLAN_ID):
    plan = _plan(plan_id)
    return {"kind": "plan", "run_id": _run_id(run_id), "plan_digest": plan["digest"], "plan_json": plan["json"]}


def _inspect(run_id, final=False, plan_id=p.HT01_PLAN_ID):
    plan = _plan(plan_id)
    insert = plan["insert"]
    return p.inspect_command(
        run_id + ("-final" if final else "-initial"), plan["title"], insert["index"], insert["name"]
    )


def _probe(run_id, expected, step, plan_id=p.HT01_PLAN_ID):
    return p.scoped_probe_command(plan_id, run_id + "-" + str(step), expected, step)


def _gain(reply):
    if reply is None:
        return None
    observed = reply.get("observed")
    return observed.get("gain") if isinstance(observed, dict) else None


def _replayed(reply):
    """A write reply the device answered from its duplicate history: not evidence of a fresh write."""
    observed = reply.get("observed")
    return not isinstance(observed, dict) or observed.get("replayed") is not False


def _same(a, b):
    """Type-strict equality of JSON values: true is not 1 and 5.0 is not 5."""
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def _identity_ok(reply, plan_id=p.HT01_PLAN_ID):
    plan = _plan(plan_id)
    observed = reply.get("observed", {}) if reply else {}
    return (
        observed.get("project_title") == plan["title"]
        and observed.get("insert") == plan["insert"]
        and observed.get("api") == plan["api"]
        and observed.get("fl_version") == plan["build"]
    )


def run_ht01(transport, *, path: Path, run_id: str, timeout_s: float = 5.0, clock=time.monotonic) -> dict:
    """Run the pinned HT01 plan once (see ``run_calibration``)."""
    return run_calibration(transport, plan=p.HT01_PLAN_ID, path=path, run_id=run_id, timeout_s=timeout_s, clock=clock)


def run_calibration(
    transport, *, plan: str, path: Path, run_id: str, timeout_s: float = 5.0, clock=time.monotonic
) -> dict:
    """Run one pinned plan once. Unknown outcomes stop without any further write.

    The log is exclusive and each line is flushed/fsynced before proceeding.
    Existing logs are never resumed or overwritten. Transport cleanup is the caller's responsibility.
    """
    header = _header(run_id, plan)
    start, sequence = _plan(plan)["start"], _plan(plan)["sequence"]
    if (
        isinstance(timeout_s, bool)
        or not isinstance(timeout_s, (int, float))
        or not math.isfinite(timeout_s)
        or timeout_s <= 0
    ):
        raise ValueError("timeout_s must be finite and positive")
    with Path(path).open("x", encoding="utf-8", newline="\n") as log:

        def record(row):
            log.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            log.flush()
            os.fsync(log.fileno())

        def send(command):
            if command["type"] == "probe_gain":
                record({"kind": "pending", "command": command})
            try:
                result = exchange(command, transport=transport, timeout_s=timeout_s, clock=clock)
            except Exception as error:
                record(
                    {
                        "kind": "exchange",
                        "command": command,
                        "status": "unknown",
                        "reply": None,
                        "diagnostics": [type(error).__name__],
                    }
                )
                if isinstance(error, OSError):
                    return None
                raise
            reply = json.loads(result.reply_json) if result.reply_json else None
            record(
                {
                    "kind": "exchange",
                    "command": command,
                    "status": result.status,
                    "reply": reply,
                    "diagnostics": list(result.diagnostics),
                }
            )
            return reply if result.status == "replied" else None

        def finish(result):
            record({"kind": "result", "result": result})
            return result

        record(header)
        initial = send(_inspect(run_id, plan_id=plan))
        if initial is None or initial["status"] != "ok" or not _identity_ok(initial, plan) or _gain(initial) != start:
            return finish({"status": "stopped", "reason": "initial_inspect", "restored_exact": False})
        current, applied, refused = dict(_gain(initial)), 0, False
        for step in range(len(sequence)):
            reply = send(_probe(run_id, current, step, plan))
            if reply is None or reply["status"] == "uncertain":
                return finish({"status": "stopped", "reason": "unknown_outcome", "restored_exact": False})
            if _replayed(reply):
                return finish({"status": "stopped", "reason": "replayed_reply", "restored_exact": False})
            if reply["status"] != "applied":
                refused = reply["status"] in _NOT_WRITTEN
                break
            current = dict(reply["observed"]["after"])
            applied += 1
        if applied:
            restore = send(_probe(run_id, current, p.RESTORE_STEP, plan))
            if restore is not None and restore["status"] != "uncertain" and _replayed(restore):
                return finish({"status": "stopped", "reason": "replayed_reply", "restored_exact": False})
            if restore is None or restore["status"] != "applied":
                return finish({"status": "stopped", "reason": "restore_not_confirmed", "restored_exact": False})
        final = send(_inspect(run_id, final=True, plan_id=plan))
        exact = bool(final and final["status"] == "ok" and _identity_ok(final, plan) and _gain(final) == start)
        return finish(
            {
                "status": "completed" if exact and not refused and applied == len(sequence) else "stopped",
                "reason": None if exact and not refused else "refused_or_restore_mismatch",
                "restored_exact": exact,
            }
        )


_COMPLETED = {"status": "completed", "reason": None, "restored_exact": True}
_PRE_WRITE_STOP = {"status": "stopped", "reason": "initial_inspect", "restored_exact": False}


def release_evidence(records, run_id, result, *, plan: str = p.HT01_PLAN_ID) -> bool:
    """Whether this run's own log, read back, permits releasing the restart guard (conservative).

    Only two shapes qualify, each bound to ``run_id``, to ``plan`` and to the runner's in-memory ``result``: a complete
    run whose evidence validates (curve accepted or rejected), or a stop at the initial inspect, whose log is exactly
    the header, that one inspect exchange and the matching decision. Anything else, damaged or shortened, keeps the
    guard.
    """
    try:
        rows = list(records)
        if not rows or not _same(rows[0], _header(run_id, plan)):
            return False
        if _same(result, _COMPLETED):
            verdict = evaluate_ht01(rows) if plan == p.HT01_PLAN_ID else _evaluate(rows, plan)
            return verdict["verdict"] in ("H_accepted", "H_rejected")
        if not _same(result, _PRE_WRITE_STOP) or len(rows) != 3:
            return False
        return _initial_inspect_stopped(rows[1], _inspect(run_id, plan_id=plan), plan) and _same(
            rows[2], {"kind": "result", "result": _PRE_WRITE_STOP}
        )
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return False


def _initial_inspect_stopped(row, command, plan_id=p.HT01_PLAN_ID) -> bool:
    """The one initial-inspect exchange, in a shape the runner can write, and one that justifies its stop.

    No reply (timeout, rejected reply, or a recorded transport error) carries ``reply: null``. A reply must be this
    command's, structurally valid and consistent with it, and must itself fail the start check (not ok, other scope or
    build, or a reading other than the exact start); an exact-start ok reply contradicts the stop.
    """
    if (
        not isinstance(row, dict)
        or set(row) != {"kind", "command", "status", "reply", "diagnostics"}
        or row["kind"] != "exchange"
        or not _same(row["command"], command)
        or not isinstance(row["diagnostics"], list)
        or not all(isinstance(d, str) for d in row["diagnostics"])
    ):
        return False
    status, reply = row["status"], row["reply"]
    if status in ("timeout", "invalid_reply", "unknown"):
        return reply is None
    if status != "replied" or not isinstance(reply, dict) or reply.get("id") != command["id"]:
        return False
    p.validate_reply(reply)
    if p.reply_consistency(command, reply):
        return False
    start = _plan(plan_id)["start"]
    return reply["status"] != "ok" or not _identity_ok(reply, plan_id) or not _same(_gain(reply), start)


def evaluate_ht01(records) -> dict:
    """Validate an HT01 log (see ``_evaluate``); any other plan's log is invalid here."""
    return _evaluate(records, p.HT01_PLAN_ID)


def evaluate_calibration(records) -> dict:
    """Evaluate a log under the plan its header names by digest; an unknown or inconsistent header is invalid."""
    rows = list(records)
    digest = rows[0].get("plan_digest") if rows and isinstance(rows[0], dict) else None
    plan_id = next((key for key, plan in p.SCOPED_PLANS.items() if plan["digest"] == digest), None)
    if plan_id is None:
        return {"verdict": "invalid_records", "problems": ["unknown plan digest"], "plan": None}
    return {**_evaluate(rows, plan_id), "plan": plan_id}


def _evaluate(records, plan_id) -> dict:
    """Validate the complete command/pending/reply chain before assessing H.

    Rejects all duplicate records, including replays: this one-shot runner never
    retries. A truncated valid prefix is incomplete, never accepted. No fallback.
    """
    plan = _plan(plan_id)
    problems = []
    primary = {}
    errors = []
    rows = iter(records)
    try:
        header = next(rows)
        run_id = header["run_id"]
        if not _same(header, _header(run_id, plan_id)):
            raise ValueError("plan header mismatch")
        expected = dict(plan["start"])
        commands = [
            _inspect(run_id, plan_id=plan_id),
            *range(len(plan["sequence"])),
            p.RESTORE_STEP,
            _inspect(run_id, True, plan_id),
        ]
        for entry in commands:
            write = isinstance(entry, (int, str))
            command = _probe(run_id, expected, entry, plan_id) if write else entry
            if write:
                pending = next(rows)
                if not _same(pending, {"kind": "pending", "command": command}):
                    raise ValueError("pending command/order/chain mismatch")
            row = next(rows)
            if (
                set(row) != {"kind", "command", "status", "reply", "diagnostics"}
                or row["kind"] != "exchange"
                or not _same(row["command"], command)
            ):
                raise ValueError("exchange command/order mismatch")
            p.validate_command(row["command"])
            if not isinstance(row["diagnostics"], list) or not all(isinstance(d, str) for d in row["diagnostics"]):
                raise ValueError("diagnostics must be a list of strings")
            if row["status"] != "replied":
                raise ValueError("exchange has no accepted reply")
            if not isinstance(row["reply"], dict) or row["reply"].get("id") != command["id"]:
                raise ValueError("reply object or command ID mismatch")
            reply = p.validate_reply(row["reply"])
            if p.reply_consistency(command, reply) or not _identity_ok(reply, plan_id):
                raise ValueError("reply inconsistent with command/scope/build")
            if reply["status"] != ("applied" if write else "ok"):
                raise ValueError("required successful reply missing")
            if not write:
                if not _same(_gain(reply), plan["start"]):
                    raise ValueError("initial/final reading is not exact")
                continue
            observed = reply["observed"]
            if not _same(observed["before"], expected) or observed["replayed"] is not False:
                raise ValueError("before chain or replay mismatch")
            after = observed["after"]
            if abs(after["normalized"] - command["target_normalized"]) > 0.000001:
                raise ValueError("stored position missed")
            if entry == p.RESTORE_STEP:
                if not _same(after, plan["start"]):
                    raise ValueError("restoration not exact")
            elif entry % 4 in (1, 3):
                point = plan["sequence"][entry]
                errors.append(abs(p.h_db(after["normalized"]) - after["db"]))
                primary.setdefault(point, []).append(after["db"])
            expected = dict(after)
        terminal = next(rows)
        if not _same(
            terminal, {"kind": "result", "result": {"status": "completed", "reason": None, "restored_exact": True}}
        ):
            raise ValueError("completion decision missing or contradictory")
        if next(rows, None) is not None:
            raise ValueError("extra records")
    except StopIteration:
        return {"verdict": "incomplete", "problems": ["truncated record stream"]}
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        problems.append(str(error))
    if problems:
        return {"verdict": "invalid_records", "problems": problems}
    repeat = max(abs(values[0] - values[1]) for values in primary.values())
    worst = max(errors)
    return {
        "verdict": "H_accepted" if worst <= 0.01 and repeat <= 0.000001 else "H_rejected",
        "problems": [],
        "max_error_db": worst,
        "max_repeat_difference_db": repeat,
        "range": list(plan["range"]),
        "restored_exact": True,
    }
