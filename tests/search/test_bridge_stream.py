# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The bridge passes the events of a tool call to the client as they come: a request of the service inside a call
(MCP elicitation: the user is asked for a yes) reaches the client while the call is open, and the client's answer
reaches the service. A call that timed out after it was sent is not sent again."""

import io, json, queue, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from assistant_x.server import bridge, service


class FakeService:
    """A service on 127.0.0.1: initialize, and a tools/call that asks the client a question before it answers."""

    def __init__(self, hang=False):
        self.answered = threading.Event()
        self.calls = []
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self._json({"pid": 4242, "code": service.code_stamp()})  # a service of this code

            def do_POST(self):
                msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if msg.get("method") == "initialize":
                    return self._json({"jsonrpc": "2.0", "id": msg["id"], "result": {"protocolVersion": "2025-06-18"}})
                if "method" not in msg:  # the client's answer to the question
                    fake.answer = msg
                    fake.answered.set()
                    self.send_response(202)
                    self.end_headers()
                    return
                if msg.get("method") != "tools/call":
                    self.send_response(202)
                    self.end_headers()
                    return
                fake.calls.append(msg)
                if hang:
                    time.sleep(3)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                ask = {"jsonrpc": "2.0", "id": 7, "method": "elicitation/create", "params": {"message": "Remove?"}}
                self.wfile.write(f"data: {json.dumps(ask)}\n\n".encode())
                self.wfile.flush()
                ok = fake.answered.wait(10)
                done = {"jsonrpc": "2.0", "id": msg["id"], "result": {"content": [{"type": "text", "text": f"asked {ok}"}]}}
                self.wfile.write(f"data: {json.dumps(done)}\n\n".encode())
                self.wfile.flush()

            def _json(self, obj):
                body = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.info = {"port": self.http.server_address[1], "pid": 4242}

    def close(self):
        self.http.shutdown()


class Out(io.RawIOBase):
    def __init__(self):
        self.q = queue.Queue()

    def write(self, data):
        self.q.put(json.loads(data))
        return len(data)

    def flush(self):
        pass


@pytest.fixture
def machine(tmp_path, monkeypatch):
    monkeypatch.setenv("AX_MACHINE_DIR", str(tmp_path))
    (tmp_path / "mcp_http_token.txt").write_text("t", encoding="utf-8")


def make(fake):
    out = Out()
    b = bridge.Bridge(out=out, root="no such workspace")
    b.info = lambda: fake.info
    b.start = lambda: (_ for _ in ()).throw(AssertionError("no new service may be started"))
    return b, out


def test_a_question_inside_a_call_reaches_the_client_and_its_answer_the_service(machine):
    fake = FakeService()
    b, out = make(fake)
    try:
        t = threading.Thread(
            target=b.handle,
            args=({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "base_remove", "arguments": {}}},),
            daemon=True,
        )
        t.start()
        ask = out.q.get(timeout=5)  # before the call ends
        assert ask["method"] == "elicitation/create" and ask["id"] == 7
        b.handle({"jsonrpc": "2.0", "id": 7, "result": {"action": "accept", "content": {"confirm": True}}})
        done = out.q.get(timeout=10)
        assert done["id"] == 1 and done["result"]["content"][0]["text"] == "asked True"
        assert fake.answer["result"]["action"] == "accept" and len(fake.calls) == 1
    finally:
        fake.close()


def test_a_call_that_timed_out_is_not_sent_again(machine, monkeypatch):
    fake = FakeService(hang=True)
    monkeypatch.setattr(bridge, "CALL_TIMEOUT", 1)
    b, out = make(fake)
    try:
        b.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "intake_run", "arguments": {}}})
        err = out.q.get(timeout=5)
        assert err["id"] == 1 and "error" in err and "did not answer" in err["error"]["message"]
        assert len(fake.calls) == 1  # once: it may be running in the service
    finally:
        fake.close()


@pytest.mark.parametrize(
    "fault", ["disconnect", "empty", "invalid", "stream", "stray", "truncated", "wrong_id", "partial", "expired"]
)
@pytest.mark.parametrize("action", ["answer_context", "export_references"])
def test_service_disconnect(machine, action, fault):
    requests = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.reply(dict(pid=4242))

        def reply(self, obj, session=None):
            self.send_response(200)
            if session:
                self.send_header("Mcp-Session-Id", session)
            self.end_headers()
            self.wfile.write(json.dumps(obj).encode())

        def do_POST(self):
            msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            method = msg["method"]
            requests.append((method, self.headers.get("Mcp-Session-Id")))
            if method == "initialize":
                return self.reply(dict(id=msg["id"], result=dict(protocolVersion="2025-06-18")), str(len(requests)))
            if method == "notifications/initialized":
                self.send_response(202)
                self.end_headers()
                return
            if len(requests) > 3:
                return self.reply(dict(id=msg["id"], result=dict(content=[])))
            if fault == "disconnect":
                return
            if fault == "wrong_id":
                return self.reply(dict(id=99, result={}))
            self.send_response(404 if fault == "expired" else 200)
            if fault in ("stream", "partial", "stray"):
                self.send_header("Content-Type", "text/event-stream")
            if fault == "truncated":
                self.send_header("Content-Length", "100")
            self.end_headers()
            if fault in ("invalid", "truncated"):
                self.wfile.write(b'{"id":')
            if fault == "stray":
                self.wfile.write(b'data: {"id":99,"result":{}}\n\n')
            if fault == "partial":
                self.wfile.write(b'data: {"method":"notifications/progress"}\n\n')

    with ThreadingHTTPServer(("127.0.0.1", 0), H) as server:
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        out = Out()
        b = bridge.Bridge(toolset="one_reader", out=out)
        b.info = lambda: dict(port=server.server_port, pid=4242)
        b.handle(dict(id=1, method="tools/call", params=dict(name="library", arguments=dict(action=action))))
        if fault == "partial":
            assert out.q.get_nowait()["method"] == "notifications/progress"
        done = out.q.get_nowait()
        replay = fault == "expired" or (action == "answer_context" and fault != "partial")
        assert done["id"] == 1 and ("result" in done) == replay
        assert requests[:3] == [("initialize", None), ("notifications/initialized", "1"), ("tools/call", "1")]
        assert requests[3:] == (
            [("initialize", None), ("notifications/initialized", "4"), ("tools/call", "4")] if replay else []
        )
        assert not b.calls and out.q.empty()
        server.shutdown()


def test_concurrent_failures_share_one_new_session(machine):
    gate = threading.Barrier(2)
    out = Out()
    b = bridge.Bridge(out=out)
    b.upstream = True
    b.healthy = lambda info: True
    init = []

    def post(msg, info=None, sink=None):
        if msg["method"] == "initialize":
            init.append(msg)
            return [dict(id=msg["id"], result=dict(protocolVersion="2025-06-18"))]
        if msg["method"] == "notifications/initialized":
            return []
        if not b.generation:
            gate.wait(5)
            raise bridge.Interrupted()
        return [dict(id=msg["id"], result=dict(content=[]))]

    b.post = post
    threads = [
        threading.Thread(target=b.handle, args=(dict(id=i, method="tools/call", params=dict(name="read_pages")),))
        for i in (1, 2)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(6)
    assert len(init) == 1 and {out.q.get_nowait()["id"] for _ in threads} == {1, 2} and out.q.empty()


def test_second_drop_finishes_with_one_error_and_clears_pending_list(machine):
    out = Out()
    b = bridge.Bridge(out=out)
    attempts = []

    def fail(msg, **kwargs):
        attempts.append(msg)
        raise bridge.Interrupted()

    b.post = fail
    b.ensure = lambda: 0
    b.handle(dict(id=7, method="tools/list"))
    assert len(attempts) == 2 and not b.lists and out.q.get_nowait()["error"]["code"] == -32603 and out.q.empty()
