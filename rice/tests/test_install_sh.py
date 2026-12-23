"""install.sh num HOME temporário, com um PATH que só tem os fakes e ferramentas comuns.

Nada daqui alcança o shell, o Hyprland, o pacman ou os agentes de verdade: comando sem fake não existe."""
import json
import os
import pty
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FAKES = Path(__file__).resolve().parent / "fakes" / "bin"
FERRAMENTAS = ("bash cat chmod cmp cp cut date diff dirname env find grep head id jq ln ls mkdir mktemp mv "
               "readlink rm rmdir sed sort stat tail touch tr").split()
PLUGINS = ["rice-island", "rice-desktop", "rice-hotcorners", "rice-overview", "rice-windowcontrols"]
IDS = [p.replace("-", ".", 1) for p in PLUGINS]
MARCA = "-- >>> rice-omarchy"
RELOGIO = {"id": "omarchy.clock", "format": "dddd HH:mm", "verticalFormat": "HH\n\u2014\nmm"}
SHELL = {"version": 1,
         "bar": {"position": "top", "layout": {"left": [{"id": "omarchy.menu"}], "centerBegin": [],
                                               "center": [RELOGIO, {"id": "meu.widget"}], "centerEnd": [],
                                               "right": [{"id": "omarchy.tray"}], "tray": []}},
         "dock": {"pinned": ["folio"]}, "plugins": [{"id": "meu.plugin", "x": 1}]}
BINDS = "-- meus atalhos\no.bind('SUPER + X')"  # sem quebra no fim, de propósito
LOOK = "-- meu visual\r\n"


def cantos(monitor=""):
    """O padrão não leva nome de saída (vale no monitor principal); com nome é o de uma versão antiga."""
    lado = f"{monitor}:" if monitor else ""
    return {f"{lado}top-left": "overview", f"{lado}bottom-left": "desktop"}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(self.assentar)
        self.tmp = Path(tmp.name)
        self.home, self.fake, self.bin = self.tmp / "home", self.tmp / "fake", self.tmp / "bin"
        self.clone = ROOT
        self.cfg, self.hypr = self.home / ".config/omarchy", self.home / ".config/hypr"
        self.perfil = self.home / ".config/rice-omarchy"
        self.estado = self.home / ".local/state/rice"
        for d in (self.cfg, self.hypr, self.fake, self.bin, self.tmp / "run", self.tmp / "tmp"):
            d.mkdir(parents=True)
        for nome in FERRAMENTAS:
            (self.bin / nome).symlink_to(shutil.which(nome))
        (self.hypr / "hyprland.lua").write_text("require('bindings')\n")
        (self.hypr / "bindings.lua").write_bytes(BINDS.encode())
        (self.hypr / "looknfeel.lua").write_bytes(LOOK.encode())
        (self.cfg / "shell.json").write_text(json.dumps(SHELL, indent=2, ensure_ascii=False) + "\n")
        self.tema("tokyo-night")
        self.env = {"HOME": str(self.home), "PATH": f"{FAKES}:{self.bin}", "LANG": "C.UTF-8",
                    "TMPDIR": str(self.tmp / "tmp"), "XDG_CONFIG_HOME": str(self.home / ".config"),
                    "XDG_STATE_HOME": str(self.home / ".local/state"), "XDG_RUNTIME_DIR": str(self.tmp / "run"),
                    "PYTHONDONTWRITEBYTECODE": "1", "FAKE_DIR": str(self.fake), "FAKE_PYTHON": sys.executable,
                    "FAKE_SLEEP": shutil.which("sleep")}

    def assentar(self):
        """Espera o shell de mentira acabar de gravar."""
        for _ in range(200):
            if not list(self.fake.glob("gravando-*")):
                return
            time.sleep(0.01)
        self.fail("o shell de mentira não parou de gravar")

    def comando(self, args):
        return [shutil.which("bash"), str(self.clone / "install.sh"), *args]

    def rodar(self, *args, sai=0, **fake):
        """Sem terminal nenhum: sessão nova e entrada vazia."""
        r = subprocess.run(self.comando(args), env={**self.env, **fake}, stdin=subprocess.DEVNULL, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True, timeout=60,
                           cwd=self.tmp)
        self.assentar()
        if sai is not None:
            self.assertEqual(r.returncode == 0, sai == 0, r.stdout)
        return r.stdout

    def instalar(self, *args, **fake):
        return self.rodar("--yes", "--mundo", "rice-vidro", *args, **fake)

    def no_terminal(self, respostas, *args):
        """Num terminal de mentira, com as respostas já digitadas."""
        mestre, escravo = pty.openpty()
        p = subprocess.Popen([shutil.which("setsid"), "--ctty", "--wait", *self.comando(args)], env=self.env,
                             stdin=escravo, stdout=escravo, stderr=escravo, cwd=self.tmp)
        os.close(escravo)
        os.write(mestre, "".join(r + "\n" for r in respostas).encode())
        saida = []

        def ler():
            try:
                while pedaco := os.read(mestre, 4096):
                    saida.append(pedaco)
            except OSError:  # o outro lado fechou
                pass
        leitor = threading.Thread(target=ler)
        leitor.start()
        codigo = p.wait(timeout=60)
        leitor.join(5)
        os.close(mestre)
        self.assentar()
        texto = b"".join(saida).decode(errors="replace")
        self.assertEqual(codigo, 0, texto)
        return texto

    def tema(self, nome=None):
        arquivo = self.home / ".local/state/omarchy/current/theme.name"
        if nome:
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(nome + "\n")
        return arquivo.read_text().strip()

    def log(self):
        return (self.fake / "log").read_text().splitlines()

    def shell(self):
        return json.loads((self.cfg / "shell.json").read_text())

    def entrada(self, id_):
        s = self.shell()
        return next((e for l in (*s["bar"]["layout"].values(), s["plugins"]) for e in l if e["id"] == id_), None)

    def foto(self):
        """Tudo o que há no HOME: links pelo alvo, arquivos pelo conteúdo."""
        return {str(p.relative_to(self.home)): str(p.readlink()) if p.is_symlink() else p.read_bytes()
                for p in self.home.rglob("*") if p.is_symlink() or p.is_file()}

    def backups(self):
        return sorted(str(p.relative_to(self.home)) for p in self.home.rglob("*.bak.*"))

    def conferir_instalado(self):
        self.assertEqual((self.cfg / "rice").resolve(), self.clone / "rice")
        self.assertTrue((self.cfg / "rice").is_symlink())
        for p in PLUGINS:
            self.assertEqual((self.cfg / "plugins" / p).readlink(), self.clone / "plugins" / p)
        for arquivo in ("bindings.lua", "looknfeel.lua"):
            self.assertEqual((self.hypr / arquivo).read_text().count(MARCA), 1)
        self.assertIn('"SUPER + D"', (self.hypr / "bindings.lua").read_text())
        self.assertNotIn("GRAVE", (self.hypr / "bindings.lua").read_text())
        layout = self.shell()["bar"]["layout"]
        self.assertEqual([e["id"] for e in layout["center"]], ["meu.widget", "rice.island"])
        self.assertIn("rice.windowcontrols", [e["id"] for e in layout["right"]])
        self.assertEqual(self.entrada("rice.island"), {"id": "rice.island"})  # sem cidade: valem as do elsewhen
        self.assertEqual(self.entrada("rice.hotcorners")["corners"], cantos())
        self.assertEqual(self.entrada("rice.desktop")["monitor"], "")
        self.assertIsNotNone(self.entrada("rice.overview"))
        self.assertEqual(self.entrada("meu.plugin"), {"id": "meu.plugin", "x": 1})
        self.assertEqual(self.tema(), "rice-vidro")


