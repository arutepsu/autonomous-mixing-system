"""Child process for the Increment B1 restart tests; not collected by pytest.

Usage: ``python hypothesis_runtime_child.py <directory> start|continue``. Uses the composition API only (no CLI, run file or
operator configuration). External transports are labelled doubles: the simulated FL host persisted in
``<directory>/host.json`` behind the reviewed v2 device script, and scripted provider replies counted in
``<directory>/provider_calls.json``. ``B1_CHILD_CRASH=after_continuation_started`` ends the process right after the
continuation marker is committed. Prints one JSON line; exits 4 on a refusal.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from agent_runtime_support import ProviderTransport, Setup, harness_approval  # noqa: E402
from test_daw_cli_start import simulated  # noqa: E402

from autonomous_mixing.adapters.journal.record_codec import decode, loads  # noqa: E402
from autonomous_mixing.adapters.journal.sqlite_run import SqliteRunJournal  # noqa: E402
from autonomous_mixing.core.records.daw_correction import DawContinuationStarted  # noqa: E402
from autonomous_mixing.core.records.identifiers import RunId  # noqa: E402
from autonomous_mixing.core.records.run_report import RunSuspended  # noqa: E402
from autonomous_mixing.core.records.run_trace import TraceAppended  # noqa: E402
from autonomous_mixing.drivers.agent_runtime import DawAgentRuntime, RuntimeRefusal  # noqa: E402
from autonomous_mixing.drivers.daw_runtime import load_config  # noqa: E402

CRASHED = 77


def counted(directory: Path, provider: ProviderTransport) -> ProviderTransport:
    counter, original = directory / "provider_calls.json", provider.send

    def send(body, *, timeout_seconds):
        calls = json.loads(counter.read_text()) if counter.exists() else 0
        counter.write_text(json.dumps(calls + 1))
        return original(body, timeout_seconds=timeout_seconds)

    provider.send = send
    return provider


def shown(result, runtime) -> dict:
    out = {"binding": type(runtime.request.provider_binding).__name__, "outcome": type(result).__name__}
    if isinstance(result, RunSuspended):
        out["decision_calls"] = result.checkpoint_event.usage.decision_calls
    else:
        out["reason"] = getattr(getattr(result, "final_run", None), "termination_reason", result.__class__).__str__()
        if hasattr(result, "final_run"):
            out["decision_calls"] = result.final_run.usage.decision_calls
            out["sequence"] = result.authoritative.sequence
    return out


def main(directory: Path, command: str) -> int:
    _, factory = simulated(directory)
    if command == "start":
        setup = Setup(directory, approvals=(harness_approval(),), gains=(0.0,), diagnosis_mode="interaction_hypotheses")
        counted(directory, setup.provider)
        setup.fl_factory = factory
        with setup.create() as runtime:
            print(json.dumps(shown(runtime.start(), runtime)))
        return 0
    if os.environ.get("B1_CHILD_CRASH") == "after_continuation_started":
        append = SqliteRunJournal.append

        def crash_after_marker(self, event):  # labelled crash point: no cleanup, no closing, as after a crash
            result = append(self, event)
            if isinstance(event.payload, DawContinuationStarted) and isinstance(result, TraceAppended):
                os._exit(CRASHED)
            return result

        SqliteRunJournal.append = crash_after_marker
    provider = counted(directory, ProviderTransport())
    provider.mode = "objective"
    try:
        runtime = DawAgentRuntime.reopen(
            config=load_config(directory / "daw-session.json"),
            run_id=RunId("run-1"),
            api_key="unit-test-only",
            provider_transport_factory=lambda cfg, key: provider,
            fl_transport_factory=factory,
        )
    except RuntimeRefusal as error:
        print(json.dumps({"refused": str(error)}))
        return 4
    with runtime:
        manifest = decode(loads((directory / "manifest.json").read_text(encoding="utf-8")))
        print(json.dumps(shown(runtime.continue_export(runtime.suspended, manifest), runtime)))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2]))
