"""The theme generator: every world in worlds.toml becomes a complete, legible Omarchy theme."""
import contextlib
import importlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import isolado  # noqa: E402,F401
import make_themes  # noqa: E402

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
# Omarchy 4.5's named palette, the keys its default/themed/*.tpl templates read.
REQUIRED_COLORS = [
    "accent", "muted", "selection",
    "background", "dark_background", "darker_background", "lighter_background",
    "foreground", "dark_foreground", "light_foreground", "bright_foreground",
    "red", "yellow", "orange", "green", "cyan", "blue", "magenta", "brown",
    "bright_red", "bright_yellow", "bright_green", "bright_cyan", "bright_blue", "bright_magenta",
]
SIGNATURES = {"seal", "sign", "flap", "console", "glass"}


class ThemeFiles(unittest.TestCase):
    def setUp(self):
        self.worlds = make_themes.load_worlds(ROOT / "worlds.toml")
        self.tmp = tempfile.TemporaryDirectory()
        self.walls = Path(self.tmp.name) / "walls"
        self.walls.mkdir()
        (self.walls / "1-rua.jpg").write_bytes(b"fake 1")
        (self.walls / "2-noite.jpg").write_bytes(b"fake 2")

    def tearDown(self):
        self.tmp.cleanup()

    def test_theme_files(self):
        self.assertEqual(set(self.worlds), {"noren", "bonde", "painel", "grafite", "vidro"})
        for world in self.worlds.values():
            out = Path(self.tmp.name) / world["name"]
            make_themes.build(world, out, wallpapers=self.walls)

            colors = tomllib.loads((out / "colors.toml").read_text())
            self.assertEqual(colors["mode"], "dark")
            for key in REQUIRED_COLORS:
                self.assertRegex(colors[key], HEX, f"{world['name']}: {key}")

            bar = tomllib.loads((out / "shell.bar.toml").read_text())["bar"]
            for key in ("background", "background-alpha", "text", "active", "size-horizontal", "size-vertical"):
                self.assertIn(key, bar, f"{world['name']}: bar.{key}")

            rice = tomllib.loads((out / "shell.rice.toml").read_text())["rice"]
            self.assertIn(rice["signature"], SIGNATURES)
            self.assertTrue(rice["ui-font"])
            for key in ("island", "card", "radius", "close", "minimize", "zoom"):
                self.assertIn(key, rice, f"{world['name']}: rice.{key}")

            lua = (out / "hyprland.lua").read_text()
            self.assertIn("hl.config(", lua)
            self.assertIn("active_border", lua)
            self.assertEqual(sorted(p.name for p in (out / "backgrounds").iterdir()), ["1-rua.jpg", "2-noite.jpg"])

    def test_a_rebuild_drops_the_wallpapers_the_world_no_longer_has(self):
        world = self.worlds["noren"]
        out = Path(self.tmp.name) / "t"
        (out / "backgrounds").mkdir(parents=True)
        (out / "backgrounds" / "antigo.png").write_bytes(b"old")
        make_themes.build(world, out, wallpapers=self.walls)
        self.assertEqual(sorted(p.name for p in (out / "backgrounds").iterdir()), ["1-rua.jpg", "2-noite.jpg"])

    def test_every_world_has_its_own_wallpapers(self):
        seen = set()
        for key in self.worlds:
            files = sorted(p.name for p in (ROOT / "wallpapers" / key).iterdir() if p.is_file())
            self.assertTrue(2 <= len(files) <= 4, f"{key}: {files}")
            self.assertFalse(seen & set(files), f"{key} repeats another world's wallpaper")
            seen |= set(files)
            # The animated loop Omarchy plays must sit beside a still of the same name.
            for loop in (ROOT / "wallpapers" / key / "loops").glob("*.mp4"):
                self.assertIn(loop.stem, {Path(n).stem for n in files}, f"{key}: {loop.name} has no still")

    def test_panels_share_the_island_material_and_alerts_stay_red(self):
        for world in self.worlds.values():
            out = Path(self.tmp.name) / world["name"]
            make_themes.build(world, out, wallpapers=self.walls)
            popups = tomllib.loads((out / "shell.popups.toml").read_text())["popups"]
            self.assertEqual(popups["background"], world["island"], world["name"])
            self.assertEqual(popups["border-alpha"], 0.14)
            self.assertEqual(popups["background-alpha"], 0.86 if world["signature"] == "glass" else 1.0)
            bar = tomllib.loads((out / "shell.bar.toml").read_text())["bar"]
            self.assertEqual(bar["active"], world["colors"]["red"], world["name"])

    def test_glass_only_in_vidro(self):
        for world in self.worlds.values():
            out = Path(self.tmp.name) / world["name"]
            make_themes.build(world, out, wallpapers=self.walls)
            lua = (out / "hyprland.lua").read_text()
            self.assertEqual("omarchy-bar" in lua, world["signature"] == "glass", world["name"])
            # the desktop widgets sit on a busy wallpaper: in glass they need the blur too
            self.assertEqual("rice-desktop" in lua, world["signature"] == "glass", world["name"])

    def test_windows_stay_nearly_opaque(self):
        for world in self.worlds.values():
            active, inactive = (float(v) for v in world["terminal-opacity"].split())
            self.assertGreaterEqual(min(active, inactive), 0.94, world["name"])

    def test_temas_vao_para_config_do_omarchy(self):
        self.addCleanup(importlib.reload, make_themes)
        with mock.patch.dict(os.environ):
            os.environ.pop("RICE_THEMES", None)
            importlib.reload(make_themes)
            self.assertEqual(make_themes.THEMES, Path.home() / ".config/omarchy/themes")
            os.environ["RICE_THEMES"] = str(self.walls)
            importlib.reload(make_themes)
            self.assertEqual(make_themes.THEMES, self.walls)

    def test_papel_de_parede_do_perfil_ganha(self):
        perfil = Path(self.tmp.name) / "perfil"
        mine = perfil / "wallpapers" / "vidro"
        with mock.patch.dict(os.environ, {"RICE_PERFIL": str(perfil)}):
            repo = ROOT / "wallpapers" / "vidro"
            self.assertEqual(make_themes.wallpapers_for("vidro"), repo)
            (mine / "loops").mkdir(parents=True)
            self.assertEqual(make_themes.wallpapers_for("vidro"), repo, "pasta vazia não apaga o papel")
            (mine / "1-x.png").write_bytes(b"meu")
            self.assertEqual(make_themes.wallpapers_for("vidro"), mine)
            out = Path(self.tmp.name) / "t"
            make_themes.build(self.worlds["vidro"], out)
            self.assertEqual(sorted(p.name for p in (out / "backgrounds").rglob("*")), ["1-x.png", "loops"])

    def run_main(self, *names):
        err = io.StringIO()
        with mock.patch.object(make_themes, "THEMES", Path(self.tmp.name) / "temas"), \
                contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as exit_:
                make_themes.main(list(names))
        self.assertTrue(exit_.exception.code)
        self.assertEqual(err.getvalue().count("\n"), 1, err.getvalue())
        return err.getvalue()

    def test_copia_que_falha_mantem_o_papel_antigo(self):
        old = Path(self.tmp.name) / "temas" / "rice-vidro" / "backgrounds"
        old.mkdir(parents=True)
        (old / "antigo.jpg").write_bytes(b"old")
        mine = Path(self.tmp.name) / "perfil" / "wallpapers" / "vidro"
        mine.mkdir(parents=True)
        (mine / "1-x.jpg").write_bytes(b"meu")
        (mine / "2-quebrado.jpg").symlink_to(mine / "nao-existe")
        with mock.patch.dict(os.environ, {"RICE_PERFIL": str(Path(self.tmp.name) / "perfil")}):
            self.assertIn("2-quebrado.jpg", self.run_main("vidro"))
        self.assertEqual([p.name for p in old.iterdir()], ["antigo.jpg"])
        self.assertEqual([p.name for p in old.parent.iterdir() if p.is_dir()], ["backgrounds"])

    def test_tema_que_e_link_nao_e_tocado(self):
        themes = Path(self.tmp.name) / "temas"
        alvo = Path(self.tmp.name) / "meu-tema"
        (alvo / "backgrounds").mkdir(parents=True)
        (alvo / "backgrounds" / "meu.jpg").write_bytes(b"meu")
        (alvo / "colors.toml").write_text("meu")
        themes.mkdir()
        (themes / "rice-noren").symlink_to(alvo)
        self.assertIn("rice-noren", self.run_main("noren", "bonde"))
        self.assertEqual((alvo / "colors.toml").read_text(), "meu")
        self.assertEqual(sorted(p.name for p in alvo.rglob("*")), ["backgrounds", "colors.toml", "meu.jpg"])
        self.assertTrue((themes / "rice-bonde" / "colors.toml").is_file())

    def test_pasta_do_perfil_sem_imagem_nao_conta(self):
        perfil = Path(self.tmp.name) / "perfil"
        mine = perfil / "wallpapers" / "vidro"
        mine.mkdir(parents=True)
        (mine / ".DS_Store").write_bytes(b"x")
        (mine / "notas.txt").write_text("x")
        with mock.patch.dict(os.environ, {"RICE_PERFIL": str(perfil)}):
            self.assertEqual(make_themes.wallpapers_for("vidro"), ROOT / "wallpapers" / "vidro")
            (mine / "FOTO.WEBP").write_bytes(b"x")
            self.assertEqual(make_themes.wallpapers_for("vidro"), mine)

    def test_pasta_do_perfil_so_com_video_conta(self):
        perfil = Path(self.tmp.name) / "perfil"
        mine = perfil / "wallpapers" / "vidro"
        (mine / "loops").mkdir(parents=True)
        (mine / "loops" / "1-v.mp4").write_bytes(b"x")
        with mock.patch.dict(os.environ, {"RICE_PERFIL": str(perfil)}):
            self.assertEqual(make_themes.wallpapers_for("vidro"), ROOT / "wallpapers" / "vidro")
            (mine / "1-v.MP4").write_bytes(b"x")
            self.assertEqual(make_themes.wallpapers_for("vidro"), mine)

    def test_ctrl_c_no_meio_da_troca_devolve_o_papel_antigo(self):
        out = Path(self.tmp.name) / "t"
        (out / "backgrounds").mkdir(parents=True)
        (out / "backgrounds" / "antigo.jpg").write_bytes(b"old")
        rename = Path.rename

        def interrupted(path, target):
            if path.name == "new":
                raise KeyboardInterrupt
            return rename(path, target)

        with mock.patch.object(Path, "rename", interrupted), self.assertRaises(KeyboardInterrupt):
            make_themes.build(self.worlds["noren"], out, wallpapers=self.walls)
        self.assertEqual([p.name for p in (out / "backgrounds").iterdir()], ["antigo.jpg"])
        self.assertEqual([p.name for p in out.iterdir() if p.is_dir()], ["backgrounds"])

    def test_sobra_de_copia_antiga_some(self):
        out = Path(self.tmp.name) / "t"
        (out / ".backgrounds-abc" / "old").mkdir(parents=True)
        (out / ".backgrounds-abc" / "old" / "x.jpg").write_bytes(b"x")
        make_themes.build(self.worlds["noren"], out, wallpapers=self.walls)
        self.assertEqual([p.name for p in out.iterdir() if p.is_dir()], ["backgrounds"])

    @unittest.skipUnless(shutil.which("fc-list"), "sem fontconfig")
    def test_fonts_installed(self):
        installed = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
        families = {name for line in installed.splitlines() for name in line.split(",")}
        for world in self.worlds.values():
            if world["ui-font"] not in families:
                self.skipTest(f"{world['name']}: ui-font {world['ui-font']!r} não instalada")

    def test_contrast(self):
        for world in self.worlds.values():
            colors = make_themes.palette(world)
            for surface in ("background", "darker_background"):
                ratio = make_themes.contrast(colors["foreground"], colors[surface])
                self.assertGreaterEqual(ratio, 7.0, f"{world['name']}: foreground on {surface} = {ratio:.2f}")


