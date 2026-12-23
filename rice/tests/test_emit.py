"""rice-island-emit: agents talk to the island; when in doubt the agent asks on its own."""
import importlib.machinery
import importlib.util
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401

BIN = Path(__file__).resolve().parents[1] / "bin" / "rice-island-emit"
loader = importlib.machinery.SourceFileLoader("rice_island_emit", str(BIN))
spec = importlib.util.spec_from_loader("rice_island_emit", loader)
emitter = importlib.util.module_from_spec(spec)
loader.exec_module(emitter)

EVENT = {"agent": "claude", "session": "s1", "cwd": "/tmp/x", "pid": 1, "event": "permission_request",
         "tool": "Bash", "summary": "git push"}


class FakeIsland:
    """Accepts one connection, records the line, then does what the test says."""

    def __init__(self, reply):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "island.sock")
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(self.path)
        self.server.listen(1)
        self.lines = []
        self.reply = reply
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        conn, _ = self.server.accept()
        with conn:
            data = b""
            while not data.endswith(b"\n"):
                chunk = conn.recv(4096)
                if not chunk:
                    break
                data += chunk
            self.lines.append(json.loads(data))
            self.reply(conn, self.lines[-1])

    def close(self):
        self.server.close()
        self.dir.cleanup()


class Emit(unittest.TestCase):
    def test_text_goes_as_it_is_so_the_line_stays_under_the_islands_limit(self):
        # com \\uXXXX, 1500 letras japonesas passariam de 8192 e a ilha desligaria sem mostrar o pedido
        line = emitter.line({**EVENT, "summary": "漢" * 1500})
        self.assertLess(len(line), 2000)
        self.assertTrue(emitter.fits({**EVENT, "summary": "🎉" * 2000}))
        self.assertFalse(emitter.fits({**EVENT, "cwd": "/" + "x" * 9000}))
        emitter.line({**EVENT, "cwd": "/\udcff"}).encode()  # um nome de pasta que não é UTF-8 não derruba o envio

    def test_request_without_an_island_asks(self):
        self.assertEqual(emitter.request(EVENT, path="/nonexistent/island.sock", timeout=1), "ask")

    def test_request_returns_the_islands_allow(self):
        island = FakeIsland(lambda c, e: c.sendall(json.dumps({"request_id": e["request_id"], "decision": "allow"}).encode() + b"\n"))
        try:
            self.assertEqual(emitter.request(EVENT, path=island.path, timeout=2), "allow")
            sent = island.lines[0]
            self.assertEqual((sent["v"], sent["agent"], sent["event"]), (1, "claude", "permission_request"))
            self.assertTrue(sent["request_id"] and sent["ts"])
        finally:
            island.close()

    def test_malformed_reply_asks(self):
        island = FakeIsland(lambda c, e: c.sendall(b"{not json\n"))
        try:
            self.assertEqual(emitter.request(EVENT, path=island.path, timeout=2), "ask")
        finally:
            island.close()

    def test_reply_for_another_request_or_unknown_decision_asks(self):
        island = FakeIsland(lambda c, e: c.sendall(json.dumps({"request_id": "other", "decision": "allow"}).encode() + b"\n"
                                                    + json.dumps({"request_id": e["request_id"], "decision": "always"}).encode() + b"\n"))
        try:
            self.assertEqual(emitter.request(EVENT, path=island.path, timeout=2), "ask")
        finally:
            island.close()

    def test_island_closing_the_connection_asks(self):
        island = FakeIsland(lambda c, e: None)
        try:
            self.assertEqual(emitter.request(EVENT, path=island.path, timeout=2), "ask")
        finally:
            island.close()

    def test_timeout_asks(self):
        island = FakeIsland(lambda c, e: time.sleep(1.5))
        try:
            started = time.monotonic()
            self.assertEqual(emitter.request(EVENT, path=island.path, timeout=0.5), "ask")
            self.assertLess(time.monotonic() - started, 1.4)
        finally:
            island.close()

    def test_emit_without_an_island_is_silent(self):
        emitter.emit(EVENT, path="/nonexistent/island.sock")

    def test_emit_sends_one_line(self):
        island = FakeIsland(lambda c, e: None)
        try:
            emitter.emit({"agent": "codex", "session": "s2", "event": "prompt"}, path=island.path)
            island.thread.join(2)
            self.assertEqual(island.lines[0]["event"], "prompt")
            self.assertNotIn("request_id", island.lines[0])
        finally:
            island.close()

    def test_default_path_is_in_the_runtime_dir(self):
        os.environ["XDG_RUNTIME_DIR"] = "/run/user/test"
        self.assertEqual(emitter.socket_path(), "/run/user/test/rice-island.sock")


if __name__ == "__main__":
    unittest.main()
