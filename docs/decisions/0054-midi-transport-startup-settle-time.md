# ADR-054 — MIDI transport startup settle time (2026-12-02)

- **Status:** Proposed. Implemented tests first and reviewed. No live call, MIDI exchange or write was made for the implementation.
- **Source:** owner approval after the read-only bridge probes (research log, 2026-12-02), with Codex review of the scope, wording and change.
- **Relation:** changes only the WinMM transport of the FL Studio adapter (ADR-030/031). Device script, protocol, timeouts, retry policy and controller behaviour are unchanged. No requirement text or status changes.

## Context

In HT01 trial 005 the inspection immediately before the gate C write timed out, so the run ended without a write. FL Studio's script output logged that inspection with status ok. The device script prints that line only after its reply send returns, so FL Studio received the command and sent the reply; the reply never reached the runtime.

Two read-only probes outside production code then measured this. Each round opened a fresh connection, sent one inspection and listened well past the 5 s timeout:

| Condition | Rounds | Replies lost |
| --- | --- | --- |
| send immediately after the input starts (probe 1, probe 2 run 1) | 25 | 3 |
| wait 0.5 s after the input starts (probe 2 runs 1 and 2) | 55 | 0 |

No late reply, stray message, zero-byte buffer or transport error was recorded in any round. Every reply that arrived came promptly.

Limits of this evidence:

- The rounds ran one after another. Run 2 contained only settle-time rounds, so the two conditions were not randomly interleaved over the whole period.
- The probabilities quoted in the research log (about 0.23 for the first comparison, about 0.001 for 55 clean rounds) assume a fixed loss rate and independent trials. Neither assumption has been checked.
- One machine, one loopMIDI installation, one FL Studio build and one project.

The working hypothesis is a race between opening the input connection and FL Studio's reply, which arrives within milliseconds. This is a hypothesis, not an observed mechanism: nothing inside loopMIDI or Windows was observed, and other causes are not ruled out.

## Decision

1. `WinMMTransport` waits `START_SETTLE_S = 0.5` seconds once per connection. The wait comes after the input has started and before the first send, at the end of construction.
2. The wait sits inside the construction cleanup boundary. An interruption during it, such as `KeyboardInterrupt`, closes both ports and propagates unchanged.
3. Inspection, gain writes and restoration use the same transport, so all of them get the wait. Nothing waits when the ports cannot be opened.
4. The value is a fixed module constant, not a setting, because only 0.5 s was tested.
5. There is no retry, timeout change, device-script change, protocol change or new component.

## Consequences

- **Timing:** every exchange takes about 0.5 s longer. The 5 s reply timeout starts after construction, so the wait does not shorten it. Run elapsed time and its limits include the wait. A run with recovery opens several connections and pays the wait for each one.
- **Cleanup:** an interruption now has a 0.5 s window after both ports are open and before any send. Both ports are closed in that window and the interruption still propagates. No command is sent in that window, so it cannot leave an uncertain write.
- **Lost replies:** they remain possible. The existing timeout, uncertain-outcome handling, reconciliation and recovery are unchanged and still needed.
- **Calibration helper:** `ht01_calibration` uses the same transport, so future calibration runs also wait. Historical calibration evidence is unchanged.
- **Trial 005:** this change does not reopen it. Trial 005 stays preserved and terminal, and its run ID is spent. A further attempt needs a separately authorized read-only check first, then a new run ID and run file.

## Evidence and limits

- **Simulated opening race:** a labelled fake WinMM library in `tests/unit/test_fl_runtime_transport.py` drops a reply sent less than 0.3 s after the input starts. It models the hypothesis above and is not evidence that the hypothesis is true. With the fake library, the reply is lost without the wait and delivered with it.
- **Other tests:** they check the wait's value, its single position in the call order, port cleanup on interruption, no wait on failed opening, and that the exchange timeout starts after the wait. All five new tests failed before the change.
- **Mutants:** four, run in a throwaway copy, were all caught: waiting before the input starts, waiting outside the cleanup boundary, waiting before every send, and a zero wait.
- **Full suite:** 8,258 passed and 4 skipped, in 805 s against 515 s for the previous full run. The reason for the longer time is not established.
- **Not shown:** whether the live bridge loses no replies in production. That needs a separately authorized live check, and even a clean result would not exclude rare losses.
