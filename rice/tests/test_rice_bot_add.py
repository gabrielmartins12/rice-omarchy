"""rice-bot add e face-clean: um bot novo entra inteiro ou não entra nada."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
BOT = RICE / "bin" / "rice-bot"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401


def magick(*args):
    return subprocess.run(["magick", *args], check=True, capture_output=True, text=True).stdout


class Add(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.team = self.dir / "bots.toml"
        shutil.copy(isolado.EQUIPE, self.team)
        self.env = {**os.environ, "RICE_BOTS_TEAM": str(self.team)}
        self.img = self.dir / "rosto.jpg"
        if shutil.which("magick"):
            magick("-size", "64x64", "xc:white", "-fill", "red", "-draw", "rectangle 16,16 47,47", str(self.img))
        else:  # sem ImageMagick, só os testes que não convertem rosto rodam
            self.img.write_bytes(b"")

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, **fields):
        bot = {"name": "Kimi Ávila", "color": "#E0A040", "agent": "opencode", "model": "opencode/kimi",
               "face": str(self.img), "permissions": "ler",
               "eyes": {"style": "pills", "left": [0.4, 0.5], "right": [0.6, 0.5], "color": "#101010"}, **fields}
        return subprocess.run([sys.executable, str(BOT), "add"], input=json.dumps(bot), env=self.env,
                              capture_output=True, text=True, timeout=30)

    @unittest.skipUnless(shutil.which("magick"), "precisa do ImageMagick")
    def test_add_writes_a_valid_bot_and_its_face(self):
        r = self.add()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "kimi-avila")
        bot = tomllib.loads(self.team.read_text())["bot"][-1]
        self.assertEqual((bot["id"], bot["name"], bot["face"], bot["eyes"]["style"]),
                         ("kimi-avila", "Kimi Ávila", "bots/kimi-avila/face.png", "pills"))
        face = self.dir / "bots" / "kimi-avila" / "face.png"
        self.assertEqual(magick("identify", "-format", "%m %w", str(face)), "PNG 64")
        listed = json.loads(subprocess.run([sys.executable, str(BOT), "list", "--json"], env=self.env,
                                           capture_output=True, text=True, timeout=30).stdout)
        self.assertEqual(listed[-1]["face"], str(face))

    def test_a_bot_with_a_shape_needs_no_picture(self):
        r = self.add(shape="drop", face="")
        self.assertEqual(r.returncode, 0, r.stderr)
        bot = tomllib.loads(self.team.read_text())["bot"][-1]
        self.assertEqual((bot["shape"], "face" in bot), ("drop", False))
        self.assertFalse((self.dir / "bots" / "kimi-avila").exists())
        self.assertEqual(self.add(id="outro", shape="nuvem").returncode, 2)

    def test_a_bad_bot_writes_nothing(self):
        before = self.team.read_bytes()
        for bad in ({"id": "../x"}, {"agent": "gpt"}, {"id": "claudio"}, {"color": "vermelho"},
                    {"face": str(self.dir / "nao-existe.png")}, {"permissions": "tudo"}):
            with self.subTest(bad):
                r = self.add(**bad)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertTrue(r.stderr.strip())
                self.assertEqual(self.team.read_bytes(), before)
                self.assertFalse((self.dir / "bots").exists())
                self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["bots.toml", "rosto.jpg"])
        self.assertEqual(subprocess.run([sys.executable, str(BOT), "add"], input="{quebrado", env=self.env,
                                        capture_output=True, text=True, timeout=30).returncode, 2)

    @unittest.skipUnless(shutil.which("magick"), "precisa do ImageMagick")
    def test_face_clean_makes_the_corners_transparent(self):
        out = self.dir / "limpo.png"
        r = subprocess.run([sys.executable, str(BOT), "face-clean", str(self.img), str(out)], capture_output=True,
                           text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        alpha = lambda x, y: float(magick(str(out), "-format", f"%[fx:p{{{x},{y}}}.a]", "info:"))
        self.assertEqual([alpha(0, 0), alpha(63, 0), alpha(0, 63), alpha(63, 63)], [0, 0, 0, 0])
        self.assertEqual(alpha(32, 32), 1)


if __name__ == "__main__":
    unittest.main()


class Archive(unittest.TestCase):
    """Arquivar tira o bot da equipe sem perder nada; excluir apaga de vez."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.team = self.dir / "bots.toml"
        shutil.copy(isolado.EQUIPE, self.team)
        self.env = {**os.environ, "RICE_BOTS_TEAM": str(self.team)}

    def tearDown(self):
        self.tmp.cleanup()

    def run_bot(self, *args):
        return subprocess.run([sys.executable, str(BOT), *args], env=self.env, capture_output=True, text=True, timeout=30)

    def ids(self, *flags):
        return [b["id"] for b in json.loads(self.run_bot("list", "--json", *flags).stdout)]

    def test_archive_takes_the_bot_out_and_restore_brings_it_back_whole(self):
        before = tomllib.loads(self.team.read_text())["bot"]
        otavio = next(b for b in before if b["id"] == "otavio")
        self.assertEqual(self.run_bot("archive", "otavio").returncode, 0)
        self.assertNotIn("otavio", self.ids())
        self.assertEqual(self.ids("--archived"), ["otavio"])
        self.assertIn("# ", self.team.read_text().split("[[bot]]")[0])  # o cabeçalho com as explicações fica
        self.assertEqual(self.run_bot("restore", "otavio").returncode, 0)
        after = tomllib.loads(self.team.read_text())["bot"]
        self.assertEqual(next(b for b in after if b["id"] == "otavio"), otavio)
        self.assertEqual(len(after), len(before))
        self.assertEqual(self.ids("--archived"), [])

    def test_remove_deletes_a_bot_from_the_team_or_from_the_archive(self):
        self.assertEqual(self.run_bot("remove", "otavio").returncode, 0)
        self.assertNotIn("otavio", self.ids())
        self.assertEqual(self.ids("--archived"), [])
        self.run_bot("archive", "gepeto")
        self.assertEqual(self.run_bot("remove", "gepeto").returncode, 0)
        self.assertEqual(self.ids("--archived"), [])
        self.assertEqual(self.run_bot("remove", "gepeto").returncode, 2)
        self.assertEqual(len(self.ids()), len(tomllib.loads(isolado.EQUIPE.read_text())["bot"]) - 2)

    def test_unknown_bot_and_name_clash_are_refused(self):
        self.assertEqual(self.run_bot("archive", "ninguem").returncode, 2)
        self.run_bot("archive", "otavio")
        with self.team.open("a") as f:
            f.write('\n[[bot]]\nid = "otavio"\nname = "Outro"\ncolor = "#112233"\nagent = "claude"\nshape = "circle"\npermissions = "ler"\n'
                    'eyes = { style = "button", left = [0.37, 0.5], right = [0.63, 0.5], color = "#101010" }\n')
        r = self.run_bot("restore", "otavio")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.ids("--archived"), ["otavio"])


