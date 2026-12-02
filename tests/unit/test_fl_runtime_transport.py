"""WinMM ownership under a fake DLL; never enumerates or opens real devices."""

import ctypes

import pytest

from autonomous_mixing.adapters.fl_studio import transport as native


class Function:
    def __init__(self, callback=lambda *args: 0):
        self.callback = callback

    def __call__(self, *args):
        return self.callback(*args)


class Library:
    def __init__(self):
        self.calls = []
        self.fail = None
        self.done = True
        for name in native._SIGNATURES:
            setattr(self, name, Function(lambda *args, name=name: self.call(name, *args)))

    def call(self, name, *args):
        self.calls.append(name)
        if name == self.fail or (isinstance(self.fail, tuple) and name in self.fail):
            return 1
        if name in ("midiInGetNumDevs", "midiOutGetNumDevs"):
            return 1
        if name == "midiInGetDevCapsW":
            ctypes.cast(args[1], ctypes.POINTER(native.MIDIINCAPSW)).contents.szPname = "Reply"
        if name == "midiOutGetDevCapsW":
            ctypes.cast(args[1], ctypes.POINTER(native.MIDIOUTCAPSW)).contents.szPname = "Cmd"
        if name in ("midiInOpen", "midiOutOpen"):
            ctypes.cast(args[0], ctypes.POINTER(ctypes.c_void_p)).contents.value = 123
        if name == "midiOutLongMsg" and self.done:
            ctypes.cast(args[1], ctypes.POINTER(native.MIDIHDR)).contents.dwFlags |= native.MHDR_DONE
        if name == "midiInPrepareHeader":
            ctypes.cast(args[1], ctypes.POINTER(native.MIDIHDR)).contents.dwFlags |= 2
        if name == "midiInAddBuffer" and not ctypes.cast(args[1], ctypes.POINTER(native.MIDIHDR)).contents.dwFlags & 2:
            return 1
        return 0


@pytest.fixture
def lib(monkeypatch):
    result = Library()
    monkeypatch.setattr(native, "_load_winmm", lambda: result)
    return result


def test_open_send_close_and_pointer_widths(lib):
    transport = native.WinMMTransport("Cmd", "Reply")
    transport.send(b"\xf0\x7d{}\xf7")
    transport.close()
    calls = list(lib.calls)
    transport.close()
    assert lib.calls == calls
    assert lib.midiOutOpen.argtypes[0] == ctypes.POINTER(ctypes.c_void_p)
    assert dict(native.MIDIHDR._fields_)["dwUser"] is ctypes.c_size_t
    assert "midiOutClose" in calls and "midiInClose" in calls


@pytest.mark.parametrize("failure", ["midiInOpen", "midiInPrepareHeader", "midiInAddBuffer", "midiInStart"])
def test_partial_initialization_releases_owned_handles(lib, failure):
    lib.fail = failure
    with pytest.raises(OSError):
        native.WinMMTransport("Cmd", "Reply")
    assert "midiOutClose" in lib.calls


def test_missing_and_duplicate_port_names_are_refused(lib, monkeypatch):
    with pytest.raises(OSError):
        native.WinMMTransport("Absent", "Reply")
    monkeypatch.setattr(native, "_port_names", lambda lib: (["Reply"], ["Cmd", "Cmd"]))
    with pytest.raises(OSError, match="ambiguous"):
        native.WinMMTransport("Cmd", "Reply")


def test_timeout_and_reset_failure_retain_output_buffer(lib, monkeypatch):
    transport = native.WinMMTransport("Cmd", "Reply")
    lib.done = False
    lib.fail = "midiOutReset"
    ticks = iter([0, 3])
    monkeypatch.setattr(native.time, "monotonic", lambda: next(ticks))
    with pytest.raises(OSError):
        transport.send(b"\xf0\x7d{}\xf7")
    assert transport._outgoing is not None
    assert transport in native._quarantined
    lib.fail = None
    transport.close()


def test_cleanup_failure_retains_transport_until_retried(lib):
    transport = native.WinMMTransport("Cmd", "Reply")
    lib.fail = "midiInReset"
    with pytest.raises(OSError):
        transport.close()
    assert transport in native._quarantined
    assert transport._storage
    lib.fail = None
    transport.close()


def test_receive_requeues_a_prepared_buffer_without_losing_native_flags(lib):
    transport = native.WinMMTransport("Cmd", "Reply")
    header = transport._queue[0]
    ctypes.memmove(header.lpData, b"test", 4)
    header.dwBytesRecorded = 4
    header.dwFlags |= native.MHDR_DONE
    try:
        assert transport.receive(0.1) == b"test"
        assert header.dwFlags & 2  # MHDR_PREPARED is retained
    finally:
        transport.close()


def test_failed_construction_reports_failed_cleanup_and_retains_resources(lib):
    lib.fail = ("midiInStart", "midiInReset")
    with pytest.raises(native.TransportCleanupError) as captured:
        native.WinMMTransport("Cmd", "Reply")
    retained = captured.value.transport
    assert retained in native._quarantined and retained._input_open
    lib.fail = None
    retained.close()


