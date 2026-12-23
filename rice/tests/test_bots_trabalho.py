"""Trabalhos (um por pasta), a trava por pasta e a fila de mensagens."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib import pastas  # noqa: E402
from botlib.trabalho import fila, jobs  # noqa: E402
from botlib.trabalho.trava import dir_lock  # noqa: E402


class Work(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("RICE_BOTS_STATE")
        os.environ["RICE_BOTS_STATE"] = os.path.join(self.tmp.name, "state", "bots")
        self.cwd = Path(self.tmp.name) / "proj"
        self.cwd.mkdir()

    def tearDown(self):
        if self.old is None:
            os.environ.pop("RICE_BOTS_STATE", None)
        else:
            os.environ["RICE_BOTS_STATE"] = self.old
        self.tmp.cleanup()

    def test_two_maestros_in_one_folder_take_turns(self):
        a, b = jobs.new_job(self.cwd), jobs.new_job(self.cwd)
        self.assertNotEqual(a["id"], b["id"])
        spans = []

        def step():
            with dir_lock(self.cwd):
                start = time.monotonic()
                time.sleep(0.5)
                spans.append((start, time.monotonic()))

        threads = [threading.Thread(target=step) for _ in (a, b)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        spans.sort()
        self.assertGreaterEqual(spans[1][0], spans[0][1])

    def test_the_home_folder_and_the_state_parents_are_refused(self):
        state = pastas.state_dir()
        for bad in (Path.home(), state.parent, state, state.parent.parent):
            with self.subTest(str(bad)), self.assertRaises(jobs.JobError):
                jobs.check_workdir(bad)
        self.assertEqual(jobs.check_workdir(self.cwd), self.cwd.resolve())
        with self.assertRaisesRegex(jobs.JobError, "contém o estado dos bots"):
            jobs.new_job(state.parent)

    def test_the_folders_that_hold_the_bots_own_levels_are_refused(self):
        perfil, state = Path(self.tmp.name) / "config" / "rice-omarchy", pastas.state_dir()
        with mock.patch.dict(os.environ, {"RICE_PERFIL": str(perfil)}):
            for bad in (perfil, perfil.parent, perfil / "temas", state / "jobs", state / "worktrees" / "j" / "claudio"):
                with self.subTest(str(bad)), self.assertRaises(jobs.JobError):
                    jobs.check_workdir(bad)
            for good in (perfil.parent / "omarchy", self.cwd, self.cwd / "sub"):  # vizinhas do perfil seguem valendo
                self.assertEqual(jobs.check_workdir(good), good.resolve())

    def test_the_notes_folder_works_inside_the_state_folder_or_anywhere_else(self):
        state = pastas.state_dir()
        with mock.patch.dict(os.environ):
            os.environ.pop("RICE_BOTS_COFRE")  # sem cofre: a pasta de notas padrão, ao lado do estado
            for good in (state / "notas", state / "notas" / "Bots"):
                self.assertEqual(jobs.check_workdir(good), good.resolve())
            with self.assertRaises(jobs.JobError):
                jobs.check_workdir(state / "jobs")
            vault = Path(self.tmp.name) / "Obsidian Vault"
            os.environ["RICE_BOTS_COFRE"] = str(vault)
            self.assertEqual(jobs.check_workdir(vault), vault.resolve())
            os.environ["RICE_BOTS_COFRE"] = str(state.parent)  # um cofre que contém o estado não abre o estado
            with self.assertRaises(jobs.JobError):
                jobs.check_workdir(state / "jobs")

    def test_a_job_already_open_in_a_refused_folder_goes_on(self):
        perfil = Path(self.tmp.name) / "perfil"
        with mock.patch.dict(os.environ, {"RICE_PERFIL": str(perfil)}):
            job = jobs.save_job({**jobs.new_job(self.cwd), "cwd": str(perfil)})
            self.assertEqual(jobs.open_job_for(perfil)["id"], job["id"])
            jobs.close_job(job["id"])
            with self.assertRaises(jobs.JobError):
                jobs.open_job_for(perfil)

    def test_the_open_job_of_a_folder_is_reused(self):
        job = jobs.open_job_for(self.cwd)
        self.assertEqual(jobs.open_job_for(self.cwd)["id"], job["id"])
        self.assertEqual(jobs.latest_open_job()["id"], job["id"])
        jobs.close_job(job["id"])
        self.assertIsNone(jobs.latest_open_job())
        self.assertNotEqual(jobs.open_job_for(self.cwd)["id"], job["id"])

    def test_a_new_job_has_the_planned_shape(self):
        job = jobs.new_job(self.cwd)
        self.assertRegex(job["id"], r"^\d{8}-\d{6}-[0-9a-f]{4}$")
        self.assertEqual({k: job[k] for k in ("cwd", "open", "sessions", "pending", "note", "bots")},
                         {"cwd": str(self.cwd.resolve()), "open": True, "sessions": {}, "pending": [], "note": "", "bots": []})
        self.assertEqual(jobs.load_job(job["id"])["id"], job["id"])
        self.assertEqual((pastas.state_dir() / "jobs").stat().st_mode & 0o777, 0o700)

    def test_the_queue_keeps_order_and_empties(self):
        job = jobs.new_job(self.cwd)
        fila.push(job["id"], "claudio", "primeiro")
        fila.push(job["id"], "eugenio", "segundo")
        self.assertEqual([(m["bot"], m["text"]) for m in fila.take_all(job["id"])],
                         [("claudio", "primeiro"), ("eugenio", "segundo")])
        self.assertEqual(fila.take_all(job["id"]), [])

    def test_a_job_file_is_never_half_written(self):
        job = jobs.new_job(self.cwd)
        before = jobs.load_job(job["id"])
        with self.assertRaises(TypeError):
            jobs.save_job({**job, "note": object()})
        self.assertEqual(jobs.load_job(job["id"]), before)
        folder = pastas.state_dir() / "jobs" / job["id"]
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["job.json"])
        json.loads((folder / "job.json").read_text())


if __name__ == "__main__":
    unittest.main()
