"""Paralelo: cada bot na sua cópia (worktree), o passo em segundo plano e o aguardar."""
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
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib.fluxo import paralelo  # noqa: E402
from botlib.trabalho import jobs  # noqa: E402

BOT = RICE / "bin" / "rice-bot"


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)


class Parallel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.old = dict(os.environ)
        os.environ.update({"RICE_BOTS_STATE": str(self.dir / "state"), "RICE_BOTS_COFRE": str(self.dir / "cofre"),
                           "XDG_RUNTIME_DIR": str(self.dir)})
        os.environ.pop("RICE_PERM_SOCK", None)
        self.repo = self.dir / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "a.txt").write_text("a\n")
        git(self.repo, "add", "a.txt")
        git(self.repo, "commit", "-qm", "a")
        self.job = jobs.new_job(self.repo)

    def tearDown(self):
        paralelo.stop_all(self.job)
        os.environ.clear()
        os.environ.update(self.old)
        self.tmp.cleanup()

    def fake(self, body):
        path = self.dir / f"fake-{time.monotonic_ns()}.py"
        path.write_text("#!/usr/bin/env python3\nimport json, os, sys, time\n" + textwrap.dedent(body))
        path.chmod(0o755)
        os.environ["RICE_BOTS_FAKE"] = str(path)

    def test_parallel_needs_a_git_folder(self):
        plain = self.dir / "plain"
        plain.mkdir()
        with self.assertRaisesRegex(jobs.JobError, "paralelo precisa de uma pasta com git"):
            paralelo.start("claudio", jobs.new_job(plain), "x", worktree=True)

    def test_parallel_bots_run_at_the_same_time_and_wait_collects(self):
        self.fake('time.sleep(1); print(json.dumps({"result": "feito em " + os.getcwd(), "session_id": "S"}))\n')
        start = time.monotonic()
        runs = [paralelo.start(b, self.job, "x", worktree=True) for b in ("claudio", "eugenio")]
        turns = paralelo.wait(self.job)
        self.assertLess(time.monotonic() - start, 1.8)
        self.assertEqual([r.branch for r in runs], [f"rice-bot/{self.job['id']}/claudio", f"rice-bot/{self.job['id']}/eugenio"])
        self.assertEqual([t.bot_name for t in turns], [f"Claudio ({runs[0].branch})", f"Eugenio ({runs[1].branch})"])
        self.assertEqual(turns[0].result.text, f"feito em {runs[0].cwd}")
        self.assertTrue(Path(runs[0].cwd).is_relative_to(self.dir / "state" / "worktrees"))
        self.assertEqual(paralelo.wait(self.job), [])
        again = paralelo.start("claudio", self.job, "de novo", worktree=True)
        self.assertEqual(again.cwd, runs[0].cwd)
        paralelo.wait(self.job)

    def test_wait_reports_a_failed_parallel_bot(self):
        self.fake("sys.exit(5)\n")
        env = dict(os.environ)
        started = subprocess.run([sys.executable, str(BOT), "give", "gepeto", "--parallel", "--job", self.job["id"], "--", "x"],
                                 cwd=self.repo, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(started.returncode, 0, started.stderr)
        self.assertRegex(started.stdout.strip(), r"^Gepeto começou em .*/worktrees/.*/gepeto$")
        waited = subprocess.run([sys.executable, str(BOT), "wait", "--job", self.job["id"]], cwd=self.repo, env=env,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(waited.returncode, 1)
        self.assertEqual(waited.stdout.strip(), f"Gepeto (rice-bot/{self.job['id']}/gepeto) falhou: saiu com erro (código 5)")

    def test_wait_returns_early_when_stop_when_has_something(self):
        self.fake('time.sleep(5); print(json.dumps({"result": "tarde", "session_id": "S"}))\n')
        paralelo.start("claudio", self.job, "x")
        start = time.monotonic()
        got = paralelo.wait(self.job, stop_when=lambda: {"id": "p1", "tool": "Bash"})
        self.assertEqual(got, {"id": "p1", "tool": "Bash"})
        self.assertLess(time.monotonic() - start, 1)

    def test_stop_all_kills_the_running_steps(self):
        pidfile = self.dir / "agente.pid"
        self.fake(f'open("{pidfile}", "w").write(str(os.getpid())); time.sleep(60)\n')
        run = paralelo.start("claudio", self.job, "x")
        end = time.monotonic() + 10
        while not pidfile.exists() and time.monotonic() < end:
            time.sleep(0.05)
        paralelo.stop_all(self.job)
        turns = paralelo.wait(self.job, timeout=10)
        self.assertFalse(turns[0].result.ok)
        self.assertEqual(turns[0].result.reason, "parou antes de responder")
        for pid in (run.pid, int(pidfile.read_text())):
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)


if __name__ == "__main__":
    unittest.main()