class Instalar(Base):
    def test_instala_e_liga(self):
        saida = self.instalar()
        self.conferir_instalado()
        self.assertEqual((self.perfil / "bots.toml").read_bytes(), (ROOT / "bots.exemplo.toml").read_bytes())
        self.assertEqual((self.perfil / "perfil.toml").read_bytes(), (ROOT / "perfil.exemplo.toml").read_bytes())
        self.assertEqual(self.perfil.stat().st_mode & 0o777, 0o700)
        log = self.log()
        rescan = log.index("omarchy shell shell rescanPlugins")
        liga = [i for i, l in enumerate(log) if l.startswith("omarchy plugin enable")]
        self.assertEqual(len(liga), 5)
        self.assertLess(rescan, liga[0])
        self.assertTrue(all(log[i].endswith("[link]") for i in liga))
        self.assertEqual(log[-2:], ["omarchy restart shell", "omarchy install dictation superwhisper"])
        # agentes pelo caminho do link, que não tem os espaços nem o lugar do clone
        hooks = (self.home / ".claude/settings.json").read_text()
        self.assertIn(f"python3 {self.cfg}/rice/adapters/claude/hook.py", hooks)
        self.assertTrue((self.home / ".codex/hooks.json").exists())
        self.assertTrue((self.home / ".gemini/config/hooks.json").exists())
        self.assertTrue((self.home / ".config/opencode/plugins/rice-island.js").is_file())
        self.assertIn(f"claude mcp add -s user rice-bots -- {self.cfg}/rice/bin/rice-bots-mcp", log)
        codex = (self.home / ".codex/config.toml").read_text()
        self.assertIn(f'notify = ["{self.cfg}/rice/bin/rice-maestro", "dizer", "--codex-json"]', codex)
        self.assertIn(f'command = "{self.cfg}/rice/bin/rice-bots-mcp"', codex)
        pacotes = [l for l in (ROOT / "pacotes.txt").read_text().split("\n") if l and l[0] != "#"]
        self.assertIn("omarchy pkg add " + " ".join(pacotes), log)
        self.assertIn("Backups", saida)
        self.assertNotIn("Agentes que", saida)

    def test_segunda_vez_igual(self):
        self.instalar()
        antes = self.foto()
        self.instalar()
        self.assertEqual(self.foto(), antes)  # nem arquivo mudado nem backup novo

    def test_sem_mundo_nao_troca_o_tema_escolhido_depois(self):
        self.instalar()
        self.tema("rice-bonde")
        self.rodar("--yes")
        self.assertEqual(self.tema(), "rice-bonde")

    def test_pasta_real_vai_para_backup(self):
        (self.cfg / "rice").mkdir()
        (self.cfg / "rice/x").write_text("meu")
        velho = self.cfg / "plugins/rice-island"
        velho.mkdir(parents=True)
        shutil.copy(ROOT / "plugins/rice-island/manifest.json", velho)
        (velho / "y").write_text("meu")
        gancho = self.cfg / "hooks/theme-set.d/10-owe-sync"
        gancho.parent.mkdir(parents=True)
        gancho.write_text("do Omarchy")
        self.instalar()
        self.conferir_instalado()
        self.assertEqual([p.read_text() for p in self.cfg.glob("rice.bak.*/x")], ["meu"])
        self.assertEqual([p.read_text() for p in self.cfg.glob("rice-island.bak.*/y")], ["meu"])
        # ao lado dos plugins o backup seria um segundo rice.island
        self.assertEqual(sorted(p.name for p in (self.cfg / "plugins").iterdir()), sorted(PLUGINS))
        self.rodar("--uninstall", "--yes")
        self.assertEqual({p.name: p.read_text() for p in gancho.parent.iterdir()}, {"10-owe-sync": "do Omarchy"})

    def test_atalho_antigo_no_bloco_e_trocado(self):
        self.instalar()
        binds = self.hypr / "bindings.lua"
        novo = binds.read_text()
        binds.write_text(novo.replace("SUPER + D", "SUPER + GRAVE"))
        self.instalar()
        self.assertEqual(binds.read_text(), novo)

    def test_bots_do_usuario_mesmo_de_dentro_da_pasta_que_sai(self):
        (self.cfg / "rice").mkdir()
        (self.cfg / "rice/bots.toml").write_text("# meus bots\n")
        self.instalar("--bots", str(self.cfg / "rice/bots.toml"))
        self.assertEqual((self.perfil / "bots.toml").read_text(), "# meus bots\n")

    def test_erro_do_hyprland_desfaz(self):
        saida = self.instalar(sai=1, FAKE_HYPR_ERR_BLOCO="erro na linha 3")
        self.assertEqual((self.hypr / "bindings.lua").read_bytes(), BINDS.encode())
        self.assertEqual((self.hypr / "looknfeel.lua").read_bytes(), LOOK.encode())
        self.assertEqual(self.log()[-1], "hyprctl reload")
        for trecho in ("erro na linha 3", "Parou em", "Já feito", "Backups", "bindings.lua.bak."):
            self.assertIn(trecho, saida)

    def test_ctrl_c_duas_vezes_ainda_desfaz(self):
        """O primeiro no meio do passo do Hyprland, o segundo no meio da volta dos arquivos."""
        (self.bin / "cmp").unlink()
        (self.bin / "cmp").write_text(f'#!/usr/bin/env bash\nkill -INT 0\nexec {shutil.which("cmp")} "$@"\n')
        (self.bin / "cmp").chmod(0o755)
        saida = self.instalar(sai=1, FAKE_CTRL_C="1")
        self.assertEqual((self.hypr / "bindings.lua").read_bytes(), BINDS.encode())
        self.assertEqual((self.hypr / "looknfeel.lua").read_bytes(), LOOK.encode())
        self.assertIn("Parou em: Hyprland", saida)

    def test_erro_que_ja_havia_no_hyprland_para_antes_de_mexer(self):
        antes = self.foto()
        saida = self.instalar(sai=1, FAKE_HYPR_ERR="erro")
        self.assertIn("erro", saida)
        self.assertEqual(self.foto(), antes)

    def test_perfil_nao_e_sobrescrito(self):
        self.perfil.mkdir()
        (self.perfil / "perfil.toml").write_text('cofre = "X"\nmonitor_principal = "HDMI-A-1"\n')
        self.instalar()
        self.assertEqual((self.perfil / "perfil.toml").read_text(), 'cofre = "X"\nmonitor_principal = "HDMI-A-1"\n')
        self.assertEqual(self.entrada("rice.desktop")["monitor"], "HDMI-A-1")
        self.assertEqual(self.entrada("rice.hotcorners")["corners"], cantos())

    def test_so_os_cantos_do_padrao_antigo_mudam(self):
        self.instalar()
        dois = {"DP-1:top-left": "overview", "HDMI-A-1:bottom-left": "desktop"}
        for antes, depois in ((cantos("HDMI-A-1"), cantos()), ({"top-left": "overview"},) * 2, (dois,) * 2, ({},) * 2,
                              ({**cantos(), "top-right": "settings"},) * 2,
                              ({**cantos("HDMI-A-1"), "DP-1:top-left": "settings"},) * 2):
            s = self.shell()
            next(e for e in s["plugins"] if e["id"] == "rice.hotcorners")["corners"] = antes
            (self.cfg / "shell.json").write_text(json.dumps(s, indent=2))
            time.sleep(0.1)  # o shell de mentira vê a edição
            self.instalar()
            self.assertEqual(self.entrada("rice.hotcorners")["corners"], depois)

    def test_tema_gerado_que_muda_ganha_backup_e_e_reaplicado(self):
        self.instalar()
        meu = self.cfg / "themes/rice-vidro/backgrounds/minha.jpg"
        meu.parent.mkdir()
        meu.write_text("foto")
        self.rodar("--yes", FAKE_TEMA="novo")
        self.assertEqual([p.read_text() for p in self.cfg.glob("rice-vidro.bak.*/backgrounds/minha.jpg")], ["foto"])
        self.assertEqual(self.log().count("omarchy theme set rice-vidro"), 2)

    def test_gerador_de_temas_que_falha_nao_deixa_copias(self):
        self.instalar()
        antes = self.foto()
        self.rodar("--yes", sai=1, FAKE_TEMA_FALHA="1")
        self.assertEqual(self.foto(), antes)

    def test_backups_no_resumo_com_as_pastas_em_links(self):
        for pasta in (self.cfg, self.hypr):
            pasta.rename(self.tmp / pasta.name)
            pasta.symlink_to(self.tmp / pasta.name)
        for args in ((), ("--uninstall",)):
            saida = self.instalar(*args)
            for arquivo in ("shell.json.bak.", "bindings.lua.bak."):
                self.assertIn(arquivo, saida.split("Backups desta vez")[1].split("Ficou")[0])

    def test_clone_com_espacos(self):
        self.clone = self.tmp / "meu clone $x"
        shutil.copytree(ROOT, self.clone, ignore=shutil.ignore_patterns(".git", "wallpapers", "__pycache__", "tests"))
        self.instalar()
        self.conferir_instalado()
        for agente in (".claude/settings.json", ".codex/hooks.json"):
            self.assertNotIn("meu clone", (self.home / agente).read_text())
        self.rodar("--uninstall", "--yes")
        self.assertFalse((self.cfg / "rice").is_symlink())

    def test_clone_no_lugar_de_um_link_e_recusado(self):
        self.clone = self.cfg / "rice"
        (self.clone / "rice").mkdir(parents=True)
        shutil.copy(ROOT / "install.sh", self.clone)
        shutil.copy(ROOT / "rice/worlds.toml", self.clone / "rice")
        self.assertIn("outra pasta", self.instalar(sai=1))
        self.assertEqual(self.backups(), [])

    def test_opcoes_erradas_param_antes(self):
        antes = self.foto()
        self.rodar("--mundo", "marte", sai=1)
        self.rodar("--bots", "nao-existe.toml", sai=1)
        self.rodar("--mundo", sai=1)
        self.rodar("--quebra", sai=1)
        self.instalar(sai=1, FAKE_VERSAO="4.5.9-1")
        self.assertEqual(self.foto(), antes)


