"""O fluxo: um passo de um bot (com motivo claro quando falha) e a cadeia com a fila da ilha."""
import importlib.util
import json
import os
import signal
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
from botlib.equipe import find_bot, load_team  # noqa: E402
from botlib.fluxo import cadeia, passo  # noqa: E402
from botlib.trabalho import fila, jobs  # noqa: E402
from botlib.trabalho.trava import dir_lock  # noqa: E402

_spec = importlib.util.spec_from_file_location("saidas_t", RICE / "tests" / "test_bots_saidas.py")
_saidas = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_saidas)
Island = _saidas.Island

CLAUDIO = find_bot(load_team(), "claudio")


class Flow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.env = dict(os.environ)
        os.environ["RICE_VOZ"] = str(self.dir / "sem-voz.onnx")  # um teste nunca fala nas caixas de som
        os.environ["RICE_BOTS_ESTILO"] = "0"  # o texto chega ao bot falso como foi escrito
        os.environ.update({"RICE_BOTS_STATE": str(self.dir / "state"), "RICE_BOTS_COFRE": str(self.dir / "cofre"),
                           "XDG_RUNTIME_DIR": str(self.dir)})
        os.environ.pop("RICE_PERM_SOCK", None)
        self.cwd = self.dir / "proj"
        self.cwd.mkdir()
        self.job = jobs.new_job(self.cwd)
        self.island = Island(str(self.dir / "rice-island.sock"))
        self.addCleanup(self.island.close)
        self.island.server.listen(64)  # fila cheia faz o emissor descartar o evento calado

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env)
        self.tmp.cleanup()

    def fake(self, body):
        path = self.dir / f"fake-{time.monotonic_ns()}.py"
        path.write_text("#!/usr/bin/env python3\nimport json, os, sys, time, subprocess\n" + textwrap.dedent(body))
        path.chmod(0o755)
        os.environ["RICE_BOTS_FAKE"] = str(path)
        return path

    def states(self):
        return [e["state"] for e in self.island.lines if e.get("event") == "bot_state"]

    def test_a_good_step_answers_and_keeps_the_session(self):
        self.fake('print(json.dumps({"result": "feito: " + sys.argv[-1], "session_id": "S1"}))\n')
        r = passo.run_step(CLAUDIO, self.job, "escreva x", "give")
        self.assertEqual(r, passo.StepResult(True, "feito: escreva x", ""))
        self.assertEqual(jobs.load_job(self.job["id"])["sessions"]["claudio"], "S1")
        self.island.wait(3)
        self.assertEqual(self.states()[0], "thinking")
        self.assertEqual(self.states()[-1], "happy")

    def test_the_agent_gets_its_environment(self):
        self.fake('print(json.dumps({"result": os.environ["RICE_BOT"] + " " + os.environ["RICE_BOT_JOB"] + " " '
                  '+ os.environ["RICE_BOT_DECISIONS"] + " " + os.environ["RICE_BOT_RUNNER"] + " " + os.getcwd() + " " + str(sys.stdin.read() == "")}))\n')
        r = passo.run_step(CLAUDIO, self.job, "x", "give")
        bot, job, decisions, runner, cwd, empty_stdin = r.text.split(" ")
        self.assertEqual(runner, str(os.getpid()))
        self.assertEqual((bot, job, cwd, empty_stdin), ("claudio", self.job["id"], str(self.cwd.resolve()), "True"))
        self.assertRegex(decisions, rf"/jobs/{self.job['id']}/claudio-\d+\.decisions\.jsonl$")

    def test_a_failing_bot_stops_with_a_clear_reason(self):
        self.fake("sys.exit(3)\n")
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give"), passo.StepResult(False, "", "saiu com erro (código 3)"))
        self.fake('print("error: unexpected argument -C", file=sys.stderr); sys.exit(2)\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give"),
                         passo.StepResult(False, "", "saiu com erro (código 2): error: unexpected argument -C"))
        self.fake('print(json.dumps({"result": "You hit your 5-hour limit"})); sys.exit(1)\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give"),
                         passo.StepResult(False, "You hit your 5-hour limit",
                                          "saiu com erro (código 1): You hit your 5-hour limit"))
        self.fake("print('')\n")
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give").reason, "resposta vazia")
        self.fake("print('Waiting for authentication (timeout 60s)...'); sys.exit(1)\n")
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give").reason,
                         "precisa entrar de novo: rode o login do claude num terminal")
        self.island.wait(15)  # cinco passos, três linhas cada: com menos, pode parar no "thinking" de um passo
        self.assertEqual(self.states()[-1], "blocked")

    def test_a_denied_permission_fails_the_step(self):
        self.fake('open(os.environ["RICE_BOT_DECISIONS"], "a").write(json.dumps({"decision": "deny", "tool": "Bash", "summary": "rm x"}) + "\\n")\n'
                  'print(json.dumps({"result": "tentei", "session_id": "S"}))\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give"),
                         passo.StepResult(False, "tentei", "permissão negada: Bash rm x"))
        self.fake('open(os.environ["RICE_BOT_DECISIONS"], "a").write(json.dumps({"decision": "ask", "tool": "Bash", "summary": "rm x"}) + "\\n")\n'
                  'print(json.dumps({"result": "tentei", "session_id": "S"}))\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give").reason, "ninguém respondeu o pedido de permissão")
        self.fake('print(json.dumps({"result": "não deu", "session_id": "S", "permission_denials": [{"tool_name": "Bash"}]}))\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give").reason, "permissão negada: Bash")

    def test_a_request_too_long_for_the_island_says_so_and_a_long_one_stays_one_line(self):
        for decision, summary, reason in (
                ("ask", "/w/a.py\ncontent: " + "x" * 3000, "pedido de permissão longo demais para mostrar na ilha: Write /w/a.py"),
                ("deny", "/w/a.py\ncontent: segredo", "permissão negada: Write /w/a.py")):
            row = json.dumps({"decision": decision, "tool": "Write", "summary": summary})
            self.fake(f'open(os.environ["RICE_BOT_DECISIONS"], "a").write({row!r} + "\\n")\n'
                      'print(json.dumps({"result": "tentei", "session_id": "S"}))\n')
            self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give").reason, reason)

    def test_a_request_that_was_never_shown_is_not_told_as_unanswered(self):
        row = json.dumps({"decision": "ask", "tool": "mcp__x", "summary": "a: b", "too_long": True})
        self.fake(f'open(os.environ["RICE_BOT_DECISIONS"], "a").write({row!r} + "\\n")\nprint(json.dumps({{"result": "x"}}))\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give").reason,
                         "pedido de permissão longo demais para mostrar na ilha: mcp__x a: b")

    def test_a_typed_workdir_goes_through_the_same_check_as_any_folder(self):
        ran = self.dir / "rodou"
        self.fake(f'open({str(ran)!r}, "w").close()\nprint(json.dumps({{"result": os.getcwd(), "session_id": "S"}}))\n')
        perfil, state = self.dir / "config" / "rice", self.dir / "state"
        perfil.mkdir(parents=True)
        os.environ["RICE_PERFIL"] = str(perfil)
        for bad in (perfil, perfil.parent, state / "jobs", self.dir):
            r = passo.run_step({**CLAUDIO, "workdir": str(bad)}, self.job, "x", "say", source="ilha")
            self.assertFalse(r.ok)
            self.assertIn(f"não trabalho em {bad}", r.reason)
            self.assertFalse(ran.exists())
        note = (self.dir / "cofre" / jobs.load_job(self.job["id"])["note"]).read_text()
        self.assertIn(f"não trabalho em {perfil}", note)  # o motivo aparece no chat
        os.environ.pop("RICE_BOTS_COFRE")  # sem cofre, "@cofre" é a pasta de notas dentro do estado
        (self.dir / "outra").mkdir()
        for good in (state / "notas", self.dir / "outra"):
            r = passo.run_step({**CLAUDIO, "workdir": str(good)}, jobs.new_job(self.cwd), "x", "give")
            self.assertEqual((r.ok, r.text), (True, str(good.resolve())), r.reason)

    def test_a_new_conversation_answers_in_the_language_of_the_message(self):
        self.assertIn("em linguagem simples, no idioma da mensagem", passo.STYLE)
        self.assertNotIn("português", passo.STYLE)

    def test_a_step_past_its_time_is_killed_with_its_children(self):
        pidfile = self.dir / "neto.pid"
        self.fake(f'p = subprocess.Popen(["sleep", "60"]); open("{pidfile}", "w").write(str(p.pid)); time.sleep(60)\n')
        start = time.monotonic()
        r = passo.run_step(CLAUDIO, self.job, "x", "give", timeout=1)
        self.assertFalse(r.ok)
        self.assertEqual(r.reason, "tempo esgotado (1 s)")
        self.assertLess(time.monotonic() - start, 8)
        self.assertTrue(gone(int(pidfile.read_text())))

    def test_stopping_the_step_kills_the_agent_and_frees_the_lock(self):
        # SIGHUP: o terminal do `rice-bot give` fechou
        for sig in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(sig=sig.name):
                pidfile = self.dir / f"agente-{sig.name}.pid"
                self.fake(f'open("{pidfile}", "w").write(str(os.getpid())); time.sleep(60)\n')
                code = (f"import sys; sys.path.insert(0, {str(RICE)!r})\n"
                        "from botlib.fluxo import cadeia; from botlib.trabalho import jobs\n"
                        f"cadeia.give('claudio', jobs.load_job({self.job['id']!r}), 'x')\n")
                proc = subprocess.Popen([sys.executable, "-c", code], env=os.environ.copy())
                wait_for(pidfile.exists, 10)
                time.sleep(0.3)
                proc.send_signal(sig)
                proc.wait(timeout=10)
                self.assertTrue(gone(int(pidfile.read_text())))
                start = time.monotonic()
                with dir_lock(self.cwd):
                    self.assertLess(time.monotonic() - start, 1)
                self.island.wait(2)
                self.assertEqual(self.states()[-1], "idle")

    def test_a_bot_never_inherits_the_maestro_flags(self):
        # senão o hook do Claude e o notify do Codex fazem o bot falar com a voz do maestro
        os.environ.update({"RICE_MAESTRO": "1", "RICE_REMOTO": "1"})
        self.fake('print(json.dumps({"result": os.environ.get("RICE_MAESTRO", "-") + os.environ.get("RICE_REMOTO", "-"), '
                  '"session_id": "S"}))\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give").text, "--")

    def test_a_reply_that_talks_about_login_is_still_a_reply(self):
        self.fake('print(json.dumps({"result": "a rota devolve 401 Authentication required", "session_id": "S"}))\n')
        self.assertEqual(passo.run_step(CLAUDIO, self.job, "x", "give"),
                         passo.StepResult(True, "a rota devolve 401 Authentication required", ""))

    def test_with_no_job_open_the_island_opens_one_in_the_bots_own_folder(self):
        self.fake('print(json.dumps({"result": "ok " + sys.argv[-1], "session_id": "S"}))\n')
        jobs.close_job(self.job["id"])
        os.environ["RICE_BOTS_PASTA"] = str(self.dir / "bots")
        self.assertEqual(cadeia.from_island("claudio", "sozinho"), "ok sozinho")
        self.assertEqual(jobs.latest_open_job()["cwd"], str((self.dir / "bots").resolve()))

    def test_a_lowered_profile_lasts_the_whole_conversation(self):
        self.fake('print(json.dumps({"result": " ".join(sys.argv), "session_id": "S"}))\n')
        cadeia.give("claudio", self.job, "revise", profile="ler")
        said = cadeia.say("claudio", jobs.load_job(self.job["id"]), "e agora?")[0].result.text
        self.assertNotIn("acceptEdits", said)
        self.assertNotIn("Bash(", said)
        again = cadeia.give("claudio", jobs.load_job(self.job["id"]), "edite")[0].result.text
        self.assertIn("--permission-mode", again)

    def test_the_owner_on_the_island_gets_the_bot_at_full_profile(self):
        self.fake('print(json.dumps({"result": " ".join(sys.argv), "session_id": "S"}))\n')
        cadeia.give("claudio", self.job, "revise", profile="ler")
        said = passo.run_step(CLAUDIO, jobs.load_job(self.job["id"]), "faz aí", "say", source="ilha").text
        self.assertIn("--permission-mode", said)

    def test_a_choice_on_the_island_goes_to_that_message_only(self):
        self.fake('print(json.dumps({"result": " ".join(sys.argv), "session_id": "S"}))\n')
        choice = {"model": "opus", "effort": "max", "profile": "ler"}
        said = passo.run_step(CLAUDIO, self.job, "pense", "say", source="ilha", choice=choice).text
        self.assertIn("--model opus", said)
        self.assertIn("--effort max", said)
        self.assertIn("--permission-mode plan", said)
        again = passo.run_step(CLAUDIO, jobs.load_job(self.job["id"]), "e agora", "say", source="ilha").text
        self.assertNotIn("--effort", again)
        self.assertNotIn("plan", again)

    def test_attached_files_go_with_the_message_and_into_the_note(self):
        self.fake('print(json.dumps({"result": sys.argv[-1], "session_id": "S"}))\n')
        photo = self.dir / "foto.png"
        photo.write_bytes(b"png")
        os.environ["RICE_BOTS_PASTA"] = str(self.dir / "ilha")
        jobs.close_job(self.job["id"])
        said = cadeia.from_island("claudio", "o que tem aqui?", {"files": [str(photo)]})
        self.assertTrue(said.startswith("o que tem aqui?"), said)
        self.assertIn("📎 " + str(photo), said)
        job = jobs.latest_open_job()
        note = (self.dir / "cofre" / job["note"]).read_text()
        self.assertIn("📎 " + str(photo), note)

    def test_a_file_that_is_not_there_is_refused_before_anything_runs(self):
        self.fake('print(json.dumps({"result": "nunca", "session_id": "S"}))\n')
        with self.assertRaises(passo.TeamError):
            cadeia.from_island("claudio", "veja", {"files": [str(self.dir / "sumiu.png")]})

    def test_esc_on_the_island_stops_the_bot_and_the_note_says_so(self):
        self.fake("time.sleep(30)\n")
        os.environ["RICE_BOTS_PASTA"] = str(self.dir / "ilha")
        jobs.close_job(self.job["id"])
        run = subprocess.Popen([sys.executable, str(RICE / "bin" / "rice-bot"), "say", "claudio", "--from-island",
                                "--", "demore"], cwd=self.cwd, env=dict(os.environ), stdout=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 10
        while "thinking" not in self.states() and time.monotonic() < deadline:
            self.island.wait(0.2)
        run.send_signal(signal.SIGTERM)
        run.wait(10)
        job = jobs.latest_open_job()
        note = (self.dir / "cofre" / job["note"]).read_text()
        self.assertIn("interrompido por você", note)
        self.island.wait(1)
        self.assertEqual(self.states()[-1], "idle")

    def test_the_way_to_answer_goes_once_at_the_start_of_a_conversation(self):
        self.fake('print(json.dumps({"result": sys.argv[-1], "session_id": "S"}))\n')
        os.environ["RICE_BOTS_ESTILO"] = "1"
        first = passo.run_step(CLAUDIO, self.job, "o que é um commit?", "say", source="ilha").text
        self.assertTrue(first.endswith("o que é um commit?"))
        self.assertIn(passo.STYLE, first)
        again = passo.run_step(CLAUDIO, jobs.load_job(self.job["id"]), "e um push?", "say", source="ilha").text
        self.assertEqual(again, "e um push?")

    def test_a_new_conversation_forgets_the_old_session(self):
        self.fake('print(json.dumps({"result": sys.argv[-1], "session_id": "S"}))\n')
        os.environ["RICE_BOTS_ESTILO"] = "1"
        passo.run_step(CLAUDIO, self.job, "oi", "say", source="ilha")
        self.assertIn("claudio", jobs.load_job(self.job["id"])["sessions"])
        jobs.forget_session(self.job["id"], "claudio")
        self.assertNotIn("claudio", jobs.load_job(self.job["id"])["sessions"])
        again = passo.run_step(CLAUDIO, jobs.load_job(self.job["id"]), "de novo", "say", source="ilha").text
        self.assertIn(passo.STYLE, again)

    def test_the_previous_conversation_comes_back_after_a_new_one(self):
        job = jobs.save_job({**self.job, "sessions": {"claudio": "S1"}})
        jobs.forget_session(job["id"], "claudio")
        self.assertEqual(jobs.load_job(job["id"])["guardadas"], {"claudio": ["S1"]})
        jobs.save_job({**jobs.load_job(job["id"]), "sessions": {"claudio": "S2"}})
        self.assertEqual(jobs.back_session(job["id"], "claudio"), "S1")
        back = jobs.load_job(job["id"])
        self.assertEqual(back["sessions"]["claudio"], "S1")
        self.assertEqual(back["guardadas"]["claudio"], [])
        self.assertEqual(jobs.back_session(job["id"], "claudio"), "")

    def test_a_step_that_failed_before_the_agent_spoke_leaves_no_session(self):
        self.fake("sys.exit(2)\n")
        cadeia.give("claudio", self.job, "x")
        self.assertNotIn("claudio", jobs.load_job(self.job["id"])["sessions"])

    def test_the_note_is_on_disk_before_the_agent_starts(self):
        self.fake("""
            job = json.load(open(os.path.join(os.environ["RICE_BOTS_STATE"], "jobs", os.environ["RICE_BOT_JOB"], "job.json")))
            print(json.dumps({"result": "nota: " + job["note"], "session_id": "S"}))
        """)
        text = passo.run_step(CLAUDIO, self.job, "x", "give").text
        self.assertTrue(text.startswith("nota: ") and len(text) > len("nota: "), text)

    def test_a_bot_with_its_own_folder_or_a_maestro_never_starts_in_a_copy(self):
        from botlib.fluxo import paralelo
        from botlib.equipe import TeamError
        with self.assertRaisesRegex(jobs.JobError, "pasta própria"):
            paralelo.start("caixa", self.job, "x", worktree=True)
        with self.assertRaises(TeamError):
            paralelo.start("maestro", self.job, "x")

    def test_the_maestro_bot_never_holds_the_folder_its_bots_need(self):
        self.fake('print(json.dumps({"result": "ok " + sys.argv[-1], "session_id": "S"}))\n')
        with dir_lock(self.cwd):  # a bot of his is at work in the folder
            self.assertEqual(cadeia.from_island("claudio", "edite"), "na fila")
            self.assertEqual(cadeia.from_island("maestro", "reja"), "ok reja")

    def test_only_the_maestro_answers_out_loud_and_only_with_the_voice_on(self):
        from unittest import mock
        self.fake('print(json.dumps({"result": "ok " + sys.argv[-1], "session_id": "S"}))\n')
        with mock.patch.object(cadeia.voz, "speak") as speak, mock.patch.object(cadeia.voz, "enabled", return_value=True):
            cadeia.from_island("claudio", "edite")
            speak.assert_not_called()
            cadeia.from_island("maestro", "reja")
            speak.assert_called_once_with("ok reja")
        with mock.patch.object(cadeia.voz, "speak") as speak, mock.patch.object(cadeia.voz, "enabled", return_value=False):
            cadeia.from_island("maestro", "reja")
            speak.assert_not_called()

    def test_the_maestro_gets_its_answer_before_the_island_queue_runs(self):
        self.fake('time.sleep(1); print(json.dumps({"result": "ok " + sys.argv[-1], "session_id": "S"}))\n')
        seen = {}

        def done(turn):
            seen.update(queued=len(fila.peek(self.job["id"])), text=turn.result.text)
        t = threading.Thread(target=lambda: cadeia.give("claudio", self.job, "tarefa", on_done=done))
        t.start()
        time.sleep(0.4)
        self.assertEqual(cadeia.from_island("claudio", "pela ilha"), "na fila")
        t.join(10)
        self.assertEqual(seen, {"queued": 1, "text": "ok tarefa"})
        self.assertEqual(cadeia.island_log(self.job["id"]), [{"bot": "Claudio", "text": "pela ilha", "reply": "ok pela ilha"}])

    def test_every_step_lands_in_the_cofre(self):
        self.fake('print(json.dumps({"result": "Pronto, <b>feito</b>.", "session_id": "S"}))\n')
        turns = cadeia.give("claudio", self.job, "Arrumar o parser", role="escritor")
        note = (self.dir / "cofre" / jobs.load_job(self.job["id"])["note"]).read_text()
        self.assertIn("[[Bots/Equipe/Claudio|Claudio]] (escritor) ← tarefa", note)
        self.assertIn("> Arrumar o parser", note)
        self.assertIn("> Pronto, &lt;b>feito&lt;/b>.", note)
        self.assertEqual(cadeia.render(turns), "Claudio: Pronto, <b>feito</b>.")

    def test_say_continues_the_session(self):
        self.fake('print(json.dumps({"result": " ".join(sys.argv[1:]), "session_id": "S9"}))\n')
        cadeia.give("claudio", self.job, "primeiro")
        turns = cadeia.say("claudio", jobs.load_job(self.job["id"]), "segundo")
        self.assertIn("--resume S9", turns[0].result.text)

    def test_an_island_message_waits_for_the_running_step_then_runs(self):
        self.fake('time.sleep(1); print(json.dumps({"result": "ok " + sys.argv[-1], "session_id": "S"}))\n')
        out = {}
        t = threading.Thread(target=lambda: out.setdefault("turns", cadeia.give("claudio", self.job, "tarefa")))
        t.start()
        time.sleep(0.4)
        self.assertEqual(cadeia.from_island("claudio", "pela ilha"), "na fila")
        t.join(10)
        turns = out["turns"]
        self.assertEqual([(x.bot_name, x.source, x.result.text) for x in turns],
                         [("Claudio", "maestro", "ok tarefa"), ("Claudio", "ilha", "ok pela ilha")])
        self.assertEqual(cadeia.render(turns), "Claudio: ok tarefa\n\nVocê pela ilha → Claudio: ok pela ilha")
        self.assertEqual(cadeia.from_island("claudio", "de novo"), "ok de novo")

    def test_render_marks_failures(self):
        turns = [cadeia.Turn("Otavio", "maestro", passo.StepResult(False, "", "tempo esgotado (15 min)"))]
        self.assertEqual(cadeia.render(turns), "Otavio falhou: tempo esgotado (15 min)")


def wait_for(cond, seconds):
    end = time.monotonic() + seconds
    while not cond():
        if time.monotonic() > end:
            raise AssertionError("demorou demais")
        time.sleep(0.05)


def gone(pid):
    end = time.monotonic() + 3
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        try:  # zumbi conta como morto
            if Path(f"/proc/{pid}/stat").read_text().split(")")[-1].split()[0] == "Z":
                return True
        except OSError:
            return True
        time.sleep(0.05)
    return False


if __name__ == "__main__":
    unittest.main()
