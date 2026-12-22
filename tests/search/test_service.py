# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The library service and its stdio bridges, as the apps run them: three bridges at once start one service (one
process with the models), the handshake is answered in less than a second, a killed service comes back on the next
call, an idle one exits by itself."""

import json, os, queue, sys, threading, time

import psutil
import pytest

from assistant_x.core import proc
from assistant_x.server import bridge, service


class App:
    """A bridge started as an app starts it: JSON lines on its stdin and stdout."""

    def __init__(self, *args):
        self.p = proc.popen(
            [sys.executable, "-m", "assistant_x.server.bridge", *args],
            stdin=proc.PIPE,
            stdout=proc.PIPE,
            stderr=proc.DEVNULL,
            env=dict(os.environ, PYTHONUTF8="1"),
        )
        self.lines = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.n = 0

    def _read(self):
        for raw in iter(self.p.stdout.readline, b""):
            self.lines.put(json.loads(raw))

    def send(self, msg):
        self.p.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def ask(self, method, params=None, timeout=240):
        self.n += 1
        rid = self.n
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                m = self.lines.get(timeout=1)
            except queue.Empty:
                continue
            if m.get("id") == rid:
                return m
        raise AssertionError(f"no answer to {method} in {timeout} s")

    def hello(self):
        t = time.monotonic()
        init = self.ask(
            "initialize",
            {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
        )
        took = time.monotonic() - t
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return init, took

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=30)
        except Exception:  # noqa: BLE001
            self.p.kill()


@pytest.fixture
def place(mini, tmp_path, monkeypatch):
    """The mini library as the workspace of the service, a machine folder of its own; the service killed after."""
    monkeypatch.setenv("AX_WORKSPACE", mini["root"])
    monkeypatch.setenv("AX_MACHINE_DIR", str(tmp_path / "machine"))
    monkeypatch.setenv("AX_MCP_LOCK_FILE", str(tmp_path / "mcp_server.lock"))
    monkeypatch.setenv("AX_SERVICE_PORT", "0")
    apps = []
    yield apps
    for a in apps:
        a.close()
    info = service.read_info(mini["root"])
    if info:
        try:
            psutil.Process(info["pid"]).kill()
        except psutil.Error:
            pass


def gone(pid, timeout=30):
    """Wait until the process is gone (or a zombie: its parent has not reaped it yet)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if psutil.Process(pid).status() == psutil.STATUS_ZOMBIE:
                return
        except psutil.NoSuchProcess:
            return
        time.sleep(0.2)
    raise AssertionError(f"process {pid} still runs")


def services(since):
    out = []
    for p in psutil.process_iter(["cmdline", "create_time"]):
        try:
            args = p.info["cmdline"] or []
            if (
                args[-2:] == ["-m", "assistant_x.server.service"]
                and p.info["create_time"] >= since - 1
                and p.environ().get("AX_MACHINE_DIR") == os.environ["AX_MACHINE_DIR"]
            ):
                out.append(p.pid)
        except psutil.Error:
            pass
    return out


def test_three_apps_one_service_and_a_killed_one_comes_back(place, mini):
    since = time.time()
    apps = [App(), App("--tools", "reader"), App("--tools", "reader", "--compact")]
    place.extend(apps)
    for a in apps:
        init, took = a.hello()
        assert took < 1.0, f"initialize took {took:.2f} s"
        r = init["result"]
        assert r["serverInfo"]["name"] == "Assistant X" and "library_guide" in r["instructions"]
    names = [{t["name"] for t in a.ask("tools/list")["result"]["tools"]} for a in apps]
    assert (
        len(names[0]) >= 23
        and names[1] == set(bridge.toolsets.READER + bridge.toolsets.EXPORT)
        and names[2] == set(bridge.toolsets.REFERENCE)
    )
    found = [a.ask("tools/call", {"name": "search_library", "arguments": {"query": "обводнённости"}}) for a in apps]
    for f in found:
        assert "[N-00001, PDF" in " ".join(c["text"] for c in f["result"]["content"]), f
    assert "» — [N-00001, PDF" in found[2]["result"]["content"][1]["text"]  # the reference mode: lines to quote
    assert len(services(since)) == 1  # one process with the models for the three apps
    info = service.read_info(mini["root"])
    assert info and info["pid"] == services(since)[0]
    refused = apps[1].ask("tools/call", {"name": "intake_run", "arguments": {}})
    assert refused["error"]["message"] == "Unknown tool: intake_run"  # not in the reader set

    psutil.Process(info["pid"]).kill()  # gone: the next call starts it again
    gone(info["pid"])
    again = apps[0].ask(
        "tools/call", {"name": "read_pages", "arguments": {"code": "N-00001", "start_page": 1, "end_page": 1}}
    )
    assert "result" in again and not again["result"].get("isError"), again
    new = service.read_info(mini["root"])
    assert new and new["pid"] != info["pid"] and len(services(since)) == 1