class Escolhas(Base):
    """O que o usuário mudou depois da primeira instalação fica."""

    def gravar_shell(self, s):
        (self.cfg / "shell.json").write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n")
        time.sleep(0.1)  # o shell de mentira vê a edição

    def test_barra(self):
        sem_relogio = json.loads(json.dumps(SHELL))
        sem_relogio["bar"]["layout"]["center"].pop(0)
        self.gravar_shell(sem_relogio)
        self.instalar()
        s = self.shell()
        s["plugins"] = [e for e in s["plugins"] if e["id"] != "rice.desktop"]
        s["bar"]["layout"]["right"] = [{"id": "omarchy.tray"}]
        s["bar"]["layout"]["center"] = [{"id": "omarchy.clock"}]  # sem a ilha
        self.gravar_shell(s)
        saida = self.instalar()
        self.assertEqual(self.shell(), s)
        self.assertIn("omarchy plugin enable rice.island center", saida)

    def test_plugin_de_uma_versao_nova_entra_uma_vez(self):
        self.instalar()
        ligados = self.estado / "instalador/ligados"
        ligados.write_text(ligados.read_text().replace("rice.overview\n", ""))
        s = self.shell()
        s["plugins"] = [e for e in s["plugins"] if e["id"] not in ("rice.overview", "rice.desktop")]
        self.gravar_shell(s)
        self.instalar()
        self.assertIsNotNone(self.entrada("rice.overview"))
        self.assertIsNone(self.entrada("rice.desktop"))

    def test_desinstalar_esquece_as_escolhas(self):
        self.instalar()
        self.rodar("--uninstall", "--yes")
        self.assertFalse((self.estado / "instalador").exists())
        self.instalar()
        self.conferir_instalado()

    def test_mais_de_um_relogio(self):
        s = json.loads(json.dumps(SHELL))
        s["bar"]["layout"]["left"].append({"id": "omarchy.clock"})
        self.gravar_shell(s)
        saida = self.instalar()
        self.assertIn("mais de um relógio", saida)
        self.assertEqual(self.shell()["bar"]["layout"]["left"], s["bar"]["layout"]["left"])
        self.assertEqual(self.shell()["bar"]["layout"]["center"][0], RELOGIO)

    def test_barra_na_lateral_fica_com_o_relogio(self):
        for lado in ("left", "right"):
            with self.subTest(lado):
                s = json.loads(json.dumps(SHELL))
                s["bar"]["position"] = lado
                self.gravar_shell(s)
                saida = self.instalar()
                self.assertEqual(self.shell()["bar"]["layout"]["center"][0], RELOGIO)
                self.assertIn("em cima ou embaixo", saida.split("Ficou pendente")[1])
                self.rodar("--uninstall", "--yes")
                self.assertEqual(self.shell(), s)

    def test_relogio_posto_pelo_usuario_nao_ganha_as_opcoes_antigas(self):
        self.instalar()
        s = self.shell()
        s["bar"]["layout"]["right"].append({"id": "omarchy.clock"})
        self.gravar_shell(s)
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.entrada("omarchy.clock"), {"id": "omarchy.clock"})

    def mcp(self, claude, codex):
        (self.home / ".claude.json").write_text(json.dumps({"mcpServers": {"rice-bots": {"command": claude}}}))
        (self.home / ".codex").mkdir()
        (self.home / ".codex/config.toml").write_text(f'[mcp_servers.rice-bots]\ncommand = "{codex}"\nenv = {{ A = "1" }}\n')

    def lidos(self):
        return (json.loads((self.home / ".claude.json").read_text())["mcpServers"].get("rice-bots", {}).get("command"),
                tomllib.loads((self.home / ".codex/config.toml").read_text()).get("mcp_servers", {}).get("rice-bots"))

    def test_rice_bots_de_outro_programa(self):
        self.mcp("/opt/meu-servidor", "/opt/meu-servidor")
        saida = self.instalar()
        dele = ("/opt/meu-servidor", {"command": "/opt/meu-servidor", "env": {"A": "1"}})
        self.assertEqual(self.lidos(), dele)
        self.assertEqual(saida.split("Ficou pendente")[1].count("/opt/meu-servidor"), 2)
        saida = self.rodar("--uninstall", "--yes")
        self.assertEqual(self.lidos(), dele)
        self.assertEqual(saida.split("Ficou no lugar")[1].count("/opt/meu-servidor"), 2)

    def test_rice_bots_nosso_de_outro_lugar_e_atualizado(self):
        self.mcp("/velho/rice/bin/rice-bots-mcp", "/velho/rice/bin/rice-bots-mcp")
        saida = self.instalar()
        self.assertRegex(saida, r"sem env nem argumentos.*\.claude\.json\.bak\.\d")
        novo = f"{self.cfg}/rice/bin/rice-bots-mcp"
        self.assertEqual(self.lidos(), (novo, {"command": novo, "env": {"A": "1"}}))
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.lidos(), (None, None))

    def test_claude_com_outra_conta_em_uso(self):
        conta = self.home / "outra-conta"
        conta.mkdir()
        self.instalar(FAKE_CONTA=str(conta))
        self.assertIn("rice-bots", json.loads((self.home / ".claude.json").read_text())["mcpServers"])
        self.assertEqual(list(conta.iterdir()), [])


