"""O perfil local: equipe, cofre e notas moram fora do código."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402
from botlib import equipe, pastas  # noqa: E402

BOT = RICE / "bin" / "rice-bot"
EYES = {"style": "dots", "left": [0.4, 0.5], "right": [0.6, 0.5], "color": "#101010"}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        env = mock.patch.dict(os.environ, {"RICE_PERFIL": str(self.dir / "perfil"),
                                           "RICE_BOTS_STATE": str(self.dir / "state")})
        env.start()
        self.addCleanup(env.stop)
        del os.environ["RICE_BOTS_COFRE"], os.environ["RICE_BOTS_TEAM"]

    def write_profile(self, text):
        pastas.perfil_dir().mkdir(exist_ok=True)
        (pastas.perfil_dir() / "perfil.toml").write_text(text)

    def run_bot(self, *args, data=None):
        return subprocess.run([sys.executable, str(BOT), *args], input=None if data is None else json.dumps(data),
                              capture_output=True, text=True, timeout=30, cwd=self.dir)


class Profile(Base):
    def test_cofre_do_perfil(self):
        self.write_profile('cofre = "~/Cofre X"\n')
        self.assertEqual(pastas.cofre_dir(), Path.home() / "Cofre X")

    def test_sem_cofre_vai_para_notas(self):
        self.write_profile('cofre = ""\n')
        self.assertEqual(pastas.cofre_dir(), pastas.state_dir() / "notas")

    def test_cofre_com_usuario_desconhecido_nao_quebra(self):
        self.write_profile('cofre = "~ninguem-aqui-xyz/Notas"\n')
        self.assertEqual(pastas.cofre_dir(), Path.home() / "~ninguem-aqui-xyz/Notas")

    def test_cofre_em_branco(self):
        self.write_profile('cofre = "   "\n')
        self.assertEqual(pastas.cofre_dir(), pastas.state_dir() / "notas")
        self.write_profile('cofre = " ~/Cofre X "\n')
        self.assertEqual(pastas.cofre_dir(), Path.home() / "Cofre X")

    def test_perfil_ausente(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(pastas.perfil(), {})
            self.assertEqual(pastas.cofre_dir(), pastas.state_dir() / "notas")
        self.assertEqual(err.getvalue(), "")

    def test_perfil_invalido_avisa_e_segue(self):
        self.write_profile("cofre = [\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(pastas.perfil(), {})
        self.assertEqual(err.getvalue().count("\n"), 1)
        self.assertIn("perfil.toml", err.getvalue())

    def test_env_ganha_do_perfil(self):
        self.write_profile('cofre = "~/Cofre X"\n')
        os.environ["RICE_BOTS_COFRE"] = "/tmp/c"
        self.assertEqual(pastas.cofre_dir(), Path("/tmp/c"))

    def test_equipe_no_perfil(self):
        self.assertEqual(pastas.team_file(), pastas.perfil_dir() / "bots.toml")

    def test_status_traz_note_path(self):
        job = self.dir / "state" / "jobs" / "j1"
        job.mkdir(parents=True)
        (job / "job.json").write_text(json.dumps({"id": "j1", "cwd": str(self.dir), "open": True, "note": "Bots/x.md",
                                                  "bots": [], "sessions": {}}))
        r = self.run_bot("status", "--job", "j1", "--json")
        self.assertEqual(json.loads(r.stdout)["note_path"], str(pastas.cofre_dir() / "Bots/x.md"), r.stderr)


    def test_status_de_trabalho_sem_nota(self):
        job = self.dir / "state" / "jobs" / "j1"
        job.mkdir(parents=True)
        (job / "job.json").write_text(json.dumps({"id": "j1", "cwd": str(self.dir), "open": True,
                                                  "bots": [], "sessions": {}}))
        for extra in (["--json"], []):
            r = self.run_bot("status", "--job", "j1", *extra)
            self.assertEqual(r.returncode, 0, r.stderr)


class Team(Base):
    def add(self, bot_id, **fields):
        return self.run_bot("add", data={"id": bot_id, "name": bot_id.title(), "color": "#112233", "agent": "claude",
                                         "shape": "circle", "permissions": "editar", "eyes": EYES, **fields})

    def raw(self):
        return {b["id"]: b for b in tomllib.loads(pastas.team_file().read_text())["bot"]}

    def test_sem_bots_toml_diz_o_que_fazer(self):
        for args in (("list", "--json"), ("edit", "ana"), ("remove", "ana"), ("give", "ana", "x")):
            with self.subTest(args):
                r = self.run_bot(*args, data={} if args[0] == "edit" else None)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.run_bot("list", "--json").stdout.strip(), "[]")
        self.assertIn("bots.exemplo.toml", self.run_bot("list").stderr)
        self.assertEqual(self.run_bot("list", "--json", "--archived").stdout.strip(), "[]")

    def test_o_primeiro_bot_cria_o_perfil_privado(self):
        r = self.add("ana")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(pastas.perfil_dir().stat().st_mode & 0o777, 0o700)
        self.assertEqual([b["id"] for b in equipe.load_team()], ["ana"])

    def test_cofre_na_pasta_do_bot_nao_vira_caminho(self):
        self.assertEqual(self.add("ana").returncode, 0)
        self.assertEqual(self.add("caixa", workdir="@cofre").returncode, 0)
        self.assertEqual(equipe.find_bot(equipe.load_team(), "caixa")["workdir"], str(pastas.cofre_dir()))
        self.assertEqual(self.run_bot("edit", "caixa", data={"name": "Arquivo"}).returncode, 0)
        self.assertEqual(self.raw()["caixa"]["workdir"], "@cofre")
        for cmd in ("archive", "restore"):
            self.assertEqual(self.run_bot(cmd, "caixa").returncode, 0)
        self.assertEqual(self.run_bot("remove", "ana").returncode, 0)
        self.assertEqual(self.raw()["caixa"]["workdir"], "@cofre")

    def test_so_cofre_vale_como_apelido(self):
        r = self.add("ana", workdir="@cofres")
        self.assertEqual(r.returncode, 2)
        self.assertIn("workdir", r.stderr)

    def test_exemplo_valido(self):
        team = equipe.load_team(RICE.parent / "bots.exemplo.toml")
        self.assertEqual([(b["name"], b["permissions"]) for b in team][1:], [("Revisor", "ler"), ("Caixa", "editar")])
        self.assertTrue(team[0]["maestro"])
        self.assertEqual(team[2]["workdir"], str(pastas.cofre_dir()))
        with (RICE.parent / "perfil.exemplo.toml").open("rb") as f:
            self.assertEqual(tomllib.load(f), {"cofre": "", "monitor_principal": ""})


if __name__ == "__main__":
    unittest.main()