def test_an_idle_service_exits(place, mini, monkeypatch):
    monkeypatch.setenv("AX_SERVICE_IDLE", "0.05")  # 3 s
    a = App()
    place.append(a)
    a.hello()
    assert a.ask("tools/call", {"name": "library_guide", "arguments": {}})["result"]["content"][0]["text"]
    pid = service.read_info(mini["root"])["pid"]
    gone(pid, timeout=60)
    assert service.read_info(mini["root"]) is None


def test_a_debug_run_logs_every_message(place, mini, monkeypatch):
    """AX_LOG_LEVEL=DEBUG: the bridge writes a line per message beside the service log, the service logs its
    libraries at DEBUG; unset or unknown is WARNING."""
    monkeypatch.setenv("AX_LOG_LEVEL", "nonsense")
    assert service.log_level() == "WARNING"
    monkeypatch.setenv("AX_LOG_LEVEL", "debug")
    assert service.log_level() == "DEBUG"
    a = App("--tools", "reader")
    place.append(a)
    a.hello()
    assert "result" in a.ask("tools/call", {"name": "search_library", "arguments": {"query": "обводнённости"}})
    trace = service.files(mini["root"])["log"].replace("service-", "bridge-")
    end = time.monotonic() + 10
    while time.monotonic() < end and not (
        os.path.exists(trace) and "search_library" in open(trace, encoding="utf-8").read()
    ):
        time.sleep(0.2)
    lines = open(trace, encoding="utf-8").read().splitlines()
    assert any("tools/call search_library" in x and x.endswith("ok") for x in lines), lines