class Loops(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.script = root / "tools" / "make_loops.sh"
        self.script.parent.mkdir()
        shutil.copy(ROOT / "tools" / "make_loops.sh", self.script)
        self.world = root / "wallpapers" / "w"
        self.world.mkdir(parents=True)
        (self.world / "1-a.jpg").write_bytes(b"x")
        self.bin = root / "bin"
        self.bin.mkdir()

    def run_loops(self, path):
        return subprocess.run([shutil.which("bash"), str(self.script)], env={"PATH": path},
                              capture_output=True, text=True, timeout=30)

    def fake_ffmpeg(self, status):
        fake = self.bin / "ffmpeg"
        fake.write_text(f'#!/bin/sh\nfor out; do :; done\necho meio > "$out"\nexit {status}\n')
        fake.chmod(0o755)
        return self.run_loops(f"{self.bin}{os.pathsep}{os.environ['PATH']}")

    def test_ffmpeg_interrompido_nao_deixa_video_cortado(self):
        (self.world / "loops").mkdir()
        (self.world / "loops" / "1-a.mp4").write_bytes(b"bom")
        self.assertNotEqual(self.fake_ffmpeg(1).returncode, 0)
        self.assertEqual({p.name: p.read_bytes() for p in (self.world / "loops").iterdir()}, {"1-a.mp4": b"bom"})

    def test_sucesso_grava_so_o_video(self):
        r = self.fake_ffmpeg(0)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([p.name for p in (self.world / "loops").iterdir()], ["1-a.mp4"])

    def test_sobra_de_parcial_some_antes_de_codificar(self):
        loops = self.world / "loops"
        loops.mkdir()
        (loops / ".1-velho.123.partial.mp4").write_bytes(b"meio")
        (loops / ".meu.mp4").write_bytes(b"nao e do script")
        self.assertEqual(self.fake_ffmpeg(0).returncode, 0)
        self.assertEqual(sorted(p.name for p in loops.iterdir()), [".meu.mp4", "1-a.mp4"])

    def test_sem_ffmpeg_avisa_antes_de_criar_pasta(self):
        for tool in ("dirname", "basename", "ls", "grep", "head", "mkdir"):
            (self.bin / tool).symlink_to(shutil.which(tool))
        r = self.run_loops(str(self.bin))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("instale o ffmpeg", r.stderr)
        self.assertFalse((self.world / "loops").exists())


if __name__ == "__main__":
    unittest.main()