class Tropecos(Base):
    def test_sem_shell_rodando(self):
        antes = self.shell()
        saida = self.instalar(FAKE_SEM_SHELL="1")
        self.assertRegex(saida, r"(?s)Ficou pendente.*shell do Omarchy")
        self.assertEqual(self.shell(), antes)
        self.assertEqual((self.hypr / "bindings.lua").read_text().count(MARCA), 1)
        self.instalar()  # com o shell de volta, completa
        self.conferir_instalado()

    def test_shell_lento(self):
        self.instalar(FAKE_ATRASO="0.2")
        self.conferir_instalado()
        log = [l for l in self.log() if l.startswith(("omarchy plugin", "omarchy bar"))]
        self.assertEqual(len(log), 6)  # 5 plugins e o relógio: nada foi pedido duas vezes
        self.rodar("--uninstall", "--yes", FAKE_ATRASO="0.2")
        self.assertEqual(self.shell(), SHELL)

    def test_shell_que_faz_mas_responde_tarde(self):
        self.instalar(FAKE_DEMORA="1")
        self.conferir_instalado()
        self.rodar("--uninstall", "--yes", FAKE_DEMORA="1")
        self.assertEqual(self.shell(), SHELL)

    def test_shell_json_vazio_e_como_se_nao_houvesse(self):
        (self.cfg / "shell.json").write_text("\n")
        self.instalar()
        for id_ in IDS:
            self.assertIsNotNone(self.entrada(id_), id_)

    def test_shell_json_sem_versao(self):
        (self.cfg / "shell.json").write_text('{"bar": {}}')
        saida = self.instalar()
        self.assertIn('"version": 1', saida.split("Ficou pendente")[1])
        self.assertEqual((self.cfg / "shell.json").read_text(), '{"bar": {}}')
        self.assertFalse([l for l in self.log() if l.startswith("omarchy plugin")])

    def test_shell_que_grava_por_cima(self):
        self.perfil.mkdir()
        (self.perfil / "perfil.toml").write_text('monitor_principal = "DP-1"\n')
        self.instalar(FAKE_ATROPELA="1")
        self.assertEqual(self.entrada("rice.desktop")["monitor"], "DP-1")
        self.assertEqual(self.entrada("rice.hotcorners")["corners"], cantos())

    def test_sem_hyprland_rodando(self):
        saida = self.instalar(FAKE_SEM_HYPR="1")
        self.assertRegex(saida, r"(?s)Ficou pendente.*Hyprland")
        self.assertEqual((self.hypr / "bindings.lua").read_bytes(), BINDS.encode())

    def test_recusas_do_instalar_py(self):
        """Lua que acaba em return, TOML quebrado e shell.json ilegível: nada muda neles e o resumo diz o que fazer."""
        (self.hypr / "looknfeel.lua").write_text("return {}\n")
        (self.cfg / "shell.json").write_text("{quebrado")
        (self.home / ".codex").mkdir()
        (self.home / ".codex/config.toml").write_text("quebrado = [")
        saida = self.instalar()
        self.assertEqual((self.hypr / "looknfeel.lua").read_text(), "return {}\n")
        self.assertEqual((self.cfg / "shell.json").read_text(), "{quebrado")
        self.assertEqual((self.home / ".codex/config.toml").read_text(), "quebrado = [")
        self.assertEqual((self.hypr / "bindings.lua").read_text().count(MARCA), 1)
        pendente = saida.split("Ficou pendente")[1]
        for arquivo in ("looknfeel.lua", "shell.json", "config.toml"):
            self.assertIn(arquivo, pendente)
        self.assertNotIn("Traceback", saida)

    def test_sem_terminal_e_sem_yes_muda_menos(self):
        saida = self.rodar()
        for trecho in ("Sem terminal: sem cofre", "Sem terminal: o tema", "claude? Sem terminal", "pkg add'? Sem terminal"):
            self.assertIn(trecho, saida)
        log = self.log()
        self.assertFalse([l for l in log if re.match(r"omarchy (pkg|install|theme)|claude mcp add", l)])
        self.assertFalse((self.home / ".claude").exists())
        self.assertEqual(self.tema(), "tokyo-night")
        self.assertTrue((self.cfg / "rice").is_symlink())

    def test_pacotes_que_nao_entram_nao_param_o_resto(self):
        saida = self.instalar(FAKE_SEM_SUDO="1")
        self.assertRegex(saida, r"(?s)Ficou pendente.*networkmanager-openvpn")
        self.conferir_instalado()

    def interromper(self, ponto):
        """Um corte de energia depois do comando; rodar de novo completa, e desinstalar ainda devolve tudo."""
        self.rodar("--yes", "--mundo", "rice-vidro", sai=1, FAKE_MATAR=ponto)
        self.instalar()
        self.conferir_instalado()
        antes = self.foto()
        self.instalar()
        self.assertEqual(self.foto(), antes)
        self.rodar("--uninstall", "--yes")
        self.assertEqual((self.hypr / "bindings.lua").read_bytes(), BINDS.encode())
        self.assertEqual(self.shell(), SHELL)

    def test_interrompido_no_tema(self):
        self.interromper("theme set")

    def test_interrompido_nos_plugins(self):
        self.interromper("plugin enable rice.overview")

    def test_interrompido_no_relogio(self):
        self.interromper("plugin disable omarchy.clock")

    def test_interrompido_no_hyprland(self):
        self.interromper("hyprctl reload")

    def test_agente_que_falta_e_dito(self):
        fakes = self.tmp / "fakes"
        shutil.copytree(FAKES, fakes, symlinks=True)
        for a in ("codex", "opencode"):
            (fakes / a).unlink()
        self.env["PATH"] = f"{fakes}:{self.bin}"
        saida = self.instalar()
        self.assertRegex(saida.split("Ficou pendente")[1], r"Agentes que não achei: codex opencode\. .*install\.sh de novo")

    def test_notify_de_outro_programa_no_codex(self):
        conf = self.home / ".codex/config.toml"
        conf.parent.mkdir()
        conf.write_text('notify = ["meu-aviso"]\n')
        saida = self.instalar()
        self.assertTrue(conf.read_text().startswith('notify = ["meu-aviso"]\n'))
        self.assertIn("[mcp_servers.rice-bots]", conf.read_text())
        self.assertIn("notify", saida.split("Ficou pendente")[1])
        self.rodar("--uninstall", "--yes")
        self.assertEqual(conf.read_text(), 'notify = ["meu-aviso"]\n')

    def test_root_e_recusado(self):
        unshare = shutil.which("unshare")
        if not unshare or subprocess.run([unshare, "-r", "true"], capture_output=True).returncode:
            self.skipTest("sem user namespace")
        r = subprocess.run([unshare, "-r", *self.comando(["--yes"])], env=self.env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, start_new_session=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("root", r.stderr)


class Desinstalar(Base):
    def test_desinstalar_volta(self):
        for d in (".local/share/rice", "Bots"):
            (self.home / d).mkdir(parents=True)
            (self.home / d / "meu").write_text("x")
        self.instalar()
        (self.estado / "bots").mkdir()
        (self.estado / "bots/conversa").write_text("x")
        backups = self.backups()
        saida = self.rodar("--uninstall", "--yes")
        self.assertEqual((self.hypr / "bindings.lua").read_bytes(), BINDS.encode())
        self.assertEqual((self.hypr / "looknfeel.lua").read_bytes(), LOOK.encode())
        self.assertEqual(self.shell(), SHELL)  # o relógio volta ao lugar, com as opções dele
        self.assertEqual([p for p in self.home.rglob("*") if p.is_symlink()], [])
        self.assertEqual(self.tema(), "tokyo-night")
        self.assertNotIn("rice", (self.home / ".claude/settings.json").read_text())
        self.assertEqual((self.home / ".codex/config.toml").read_text(), "")
        log = self.log()
        self.assertIn("claude mcp remove -s user rice-bots", log)
        desliga = [l for l in log if l.startswith("omarchy plugin disable rice.")]
        self.assertEqual(len(desliga), 5)
        self.assertTrue(all(l.endswith("[link]") for l in desliga), desliga)  # antes de tirar os links
        # --yes não apaga nada do usuário, e o resumo diz o que ficou
        ficou = saida.split("Ficou no lugar")[1]
        for caminho in (self.perfil / "perfil.toml", self.perfil / "bots.toml", self.cfg / "themes/rice-vidro",
                        self.estado / "bots/conversa", self.home / ".local/share/rice/meu", self.home / "Bots/meu"):
            self.assertTrue(caminho.exists(), caminho)
        for trecho in (".config/rice-omarchy", "themes/rice-", ".local/state/rice", ".local/share/rice", "Bots", ".bak.",
                       "tailscale", "Superwhisper"):
            self.assertIn(trecho, ficou)
        self.assertEqual([b for b in backups if b not in self.backups()], [])
        depois = self.foto()
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.foto(), depois)

    def test_rice_feito_a_mao_nao_e_desinstalado(self):
        (self.cfg / "rice").mkdir()
        (self.home / ".claude").mkdir()
        (self.home / ".claude/settings.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": f"python3 {self.cfg}/rice/adapters/claude/hook.py"}]}]}}))
        antes = self.foto()
        self.assertIn("Não há o que desinstalar", self.rodar("--uninstall", "--yes"))
        self.assertEqual(self.foto(), antes)

    def test_link_de_outro_fica(self):
        self.instalar()
        outro = self.tmp / "outro"
        shutil.copytree(ROOT / "plugins/rice-overview", outro)
        link = self.cfg / "plugins/rice-overview"
        link.unlink()
        link.symlink_to(outro)
        saida = self.rodar("--uninstall", "--yes")
        self.assertEqual(link.readlink(), outro)
        self.assertIsNotNone(self.entrada("rice.overview"))  # o plugin é do outro: segue ligado
        self.assertIsNone(self.entrada("rice.island"))
        self.assertIn("rice-overview", saida.split("Ficou no lugar")[1])

    def test_instalado_por_outro_clone_nao_e_mexido(self):
        self.instalar()
        (self.cfg / "rice").unlink()
        (self.cfg / "rice").symlink_to(self.tmp / "outro-clone/rice")
        antes = self.foto()
        self.assertIn("outro-clone", self.rodar("--uninstall", "--yes", sai=1))
        self.assertEqual(self.foto(), antes)

    def test_relogio_que_nao_fomos_nos_que_tiramos_nao_volta(self):
        s = json.loads(json.dumps(SHELL))
        s["bar"]["layout"]["center"].pop(0)
        (self.cfg / "shell.json").write_text(json.dumps(s))
        self.instalar()
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.shell(), s)

    def test_relogio_que_o_usuario_pos_de_volta_fica(self):
        self.instalar()
        s = self.shell()
        s["bar"]["layout"]["right"].append({"id": "omarchy.clock"})
        s["bar"]["layout"]["center"].append({"id": "omarchy.clock"})
        (self.cfg / "shell.json").write_text(json.dumps(s))
        time.sleep(0.1)
        self.instalar()
        self.assertEqual(self.shell(), s)

    def test_sem_shell_o_resto_sai_e_rodar_de_novo_completa(self):
        self.instalar()
        saida = self.rodar("--uninstall", "--yes", FAKE_SEM_SHELL="1")
        self.assertIn("shell do Omarchy", saida.split("Ficou pendente")[1])
        self.assertFalse((self.cfg / "rice").is_symlink())
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.shell(), SHELL)

    def test_gancho_que_nao_saiu_sai_na_segunda_vez(self):
        self.instalar()
        conf = self.home / ".claude/settings.json"
        bom = conf.read_text()
        conf.write_text(bom + "}")
        self.assertIn("claude", self.rodar("--uninstall", "--yes").split("Ficou pendente")[1])
        conf.write_text(bom)
        self.rodar("--uninstall", "--yes")
        self.assertNotIn("rice", conf.read_text())
        self.assertFalse((self.estado / "instalador").exists())

    def test_instalacao_cortada_e_desinstalada_sem_shell(self):
        self.rodar("--yes", sai=1, FAKE_MATAR="plugin enable rice.overview")
        self.rodar("--uninstall", "--yes", FAKE_SEM_SHELL="1")
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.shell(), SHELL)
        self.assertFalse((self.estado / "instalador").exists())

    def test_ctrl_c_na_desinstalacao(self):
        """Em cada ponto, tanto instalar de novo quanto acabar de desinstalar funcionam."""
        for ponto in ("plugin disable rice.hotcorners", "plugin enable omarchy.clock"):
            with self.subTest(ponto):
                self.instalar()
                self.rodar("--uninstall", "--yes", sai=1, FAKE_CTRL_C_EM=ponto)
                self.rodar("--yes")
                self.conferir_instalado()
                self.rodar("--uninstall", "--yes", sai=1, FAKE_CTRL_C_EM=ponto)
                self.rodar("--uninstall", "--yes")
                self.assertEqual(self.shell(), SHELL)
                self.assertFalse((self.estado / "instalador").exists())

    def test_tema_anterior(self):
        """Volta ao tema de antes; um rice-* nunca é anotado como o de antes."""
        self.instalar()
        self.rodar("--yes", "--mundo", "bonde")
        self.assertEqual(self.tema(), "rice-bonde")
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.tema(), "tokyo-night")

    def test_tema_anterior_desconhecido_ou_sumido(self):
        for antes in ("rice-noren", "sumiu"):
            with self.subTest(antes):
                self.tema(antes)
                self.instalar()
                saida = self.rodar("--uninstall", "--yes")
                self.assertEqual(self.tema(), "rice-vidro")
                self.assertIn("omarchy theme set", saida.split("Ficou pendente")[1])

    def rice_a_mao_de_volta(self):
        """Desinstala com 'sim' ao Voltar, repõe os arquivos dos agentes e desinstala de novo: nada pode mudar."""
        agentes = {self.home / p: (self.home / p).read_bytes()
                   for p in (".claude.json", ".codex/config.toml", ".codex/hooks.json", ".gemini/config/hooks.json")}
        saida = self.no_terminal(["s", "", ""], "--uninstall")
        self.assertEqual((self.cfg / "rice/x").read_text(), "meu")
        for arquivo, conteudo in agentes.items():
            arquivo.write_bytes(conteudo)
        antes = self.foto()
        self.assertIn("Não há o que desinstalar", self.rodar("--uninstall", "--yes"))
        self.assertEqual(self.foto(), antes)
        self.assertNotIn("rode o --uninstall de novo", saida)
        return saida.split("Ficou pendente")[1]

    def test_rice_a_mao_de_volta_com_tema_pendente(self):
        (self.cfg / "rice").mkdir()
        (self.cfg / "rice/x").write_text("meu")
        self.tema("rice-noren")  # nenhum tema anterior anotado
        self.instalar()
        self.assertIn("omarchy theme set", self.rice_a_mao_de_volta())
        self.assertFalse((self.estado / "instalador").exists())

    def test_rice_a_mao_de_volta_com_agente_pendente(self):
        (self.cfg / "rice").mkdir()
        (self.cfg / "rice/x").write_text("meu")
        self.instalar()
        conf = self.home / ".claude/settings.json"
        conf.write_text(conf.read_text() + "}")
        self.assertIn("claude", self.rice_a_mao_de_volta())

    def test_tema_que_nao_e_do_rice_fica(self):
        self.instalar()
        self.tema("gruvbox")
        self.rodar("--uninstall", "--yes")
        self.assertEqual(self.tema(), "gruvbox")