def test_the_bridge_answers_with_its_own_handshake_first():
    """Before the service runs, initialize is answered by the bridge: a known protocol is kept, an unknown one gets
    the default."""
    out = []

    class Out:
        def write(self, data):
            out.append(json.loads(data))

        def flush(self):
            pass

    b = bridge.Bridge(out=Out(), root="no such workspace")
    b.info = lambda: None
    b._warm = lambda: None
    b.initialize({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    b.initialize({"id": 2, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
    assert (
        out[0]["result"]["protocolVersion"] == "2025-03-26"
        and out[1]["result"]["protocolVersion"] == bridge.DEFAULT_PROTOCOL
    )
    assert "library_guide" in out[0]["result"]["instructions"]


def test_the_service_files_are_per_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("AX_MACHINE_DIR", str(tmp_path))
    a, b = service.files(tmp_path / "one"), service.files(tmp_path / "two")
    assert a["info"] != b["info"] and os.path.dirname(a["lock"]) == str(tmp_path)
    assert service.key(tmp_path / "One") == service.key(tmp_path / "one") or os.name != "nt"


def test_trace_contention_is_bounded(tmp_path, monkeypatch):
    from types import SimpleNamespace

    client = bridge.Bridge(root=str(tmp_path))
    client.trace = str(tmp_path / "trace.log")
    msg = {"method": "tools/list", "id": 42}
    with bridge.lock.exclusive(client.trace + ".lock"), monkeypatch.context() as patch:
        ticks = iter([1.0, 1.3])
        patch.setattr(bridge, "time", SimpleNamespace(monotonic=ticks.__next__, strftime=time.strftime))
        client.note(msg, 0, "reconnect")
        assert not os.path.exists(client.trace)
    client.note(msg, 0, "ok")
    assert (tmp_path / "trace.log").read_text(encoding="utf-8").endswith("\tok\n")


@pytest.mark.slow
def test_concurrent_reader_recovery_under_load(place, mini, monkeypatch):
    """Keep six real clients open across three losses of their shared temporary service."""
    from concurrent.futures import ThreadPoolExecutor
    from tests.search.conftest import TEXTS

    since = time.time()
    clients, cycles, reads_per_cycle = 6, 3, 10
    monkeypatch.setenv("AX_LOG_LEVEL", "DEBUG")
    for _ in range(clients):
        place.append(App("--tools", "reader"))
    request = {"name": "read_pages", "arguments": {"code": "N-00001", "start_page": 1, "end_page": 1}}

    def burst(pool, count):
        barrier = threading.Barrier(clients, timeout=30)

        def run(app):
            barrier.wait()
            results = []
            for _ in range(count):
                start = time.monotonic()
                reply = app.ask("tools/call", request)
                elapsed = time.monotonic() - start
                assert "result" in reply and not reply["result"].get("isError"), reply
                content = reply["result"]["content"]
                assert content and content[0]["text"]
                results.append((elapsed, content))
            return results

        return list(pool.map(run, place))

    with ThreadPoolExecutor(max_workers=clients) as pool:
        list(pool.map(lambda app: app.hello(), place))
        initial = burst(pool, 1)
        expected = initial[0][0][1]
        assert TEXTS["N-00001"][0].splitlines()[2][:35] in expected[0]["text"]
        assert all(batch[0][1] == expected for batch in initial)
        for cycle in range(cycles):
            info = service.read_info(mini["root"])
            assert info and info["workspace"] == mini["root"] and services(since) == [info["pid"]]
            process = psutil.Process(info["pid"])
            assert process.environ().get("AX_MACHINE_DIR") == os.environ["AX_MACHINE_DIR"]
            process.kill()
            gone(info["pid"])
            reads = burst(pool, reads_per_cycle)
            after = service.read_info(mini["root"])
            assert after and after["pid"] != info["pid"] and services(since) == [after["pid"]]
            assert all(body == expected for batch in reads for _, body in batch)
            assert all(app.lines.empty() for app in place)
            print(
                "reader recovery",
                json.dumps(
                    dict(
                        cycle=cycle + 1,
                        first=[round(batch[0][0], 3) for batch in reads],
                        requests=sum(len(batch) for batch in reads),
                        max_warm=round(max(elapsed for batch in reads for elapsed, _ in batch[1:]), 3),
                    )
                ),
            )

        # Losing a client process requires the host to reconnect. The surviving readers keep their service.
        place.pop().close()
        place.append(App("--tools", "reader"))
        place[-1].hello()
        assert all(batch[0][1] == expected for batch in burst(pool, 1))
        assert service.read_info(mini["root"])["pid"] == after["pid"]
        trace = service.files(mini["root"])["log"].replace("service-", "bridge-")
        total = clients * (2 + cycles * reads_per_cycle)  # Initial baseline and final client replacement.
        deadline = time.monotonic() + 5
        while True:
            with open(trace, encoding="utf-8") as f:
                lines = [line.split("\t") for line in f if "\ttools/call read_pages\t" in line]
            done = [(fields[1], fields[3]) for fields in lines if fields[-1] == "ok\n"]
            if len(done) >= total or time.monotonic() >= deadline:
                break
            time.sleep(0.05)
        retries = [(fields[1], fields[3]) for fields in lines if fields[-1] == "reconnect\n"]
        assert len(set(done)) == len(done) == total
        assert len(set(retries)) == len(retries) == clients * cycles
        assert set(retries) <= set(done)