class Edit(Archive):
    """Editar troca só o que foi pedido; o resto do bot e a equipe ficam como estavam."""

    def edit(self, bot, **fields):
        return subprocess.run([sys.executable, str(BOT), "edit", bot], input=json.dumps(fields), env=self.env,
                              capture_output=True, text=True, timeout=30)

    def bot(self, bot_id):
        return next(b for b in tomllib.loads(self.team.read_text())["bot"] if b["id"] == bot_id)

    def test_edit_changes_the_model_and_keeps_everything_else(self):
        before, others = self.bot("otavio"), [b for b in tomllib.loads(self.team.read_text())["bot"] if b["id"] != "otavio"]
        self.assertEqual(self.edit("otavio", model="opencode/kimi", name="Otávio").returncode, 0)
        after = self.bot("otavio")
        self.assertEqual((after["model"], after["name"]), ("opencode/kimi", "Otávio"))
        self.assertEqual({k: v for k, v in after.items() if k not in ("model", "name")},
                         {k: v for k, v in before.items() if k not in ("model", "name")})
        self.assertEqual([b for b in tomllib.loads(self.team.read_text())["bot"] if b["id"] != "otavio"], others)
        self.assertEqual(self.ids().index("otavio"), 4)  # no mesmo lugar da lista
        self.assertEqual(self.edit("otavio", model="").returncode, 0)
        self.assertNotIn("model", self.bot("otavio"))

    def test_an_edit_that_breaks_the_team_changes_nothing(self):
        text = self.team.read_text()
        r = self.edit("maestro", agent="codex")
        self.assertEqual(r.returncode, 2)
        self.assertIn("maestro", r.stderr)
        self.assertEqual(self.edit("otavio", id="outro").returncode, 2)
        self.assertEqual(self.edit("ninguem", model="x").returncode, 2)
        self.assertEqual(self.team.read_text(), text)

    def test_the_list_tells_the_model(self):
        listed = json.loads(self.run_bot("list", "--json").stdout)
        self.assertEqual(listed[0]["model"], "claude-opus-5-5")