# --- startup settle time (empirical mitigation of lost first replies; research log 2026-12-02) ------------------------


class Clock:
    def __init__(self, lib):
        self.t, self.lib, self.sleeps = 0.0, lib, []

    def monotonic(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.lib.calls.append(f"sleep {seconds}")
        self.t += seconds


@pytest.fixture
def clock(lib, monkeypatch):
    result = Clock(lib)
    monkeypatch.setattr(native.time, "monotonic", result.monotonic)
    monkeypatch.setattr(native.time, "sleep", result.sleep)
    return result


class EarlyLoss(Library):
    """Labelled double: a reply sent sooner than `ready` seconds after the input started is dropped, as observed live."""

    def __init__(self, clock_ref, ready=0.3):
        super().__init__()
        self.clock_ref, self.ready, self.started, self.headers = clock_ref, ready, None, []

    def call(self, name, *args):
        result = super().call(name, *args)
        now = self.clock_ref[0].t
        if name == "midiInOpen":
            self.headers = []  # a new connection: never write into a closed connection's freed buffers
        if name == "midiInAddBuffer":
            self.headers.append(ctypes.cast(args[1], ctypes.POINTER(native.MIDIHDR)).contents)
        if name == "midiInStart":
            self.started = now
        if name == "midiOutLongMsg" and now - self.started >= self.ready:
            header = self.headers[0]
            ctypes.memmove(header.lpData, b"\xf0reply\xf7", 7)
            header.dwBytesRecorded = 7
            header.dwFlags |= native.MHDR_DONE
        return result


@pytest.fixture
def early(monkeypatch):
    holder = []
    library = EarlyLoss(holder)
    clock = Clock(library)
    holder.append(clock)
    monkeypatch.setattr(native, "_load_winmm", lambda: library)
    monkeypatch.setattr(native.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(native.time, "sleep", clock.sleep)
    return library


def test_the_settle_time_is_half_a_second():
    assert native.START_SETTLE_S == 0.5


def test_one_wait_per_connection_after_input_starts_and_before_the_first_send(lib, clock):
    transport = native.WinMMTransport("Cmd", "Reply")
    transport.send(b"\xf0\x7d{}\xf7")
    transport.send(b"\xf0\x7d{}\xf7")
    transport.close()
    calls = [c for c in lib.calls if c.startswith(("midiInStart", "sleep 0.5", "midiOutLongMsg"))]
    assert calls == ["midiInStart", "sleep 0.5", "midiOutLongMsg", "midiOutLongMsg"]
    assert clock.sleeps.count(native.START_SETTLE_S) == 1


def test_a_reply_that_comes_too_early_is_lost_without_the_wait_and_received_with_it(early, monkeypatch):
    monkeypatch.setattr(native, "START_SETTLE_S", 0.0)
    transport = native.WinMMTransport("Cmd", "Reply")
    try:
        transport.send(b"\xf0\x7d{}\xf7")
        assert transport.receive(5.0) is None  # lost, as in the live probes without a settle time
    finally:
        transport.close()
    monkeypatch.setattr(native, "START_SETTLE_S", 0.5)
    transport = native.WinMMTransport("Cmd", "Reply")
    try:
        transport.send(b"\xf0\x7d{}\xf7")
        assert transport.receive(5.0) == b"\xf0reply\xf7"
    finally:
        transport.close()


def test_an_interruption_during_the_wait_closes_both_ports_and_propagates(lib, monkeypatch):
    def interrupted(seconds):
        lib.calls.append("sleep")
        raise KeyboardInterrupt

    monkeypatch.setattr(native.time, "sleep", interrupted)
    with pytest.raises(KeyboardInterrupt):
        native.WinMMTransport("Cmd", "Reply")
    assert lib.calls.index("sleep") > lib.calls.index("midiInStart")
    assert "midiInClose" in lib.calls and "midiOutClose" in lib.calls and "midiOutLongMsg" not in lib.calls


def test_no_wait_when_the_ports_cannot_be_opened(lib, clock):
    lib.fail = "midiInStart"
    with pytest.raises(OSError):
        native.WinMMTransport("Cmd", "Reply")
    assert clock.sleeps == []


def test_the_exchange_timeout_starts_after_the_wait(lib, clock):
    """The controller opens the connection before exchange() sets its deadline, so the wait never shortens the timeout."""
    from autonomous_mixing.adapters.fl_studio import protocol
    from autonomous_mixing.adapters.fl_studio.exchange import exchange

    transport = native.WinMMTransport("Cmd", "Reply")
    opened = clock.t
    try:
        result = exchange(protocol.inspect_command("inspect_00000001", "T", 5, "Bass"), transport=transport, timeout_s=5.0,
                          clock=clock.monotonic)  # fmt: skip
    finally:
        transport.close()
    assert opened == native.START_SETTLE_S and result.status == "timeout" and clock.t >= opened + 5.0
