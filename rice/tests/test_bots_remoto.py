"""Modo remoto: o pedido de permissão de um bot vai ao maestro (no celular), nunca liberado sem os dados exatos."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib.mcp import maestro, remoto  # noqa: E402
from botlib.saidas._emit import emitter  # noqa: E402

ASKER = """\
import importlib.machinery, importlib.util
loader = importlib.machinery.SourceFileLoader("e", {emit!r})
e = importlib.util.module_from_spec(importlib.util.spec_from_loader("e", loader)); loader.exec_module(e)
got = e.request({{"agent": "claude", "session": os.environ["RICE_BOT_JOB"], "bot": os.environ["RICE_BOT"],
                 "event": "permission_request", "tool": "Bash", "summary": "rm x"}}, timeout=20)
print(json.dumps({{"result": "decisão: " + got, "session_id": "S"}}))
"""


class Remote(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.old_env, self.old_cwd = dict(os.environ), os.getcwd()
        os.environ.update({"RICE_BOTS_STATE": str(self.dir / "state"), "RICE_BOTS_COFRE": str(self.dir / "cofre"),
                           "XDG_RUNTIME_DIR": str(self.dir)})
        os.environ.pop("RICE_PERM_SOCK", None)
        (self.dir / "proj").mkdir()
        os.chdir(self.dir / "proj")
        fake = self.dir / "fake.py"
        fake.write_text("#!/usr/bin/env python3\nimport json, os, sys\n"
                        + textwrap.dedent(ASKER.format(emit=str(RICE / "bin" / "rice-island-emit"))))
        fake.chmod(0o755)
        os.environ["RICE_BOTS_FAKE"] = str(fake)

    def tearDown(self):
        maestro.close()
        os.chdir(self.old_cwd)
        os.environ.clear()
        os.environ.update(self.old_env)
        self.tmp.cleanup()

    def desk(self, **kw):
        d = remoto.Desk(str(self.dir / "desk.sock"), **kw)
        self.addCleanup(d.close)
        return d

    def ask_in_thread(self, desk, out):
        event = {"agent": "claude", "session": "j1", "bot": "claudio", "event": "permission_request",
                 "tool": "Bash", "summary": "rm x"}
        t = threading.Thread(target=lambda: out.append(emitter.request(event, timeout=10, path=desk.path)))
        t.start()
        end = time.monotonic() + 3
        while not desk.pending("j1") and time.monotonic() < end:
            time.sleep(0.02)
        return t

    def test_a_bot_request_reaches_the_maestro_and_returns_early(self):
        desk = self.desk()
        self.assertEqual(os.environ["RICE_PERM_SOCK"], desk.path)
        self.assertEqual(os.stat(desk.path).st_mode & 0o777, 0o600)
        tools = maestro.tools(remote=desk)
        start = time.monotonic()
        text, err = tools["dar_tarefa"][1]({"bot": "claudio", "tarefa": "x"})
        self.assertLess(time.monotonic() - start, 1.5)
        [req] = desk.pending(maestro._made[0]["id"])
        self.assertFalse(err)
        self.assertTrue(text.startswith(f"Claudio pede permissão (pedido {req['id']}): Bash — rm x."))
        self.assertRegex(req["id"], r"^[0-9a-f]{6}$")

    def test_a_request_too_long_to_show_is_never_offered(self):
        desk = self.desk()
        event = {"agent": "claude", "session": "j1", "bot": "claudio", "event": "permission_request",
                 "tool": "Bash", "summary": "npm test " + "x" * 2100}
        start = time.monotonic()
        self.assertEqual(emitter.request(event, timeout=10, path=desk.path), "ask")
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual(desk.pending(), [])

    def test_release_only_frees_the_exact_request(self):
        desk = self.desk()
        tools = maestro.tools(remote=desk)
        tools["dar_tarefa"][1]({"bot": "claudio", "tarefa": "x"})
        [req] = desk.pending(maestro._made[0]["id"])
        for wrong in ({"comando": "rm -rf ~"}, {"ferramenta": "Edit"}, {"bot": "eugenio"}, {"pedido": "000000"}):
            args = {"pedido": req["id"], "bot": "claudio", "ferramenta": "Bash", "comando": "rm x", **wrong}
            with self.assertRaises(ValueError):
                tools["liberar_permissao"][1](args)
        self.assertEqual(len(desk.pending(maestro._made[0]["id"])), 1)
        text, err = tools["liberar_permissao"][1]({"pedido": req["id"], "bot": "Claudio", "ferramenta": "Bash", "comando": "rm x"})
        self.assertFalse(err)
        self.assertEqual(tools["aguardar"][1]({}), ("Claudio: decisão: allow", False))

    def test_deny_and_timeout_and_close_all_say_no(self):
        desk = self.desk(timeout=0.5)
        out = []
        self.ask_in_thread(desk, out).join(5)
        self.assertEqual(out, ["deny"])
        desk2 = remoto.Desk(str(self.dir / "desk2.sock"))
        t = self.ask_in_thread(desk2, out)
        desk2.deny(desk2.pending("j1")[0]["id"])
        t.join(5)
        t = self.ask_in_thread(desk2, out)
        desk2.close()
        t.join(5)
        self.assertEqual(out, ["deny", "deny", "deny"])
        self.assertFalse(os.path.exists(desk2.path))

    def test_a_new_task_while_a_request_is_pending_is_refused(self):
        desk = self.desk()
        tools = maestro.tools(remote=desk)
        tools["dar_tarefa"][1]({"bot": "claudio", "tarefa": "x"})
        for name, args in (("dar_tarefa", {"bot": "eugenio", "tarefa": "y"}), ("mandar_mensagem", {"bot": "claudio", "mensagem": "z"})):
            text, err = tools[name][1](args)
            self.assertTrue(err)
            self.assertIn("pede permissão (pedido", text)
        self.assertEqual(sorted(p.name for p in (self.dir / "state" / "jobs" / maestro._made[0]["id"]).glob("*.run")),
                         ["claudio.run"])

    def test_the_remote_tools_exist_only_in_remote_mode(self):
        self.assertNotIn("liberar_permissao", maestro.tools())
        self.assertTrue({"liberar_permissao", "negar_permissao"} <= set(maestro.tools(remote=self.desk())))
        env = {**os.environ, "RICE_REMOTO": "1"}
        p = subprocess.run([sys.executable, str(RICE / "bin" / "rice-bots-mcp")], env=env, text=True, capture_output=True,
                           input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n"
                           + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n", timeout=20)
        init, listing = (json.loads(x) for x in p.stdout.splitlines())
        self.assertTrue(init["result"]["instructions"].endswith(maestro.REMOTE_INSTRUCTIONS))
        self.assertEqual(len(listing["result"]["tools"]), 8)


if __name__ == "__main__":
    unittest.main()