class NoTerminal(Base):
    def test_perguntas(self):
        """pacotes, cofre (duas vezes: a pasta não existe), monitor, mundo, 4 agentes, voz."""
        saida = self.no_terminal(["n", "Notaz", 'Notas "da" casa', "HDMI-A-1", "3", "yes", "", "n", "Y", "n"])
        perfil = (self.perfil / "perfil.toml").read_text()
        pendente = saida.split("Ficou pendente")[1]
        self.assertIn('Notas "da" casa', pendente)
        self.assertRegex(pendente, r"Agentes que não liguei agora: codex agy\.")
        self.assertTrue((self.home / ".config/opencode/plugins/rice-island.js").is_file())
        self.assertIn('cofre = "Notas \\"da\\" casa"', perfil)
        self.assertIn('monitor_principal = "HDMI-A-1"', perfil)
        self.assertIn("DP-1", saida)
        self.assertEqual(self.tema(), "rice-painel")  # o terceiro do worlds.toml
        self.assertTrue((self.home / ".claude/settings.json").exists())
        self.assertFalse((self.home / ".codex").exists())
        self.assertFalse([l for l in self.log() if l.startswith(("omarchy pkg", "omarchy install"))])

    def cofre(self, *respostas):
        """Só as perguntas do cofre; Enter no resto."""
        saida = self.no_terminal(["", *respostas] + [""] * 7)
        return tomllib.loads((self.perfil / "perfil.toml").read_text())["cofre"], saida

    def test_cofre_que_existe_nao_e_perguntado_de_novo(self):
        (self.home / "Meu Cofre").mkdir()
        cofre, saida = self.cofre("~/Meu Cofre")
        self.assertEqual(cofre, "~/Meu Cofre")
        self.assertNotIn("não existe", saida)

    def test_cofre_corrigido_na_segunda(self):
        (self.home / "Notas").mkdir()
        cofre, saida = self.cofre("Notaz", "Notas")
        self.assertEqual(cofre, "Notas")  # relativo ao HOME, como o motor lê
        self.assertNotIn("Notaz", saida.split("Ficou pendente")[1])

    def test_enter_na_segunda_fica_com_a_pasta_nova(self):
        cofre, saida = self.cofre("Novo", "")
        self.assertEqual(cofre, "Novo")
        self.assertIn("Novo", saida.split("Ficou pendente")[1])

    def test_desinstalar_pergunta_antes_de_apagar(self):
        (self.cfg / "rice").mkdir()
        (self.cfg / "rice/x").write_text("meu")
        self.instalar()
        self.no_terminal(["", "", ""], "--uninstall")  # Enter em tudo: nada sai nem volta
        self.assertFalse((self.cfg / "rice").exists())
        self.assertTrue((self.cfg / "themes/rice-vidro").exists())
        self.instalar()
        self.no_terminal(["s", "s", ""], "--uninstall")  # volta a pasta, apaga os temas, Enter no perfil
        self.assertEqual((self.cfg / "rice/x").read_text(), "meu")
        self.assertEqual(list((self.cfg / "themes").iterdir()), [])
        self.assertTrue((self.perfil / "perfil.toml").exists())
        self.instalar()
        self.no_terminal(["", "", "s"], "--uninstall")
        self.assertFalse(self.perfil.exists())


class Paralelo(unittest.TestSuite):
    """Cada teste roda o instalador inteiro, no seu próprio HOME: em fila levariam uns dois minutos."""
    def run(self, result, debug=False):
        def um(teste):
            r = unittest.TestResult()
            teste.run(r)
            return teste, r
        with ThreadPoolExecutor(min(12, os.cpu_count() or 1)) as fila:
            for teste, r in fila.map(um, list(self)):
                result.startTest(teste)
                for nome in ("errors", "failures", "skipped"):
                    getattr(result, nome).extend((t, texto) for t, texto in getattr(r, nome))
                if r.wasSuccessful() and not r.skipped:
                    result.addSuccess(teste)
                result.stopTest(teste)
        return result


def load_tests(loader, _tests, _pattern):
    return Paralelo(t for classe in (Instalar, Escolhas, Tropecos, Desinstalar, NoTerminal)
                    for t in loader.loadTestsFromTestCase(classe))


if __name__ == "__main__":
    unittest.main()
