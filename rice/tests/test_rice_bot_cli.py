"""O comando rice-bot, chamado como a ilha e o maestro chamam: por subprocess."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
BOT = RICE / "bin" / "rice-bot"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.cwd = self.dir / "proj"
        self.cwd.mkdir()
        self.env = {**os.environ, "RICE_BOTS_STATE": str(self.dir / "state"), "RICE_BOTS_COFRE": str(self.dir / "cofre"), "RICE_BOTS_ESTILO": "0",
                    "XDG_RUNTIME_DIR": str(self.dir), "RICE_BOTS_PASTA": str(self.dir / "bots")}
        self.env.pop("RICE_PERM_SOCK", None)
        self.fake('print(json.dumps({"result": "ok: " + sys.argv[-1], "session_id": "S"}))\n')

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self, body):
        path = self.dir / f"fake-{time.monotonic_ns()}.py"
        path.write_text("#!/usr/bin/env python3\nimport json, sys, time\n" + textwrap.dedent(body))
        path.chmod(0o755)
        self.env["RICE_BOTS_FAKE"] = str(path)

    def run_bot(self, *args, cwd=None, env=None):
        return subprocess.run([sys.executable, str(BOT), *args], cwd=cwd or self.cwd, env=env or self.env,
                              capture_output=True, text=True, timeout=60)

    def test_an_error_inside_a_background_step_becomes_its_result(self):
        job = self.run_bot("job", "new", "--cwd", str(self.cwd)).stdout.strip()
        r = self.run_bot("_run", "ninguem", "--job", job, "--cwd", str(self.cwd), "--", "x")
        self.assertEqual(r.returncode, 1, r.stderr)
        result = json.loads((self.dir / "state" / "jobs" / job / "ninguem.result.json").read_text())
        self.assertEqual((result["ok"], result["reason"]), (False, "bot desconhecido: ninguem"))

    def test_give_prints_the_bot_reply_quoted(self):
        r = self.run_bot("give", "claudio", "--", "-x; rm -rf ~")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "Claudio: ok: -x; rm -rf ~"), r.stderr)

    def test_a_failed_give_exits_1_with_the_reason(self):
        self.fake("sys.exit(4)\n")
        r = self.run_bot("give", "claudio", "x")
        self.assertEqual((r.returncode, r.stdout.strip()), (1, "Claudio falhou: saiu com erro (código 4)"))

    def test_without_job_the_open_job_of_the_folder_is_used(self):
        self.run_bot("give", "claudio", "a")
        self.run_bot("give", "eugenio", "b")
        status = json.loads(self.run_bot("status", "--json").stdout)
        self.assertEqual((status["cwd"], status["bots"]), (str(self.cwd.resolve()), ["claudio", "eugenio"]))
        new = self.run_bot("job", "new", "--cwd", str(self.cwd)).stdout.strip()
        self.assertNotEqual(new, status["id"])
        self.assertEqual(self.run_bot("job", "close", new).returncode, 0)
        self.assertIn("claudio", self.run_bot("status", "--job", status["id"]).stdout)

    def test_an_island_message_with_no_job_open_runs_in_the_bots_own_folder(self):
        r = self.run_bot("say", "claudio", "--from-island", "--", "oi")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok: oi"), r.stderr)
        self.assertIn(str((self.dir / "bots").resolve()), self.run_bot("status").stdout)

    def test_an_island_message_waits_while_the_bot_is_busy_then_runs(self):
        self.fake('time.sleep(1.5); print(json.dumps({"result": "ok: " + sys.argv[-1], "session_id": "S"}))\n')
        busy = subprocess.Popen([sys.executable, str(BOT), "give", "claudio", "tarefa"], cwd=self.cwd, env=self.env,
                                stdout=subprocess.PIPE, text=True)
        time.sleep(0.6)
        r = self.run_bot("say", "claudio", "--from-island", "--", "pela ilha")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "na fila"), r.stderr)
        out, _ = busy.communicate(timeout=30)
        self.assertEqual(out.strip(), "Claudio: ok: tarefa\n\nVocê pela ilha → Claudio: ok: pela ilha")

    def test_list_json_has_what_the_island_needs(self):
        r = self.run_bot("list", "--json")
        team = json.loads(r.stdout)
        self.assertEqual([b["id"] for b in team], ["maestro", "claudio", "eugenio", "gepeto", "otavio", "caixa"])
        self.assertEqual(set(team[0]), {"id", "name", "color", "agent", "model", "shape", "face", "eyes", "permissions", "maestro"})
        self.assertEqual((team[0]["maestro"], team[1]["maestro"]), (True, False))  # as formas são do dono: mudam pela ilha

    def test_list_warns_about_a_bot_whose_folder_is_refused(self):
        team = self.dir / "perfil" / "bots.toml"
        team.parent.mkdir()
        text = Path(self.env["RICE_BOTS_TEAM"]).read_text()
        team.write_text(text.replace('workdir = "@cofre"', f'workdir = "{team.parent}"'))
        env = {**self.env, "RICE_BOTS_TEAM": str(team), "RICE_PERFIL": str(team.parent)}
        r = self.run_bot("list", env=env)
        self.assertEqual((r.returncode, len(r.stdout.splitlines()), len(r.stderr.splitlines())), (0, 6, 1), r.stderr)
        self.assertIn("Caixa: não trabalho em", r.stderr)
        self.assertEqual(self.run_bot("list").stderr, "")

    def test_a_broken_team_lists_nothing_with_code_2(self):
        broken = self.dir / "bots.toml"
        broken.write_text("[[bot]\n")
        r = self.run_bot("list", "--json", env={**self.env, "RICE_BOTS_TEAM": str(broken)})
        self.assertEqual((r.returncode, r.stdout.strip()), (2, "[]"))
        self.assertIn("TOML inválido", r.stderr)

    def test_a_notes_folder_that_cannot_be_used_is_one_line_that_says_where_to_fix_it(self):
        (self.dir / "arquivo").write_text("")
        env = {**self.env, "RICE_BOTS_COFRE": str(self.dir / "arquivo" / "cofre"), "RICE_PERFIL": str(self.dir / "perfil")}
        r = self.run_bot("say", "claudio", "--from-island", "--", "oi", env=env)
        self.assertEqual((r.returncode, len(r.stderr.splitlines())), (2, 1), r.stderr)
        self.assertIn(str(self.dir / "arquivo"), r.stderr)
        self.assertIn(str(self.dir / "perfil" / "perfil.toml"), r.stderr)

    def test_another_file_error_is_one_line_without_blaming_the_profile(self):
        (self.dir / "arquivo").write_text("")
        r = self.run_bot("job", "new", "--cwd", str(self.cwd), env={**self.env, "RICE_BOTS_STATE": str(self.dir / "arquivo" / "x")})
        self.assertEqual((r.returncode, len(r.stderr.splitlines())), (2, 1), r.stderr)
        self.assertNotIn("perfil.toml", r.stderr)

    def test_the_home_folder_is_refused(self):
        home = self.dir / "casa"
        home.mkdir()
        r = self.run_bot("give", "claudio", "x", cwd=home, env={**self.env, "HOME": str(home)})
        self.assertEqual(r.returncode, 2)
        self.assertIn("pasta pessoal", r.stderr)


if __name__ == "__main__":
    unittest.main()
