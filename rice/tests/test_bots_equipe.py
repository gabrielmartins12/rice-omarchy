"""A equipe de bots: o bots.toml, a validação, o perfil que só baixa e as pastas privadas."""
import os
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib import pastas  # noqa: E402
from botlib.equipe import TeamError, bot_block, find_bot, load_team, lower_profile  # noqa: E402

GOOD = """[[bot]]
id = "ana"
name = "Ana"
color = "#112233"
agent = "claude"
model = ""
face = "bots/ana/face.png"
permissions = "editar"
commands = []
eyes = { style = "dots", left = [0.38, 0.5], right = [0.62, 0.5], color = "#1F2326" }
"""


_tmp = tempfile.TemporaryDirectory()  # gone when the tests end


def write(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False, dir=_tmp.name)
    f.write(text)
    f.close()
    return f.name


class Team(unittest.TestCase):
    def test_the_starting_team_has_five_bots_and_their_maestro(self):
        self.assertEqual([(b["id"], b["agent"]) for b in load_team()],
                         [("maestro", "claude"), ("claudio", "claude"), ("eugenio", "agy"), ("gepeto", "codex"),
                          ("otavio", "opencode"), ("caixa", "claude")])
        self.assertEqual([b["id"] for b in load_team() if b["maestro"]], ["maestro"])

    def test_paths_come_back_absolute(self):
        caixa = find_bot(load_team(), "caixa")
        self.assertEqual(caixa["workdir"], str(pastas.cofre_dir()))
        self.assertEqual((caixa["shape"], caixa["face"]), ("square", ""))
        self.assertIsNone(find_bot(load_team(), "claudio")["workdir"])

    def test_unknown_bot(self):
        with self.assertRaisesRegex(TeamError, "bot desconhecido: zé"):
            find_bot(load_team(), "zé")

    def test_find_bot_also_takes_the_name(self):
        # o maestro chamou "Claudio" na rodada de verdade e levou "bot desconhecido"
        team = load_team()
        self.assertEqual(find_bot(team, "Claudio")["id"], "claudio")
        self.assertEqual(find_bot(team, "EUGÊNIO")["id"], "eugenio")

    def test_a_broken_team_file_says_what_is_wrong(self):
        with self.assertRaisesRegex(TeamError, "TOML"):
            load_team(write("[[bot]\nid = "))
        cases = {
            "id repetido": (GOOD + GOOD, "ana", "id"),
            "id estranho": (GOOD.replace('id = "ana"', 'id = "Ab c"'), "Ab c", "id"),
            "agente": (GOOD.replace('"claude"', '"gpt"'), "ana", "agent"),
            "perfil": (GOOD.replace('"editar"', '"tudo"'), "ana", "permissions"),
            "olhos": (GOOD.replace('style = "dots"', 'style = "x"'), "ana", "eyes"),
            "cor": (GOOD.replace('"#112233"', '"azul"'), "ana", "color"),
            "faltando": (GOOD.replace('name = "Ana"\n', ""), "ana", "name"),
        }
        for label, (text, bot, field) in cases.items():
            with self.subTest(label), self.assertRaises(TeamError) as cm:
                load_team(write(text))
            self.assertIn(bot, str(cm.exception))
            self.assertIn(field, str(cm.exception))

    def test_a_task_can_only_lower_the_profile(self):
        self.assertEqual(lower_profile("editar+comandos", "ler"), "ler")
        self.assertEqual(lower_profile("editar", None), "editar")
        with self.assertRaisesRegex(TeamError, "o perfil só pode baixar: o teto de caixa é ler"):
            lower_profile("ler", "editar", bot="caixa")
        with self.assertRaises(TeamError):
            lower_profile("editar", "tudo")

    def test_a_new_bot_block_reads_back_the_same(self):
        bot = {"id": "kimi", "name": 'Kí "mi"\nnovo', "color": "#E8A3C0", "agent": "opencode",
               "model": "moonshotai/kimi-k2", "face": "bots/kimi/face.png", "permissions": "editar",
               "commands": ["npm test", "a\\b"],
               "eyes": {"style": "pills", "left": [0.359, 0.535], "right": [0.618, 0.535], "color": "#7FD4FF"}}
        self.assertEqual(tomllib.loads(bot_block(bot))["bot"][0], bot)
        self.assertEqual(load_team(write(bot_block(bot)))[0]["name"], bot["name"])


    def test_every_eye_style_the_island_draws_loads(self):
        for style in ("dots", "arcs", "pills", "shiny", "sparkle", "cat", "button", "led", "glow"):
            with self.subTest(style):
                bot = {"id": "kimi", "name": "Kimi", "color": "#E8A3C0", "agent": "opencode", "face": "bots/kimi/face.png",
                       "permissions": "ler", "eyes": {"style": style, "left": [0.4, 0.5], "right": [0.6, 0.5], "color": "#221A17"}}
                self.assertEqual(load_team(write(bot_block(bot)))[0]["eyes"]["style"], style)

    def test_maestro_is_a_yes_or_no_and_only_for_claude(self):
        bot = {"id": "regente", "name": "Regente", "color": "#E8A3C0", "agent": "claude", "shape": "pill",
               "permissions": "ler", "maestro": True,
               "eyes": {"style": "button", "left": [0.4, 0.5], "right": [0.6, 0.5], "color": "#221A17"}}
        self.assertIs(load_team(write(bot_block(bot)))[0]["maestro"], True)
        self.assertIs(load_team(write(bot_block({**bot, "maestro": False})))[0]["maestro"], False)
        for wrong in ({"maestro": "sim"}, {"agent": "codex"}):
            with self.assertRaisesRegex(TeamError, "campo maestro"):
                load_team(write(bot_block({**bot, **wrong})))

    def test_the_eye_accent_is_an_optional_colour(self):
        bot = {"id": "kimi", "name": "Kimi", "color": "#E8A3C0", "agent": "opencode", "face": "bots/kimi/face.png",
               "permissions": "ler",
               "eyes": {"style": "cat", "left": [0.4, 0.5], "right": [0.6, 0.5], "color": "#4FB585", "accent": "#1F6B4A"}}
        self.assertEqual(load_team(write(bot_block(bot)))[0]["eyes"]["accent"], "#1F6B4A")
        bot["eyes"]["accent"] = "verde"
        with self.assertRaisesRegex(TeamError, "campo eyes"):
            load_team(write(bot_block(bot)))


class Folders(unittest.TestCase):
    def test_private_dir_is_0700(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = pastas.private_dir(Path(tmp) / "a" / "b")
            self.assertEqual(p.stat().st_mode & 0o777, 0o700)

    def test_state_and_vault_follow_the_environment(self):
        old = dict(os.environ)
        try:
            os.environ["RICE_BOTS_STATE"] = "/tmp/x-state"
            os.environ["RICE_BOTS_COFRE"] = "/tmp/x-cofre"
            self.assertEqual((pastas.state_dir(), pastas.cofre_dir()), (Path("/tmp/x-state"), Path("/tmp/x-cofre")))
            del os.environ["RICE_BOTS_STATE"], os.environ["RICE_BOTS_COFRE"]
            self.assertEqual(pastas.state_dir(), Path.home() / ".local/state/rice/bots")
            self.assertEqual(pastas.cofre_dir(), pastas.state_dir() / "notas")
        finally:
            os.environ.clear()
            os.environ.update(old)


if __name__ == "__main__":
    unittest.main()
