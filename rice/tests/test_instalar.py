"""instalar: blocos do Hyprland, shell.json e Codex, sem tocar no resto do arquivo de ninguém."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "rice" / "tools" / "instalar.py"
sys.path.insert(0, str(SCRIPT.parent))
import instalar as inst  # noqa: E402

MAESTRO = "/home/x/.config/omarchy/rice/bin/rice-maestro"
MCP = "/home/x/.config/omarchy/rice/bin/rice-bots-mcp"
NOTIFY = [MAESTRO, "dizer", "--codex-json"]
TEXTOS = ["", "\n", "a\n", "a", "a\n\n", "a\r\n-- meu\r\n", "a\r\nb"]

BINDS = '''-- o.bind("SUPER + H", nil, "voxtype record toggle")

-- rice: Mission Control (also on DP-1's top-left hot corner).
o.bind("SUPER + GRAVE", "Visão geral das janelas", "omarchy-shell rice.overview toggle")

-- rice: fala com o Maestro (grava; de novo, para; o texto vai sozinho quando o superwhisper cola).
o.bind("SUPER + ALT + M", "Falar com o Maestro", os.getenv("HOME") .. "/.config/omarchy/rice/bin/rice-maestro falar")
o.bind("SUPER + SHIFT + R", "SSH", "alacritty -e ssh servidor")
'''


def mac() -> str:
    return (ROOT / "hypr" / "looknfeel.lua").read_text()


class Blocos(unittest.TestCase):
    def test_put_block_acrescenta_e_troca(self):
        um = inst.put_block("a\n", "x")
        self.assertEqual(um, f"a\n\n{inst.MARK_START}\nx\n{inst.MARK_END}\n")
        self.assertEqual(inst.put_block(um, "y"), f"a\n\n{inst.MARK_START}\ny\n{inst.MARK_END}\n")

    def test_put_block_troca_no_meio_sem_mexer_no_resto(self):
        antes = f"a\r\n{inst.MARK_START}\r\nvelho\r\n{inst.MARK_END}\r\n-- depois\r\nfim"
        self.assertEqual(inst.put_block(antes, "n1\nn2\n"),
                         f"a\r\n{inst.MARK_START}\r\nn1\r\nn2\r\n{inst.MARK_END}\r\n-- depois\r\nfim")

    def test_put_block_idempotente(self):
        for t in TEXTOS:
            um = inst.put_block(t, "x\ny\n")
            self.assertEqual(inst.put_block(um, "x\ny\n"), um, repr(t))

    def test_drop_block_volta_ao_original(self):
        for t in TEXTOS:
            self.assertEqual(inst.drop_block(inst.put_block(t, "x")), t, repr(t))
            self.assertEqual(inst.drop_block(t), t, repr(t))

    def test_marcadores_quebrados_dao_erro(self):
        s, e = inst.MARK_START + "\n", inst.MARK_END + "\n"
        for t in (s + "meu\n", e + "meu\n", e + s, s + e + s + e, s + s + e):
            for f in (lambda x: inst.put_block(x, "y"), inst.drop_block, inst.drop_legacy):
                with self.assertRaises(ValueError, msg=repr(t)):
                    f(t)


class Legado(unittest.TestCase):
    def test_tira_as_binds_do_rice(self):
        saida = inst.drop_legacy(BINDS)
        self.assertEqual(saida, '-- o.bind("SUPER + H", nil, "voxtype record toggle")\n\n\n'
                                'o.bind("SUPER + SHIFT + R", "SSH", "alacritty -e ssh servidor")\n')
        self.assertEqual(inst.drop_legacy(saida), saida)

    def test_bind_propria_nas_mesmas_teclas_fica(self):
        t = ('-- rice: nota minha\no.bind("SUPER + GRAVE", "Meu", "rice-meu")\n'
             'o.bind("SUPER + ALT + M", "Música", "spotify")\n')
        self.assertEqual(inst.drop_legacy(t), t)

    def test_tira_o_trecho_mac(self):
        resto = "-- hl.config({})\r\n\r\n"
        t = resto + mac().replace("\n", "\r\n") + "-- meu"
        self.assertEqual(inst.drop_legacy(t), resto + "-- meu")

    def test_trecho_mac_mexido_fica_inteiro(self):
        t = mac().replace("speed = 1.8", "speed = 3")
        self.assertEqual(inst.drop_legacy(t), t)

    def test_nao_mexe_no_bloco_marcado(self):
        for corpo in (BINDS, mac()):
            t = inst.put_block("a\n", corpo)
            self.assertEqual(inst.drop_legacy(t), t)

    def test_corpos_do_repositorio(self):
        binds = (ROOT / "hypr" / "bindings.lua").read_text()
        self.assertIn('o.bind("SUPER + D", "Visão geral das janelas", "omarchy-shell rice.overview toggle")', binds)
        self.assertEqual(inst.drop_legacy(mac()), "")
        self.assertEqual(mac().count("hl.curve("), 3)
        self.assertEqual(mac().count("hl.animation("), 7)


class Entradas(unittest.TestCase):
    def config(self):
        return {"bar": {"layout": {"center": [{"id": "rice.island", "nome": "São"}], "left": ["omarchy.menu"]}},
                "plugins": [{"id": "rice.overview", "corners": 1}, "rice.desktop"]}

    def test_entry_set(self):
        c = self.config()
        self.assertEqual(inst.entry_set(c, "rice.overview", "corners", 2)["plugins"][0]["corners"], 2)
        novo = inst.entry_set(c, "rice.island", "corners", 2)
        self.assertEqual(novo["bar"]["layout"]["center"][0], {"id": "rice.island", "nome": "São", "corners": 2})
        self.assertEqual(c, self.config())  # não muda o que recebeu

    def test_texto_vira_objeto(self):
        novo = inst.entry_set(self.config(), "rice.desktop", "k", [1])
        self.assertEqual(novo["plugins"][1], {"id": "rice.desktop", "k": [1]})
        novo = inst.entry_set(self.config(), "omarchy.menu", "k", True)
        self.assertEqual(novo["bar"]["layout"]["left"], [{"id": "omarchy.menu", "k": True}])

    def test_entry_set_nao_cria(self):
        for c in (self.config(), {}, {"bar": {}}):
            self.assertEqual(inst.entry_set(c, "rice.nada", "k", 1), c)


class Codex(unittest.TestCase):
    BASE = ('# notify = ["comentado"]\nmodel = "m"\ninstrucoes = """\n[nao.tabela]\nnotify = 1\n"""\n\n'
            '# sobre o outro\n[mcp_servers.outro]\ncommand = "o"\nnotify = ["dentro"]\n')

    def add(self, t):
        return inst.codex_add(t, MCP, NOTIFY)

    def test_add(self):
        t, posto = self.add(self.BASE)
        d = tomllib.loads(t)
        self.assertTrue(posto)
        self.assertEqual(d["notify"], NOTIFY)
        self.assertEqual(d["mcp_servers"]["rice-bots"], {"command": MCP, "tool_timeout_sec": 960})
        self.assertEqual(d["mcp_servers"]["outro"], {"command": "o", "notify": ["dentro"]})

    def test_codex_notify_estrangeiro_fica(self):
        for notify in ('notify = ["outro"]\n', 'notify = [\n  "outro", # x\n]\n', 'notify = []\n'):
            t, posto = self.add(notify + self.BASE)
            self.assertFalse(posto)
            self.assertTrue(t.startswith(notify + self.BASE))
            self.assertIn("rice-bots", tomllib.loads(t)["mcp_servers"])
            self.assertEqual(inst.codex_remove(t), notify + self.BASE)

    def test_notify_nosso_antigo_de_varias_linhas_e_trocado(self):
        t, posto = self.add('notify = [\n  "/velho/rice/bin/rice-maestro",\n  "dizer",\n]\n[a]\nb = 1\n')
        self.assertTrue(posto)
        self.assertEqual(tomllib.loads(t)["notify"], NOTIFY)
        self.assertTrue(t.startswith("notify = [") and "\n[a]\nb = 1\n" in t)

    def test_codex_add_idempotente(self):
        for t in ["", "\n", "a = 1", self.BASE]:
            um = self.add(t)
            self.assertEqual(self.add(um[0]), um)

    def test_tabela_com_valores_do_usuario_fica(self):
        t = '[mcp_servers.rice-bots]\ncommand = "meu"\nenv = { A = "1" }\n'
        novo, _ = self.add(t)
        self.assertTrue(novo.endswith(t))
        self.assertEqual(novo.count("[mcp_servers.rice-bots]"), 1)

    def test_codex_remove(self):
        for t in ["", "a = 1", "a = 1\r\n", "[t]\na = 1", "a = 1\n\n# c\n[t]\nb = 2\n", self.BASE]:
            self.assertEqual(inst.codex_remove(self.add(t)[0]), t, repr(t))

    def test_remove_leva_subtabelas_e_deixa_as_vizinhas(self):
        t = ('[mcp_servers."rice-bots"]\ncommand = "/a/rice/bin/rice-bots-mcp"\n[mcp_servers.rice-bots.env]\nA = "1"\n\n'
             '# do próximo\n[x]\ny = 1\n')
        self.assertEqual(inst.codex_remove(t), "\n# do próximo\n[x]\ny = 1\n")

    def test_recusa_o_que_nao_sabe_editar(self):
        for t in ("a = [\n", "mcp_servers = {}\n"):
            with self.assertRaises(ValueError, msg=t):
                self.add(t)
        with self.assertRaises(ValueError):
            inst.codex_remove('mcp_servers.rice-bots.command = "/a/rice/bin/rice-bots-mcp"\n')

    def test_rice_bots_de_outro_programa_fica(self):
        for t in ('[mcp_servers.rice-bots]\ncommand = "meu"\n', '[mcp_servers.rice-bots]\nurl = "http://x"\n'):
            self.assertTrue(self.add(t)[0].endswith(t))
            self.assertEqual(inst.codex_remove(t), t)

    def test_rice_bots_nosso_de_outro_lugar_e_atualizado(self):
        t = '[mcp_servers.rice-bots]\r\nenv = { A = "1" }\r\ncommand = "/a/rice/bin/rice-bots-mcp"\r\n[x]\r\ny = 1\r\n'
        self.assertEqual(self.add(t)[0].split("\r\n", 1)[1], t.replace("/a/rice/bin/rice-bots-mcp", MCP))


class Pasta(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)

    def arquivo(self, nome, texto):
        p = self.dir / nome
        p.write_bytes(texto.encode())
        return p

    def backups(self):
        return sorted(self.dir.glob("*.bak.*"))



class Cli(Pasta):
    def test_hypr_grava_com_backup_e_mantem_o_modo(self):
        alvo = self.arquivo("b.lua", "a\r\n")
        alvo.chmod(0o640)
        corpo = self.arquivo("corpo", "x\n")
        self.assertEqual(self.run_cli("hypr-put", alvo, corpo).returncode, 0)
        self.assertEqual(alvo.read_bytes(), inst.put_block("a\r\n", "x").encode())
        self.assertEqual(alvo.stat().st_mode & 0o777, 0o640)
        self.assertEqual([b.read_bytes() for b in self.backups()], [b"a\r\n"])
        self.assertEqual(self.backups()[0].stat().st_mode & 0o777, 0o640)
        self.run_cli("hypr-put", alvo, corpo)
        self.assertEqual(len(self.backups()), 1)  # nada mudou, nada gravado
        self.assertEqual(self.run_cli("hypr-drop", alvo).returncode, 0)
        self.assertEqual(alvo.read_bytes(), b"a\r\n")

    def test_dois_backups_no_mesmo_segundo(self):
        alvo = self.arquivo("b.lua", "um\n")
        with mock.patch.object(inst.time, "strftime", return_value="T"):
            inst.gravar(alvo, "dois\n", b"um\n")
            inst.gravar(alvo, "tres\n", b"dois\n")
        self.assertEqual([b.read_text() for b in self.backups()], ["um\n", "dois\n"])

    def test_link_continua_link(self):
        real = self.arquivo("real.lua", "a\n")
        link = self.dir / "link.lua"
        link.symlink_to(real)
        self.run_cli("hypr-put", link, self.arquivo("corpo", "x\n"))
        self.assertTrue(link.is_symlink())
        self.assertIn(inst.MARK_START, real.read_text())

    def test_marcador_sem_fim_nao_grava(self):
        texto = inst.MARK_START + "\nmeu\n"
        alvo = self.arquivo("b.lua", texto)
        for args in (("hypr-put", alvo, self.arquivo("corpo", "x")), ("hypr-drop", alvo), ("hypr-legacy", alvo)):
            r = self.run_cli(*args)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("nada foi mudado", r.stderr)
        self.assertEqual(alvo.read_text(), texto)
        self.assertEqual(self.backups(), [])

    def test_arquivo_que_falta(self):
        falta = self.dir / "sub" / "x"
        for args in (("hypr-drop", falta), ("hypr-legacy", falta), ("codex-remove", falta)):
            self.assertEqual(self.run_cli(*args).returncode, 0)
        self.assertNotEqual(self.run_cli("entry-set", falta, "a", "k", "1").returncode, 0)
        self.assertFalse(falta.parent.exists())
        self.assertEqual(self.run_cli("codex-add", falta, MCP, *NOTIFY).returncode, 0)
        self.assertEqual(tomllib.loads(falta.read_text())["notify"], NOTIFY)

    def test_entry_set(self):
        texto = '{\n  "plugins": [\n    "rice.desktop"\n  ],\n  "n": "São"\n}\n'
        alvo = self.arquivo("shell.json", texto)
        self.assertEqual(self.run_cli("entry-set", alvo, "rice.nada", "k", "1").returncode, 0)
        self.assertEqual((alvo.read_text(), self.backups()), (texto, []))
        self.assertEqual(self.run_cli("entry-set", alvo, "rice.desktop", "k", '"v"').returncode, 0)
        self.assertEqual(alvo.read_text(), '{\n  "plugins": [\n    {\n      "id": "rice.desktop",\n'
                                           '      "k": "v"\n    }\n  ],\n  "n": "São"\n}\n')
        ruim = self.arquivo("ruim.json", "{nao")
        self.assertNotEqual(self.run_cli("entry-set", ruim, "a", "k", "1").returncode, 0)
        self.assertEqual(ruim.read_text(), "{nao")

    def test_codex(self):
        alvo = self.arquivo("config.toml", 'notify = ["outro"]\n')
        r = self.run_cli("codex-add", alvo, MCP, *NOTIFY)
        self.assertEqual(r.returncode, 0)
        self.assertIn("notify", r.stderr)
        self.assertEqual(self.run_cli("codex-remove", alvo).returncode, 0)
        self.assertEqual(alvo.read_text(), 'notify = ["outro"]\n')
        ruim = self.arquivo("ruim.toml", "a = [\n")
        self.assertNotEqual(self.run_cli("codex-add", ruim, MCP, *NOTIFY).returncode, 0)
        self.assertEqual(ruim.read_text(), "a = [\n")


class Revisao(Pasta):
    def shell(self, texto, *args):
        alvo = self.arquivo("shell.json", texto)
        return alvo, self.run_cli("entry-set", alvo, "a", "k", "1", *args)

    def recusa(self, r, alvo, texto):
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("nada foi mudado", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(alvo.read_bytes(), texto.encode())
        self.assertEqual(self.backups(), [])

    def test_json_que_perderia_dados_nao_grava(self):
        for extra in ('"x": 1, "x": 2', '"x": {"y": 1, "y": 1}', '"x": 0.1000000000000000000001', '"x": 1e400',
                      '"x": 12345678901234567.5'):
            texto = '{"plugins": ["a"], %s}' % extra
            alvo, r = self.shell(texto)
            self.recusa(r, alvo, texto)

    def test_numeros_que_voltam_iguais_passam(self):
        alvo, r = self.shell('{"plugins": ["a"], "x": [1.50, 1e2, 0.86, -0.0, 123456789012345678901]}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(alvo.read_text())["x"], [1.5, 100.0, 0.86, 0.0, 123456789012345678901])

    def test_tipos_errados_no_shell_json(self):
        for texto in ('[]', 'null', '{"bar": null}', '{"bar": []}', '{"plugins": null}', '{"plugins": {}}',
                      '{"bar": {"layout": null}}', '{"bar": {"layout": {"left": null}}}',
                      '{"bar": {"layout": {"left": "a"}}}'):
            alvo, r = self.shell(texto)
            self.recusa(r, alvo, texto)

    def test_entry_get(self):
        texto = '{"plugins": ["s", {"id": "p", "n": "São"}], "bar": {"layout": {"left": [{"id": "b"}]}}}'
        alvo = self.arquivo("shell.json", texto)
        for nome, entrada in (("s", "s"), ("p", {"id": "p", "n": "São"}), ("b", {"id": "b"})):
            r = self.run_cli("entry-get", alvo, nome)
            self.assertEqual((r.returncode, json.loads(r.stdout)), (0, entrada))
        r = self.run_cli("entry-get", alvo, "nada")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (3, "", ""))
        self.assertEqual(self.run_cli("entry-get", self.dir / "falta", "s").returncode, 1)
        self.assertEqual((alvo.read_text(), self.backups()), (texto, []))

    def test_comentario_rice_do_usuario_fica(self):
        bind = sorted(inst.LEGACY_BINDS)[0] + "\n"
        for nota in ("-- rice: minha nota\n", inst.LEGACY_BINDS[bind.strip()] + "\n-- rice: minha nota\n"):
            self.assertEqual(inst.drop_legacy(nota + bind), nota)

    def test_arquivo_mudou_no_meio_nao_grava(self):
        alvo = self.arquivo("b.lua", inst.put_block("a\n", "x"))

        def outro_salva(texto):
            alvo.write_text("do editor\n")
            return "novo\n"

        with mock.patch.object(inst, "drop_block", outro_salva), self.assertRaises(ValueError):
            inst.run("hypr-drop", alvo, [])
        self.assertEqual(alvo.read_text(), "do editor\n")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["b.lua"])

    def test_cr_solto_no_fim_volta_igual(self):
        for t in ("a\r", "\r", "a\n\r", "a\r\nb\r"):
            um = inst.put_block(t, "x")
            self.assertEqual(inst.put_block(um, "x"), um, repr(t))
            self.assertEqual(inst.drop_block(um), t, repr(t))

    def test_so_quebra_em_n(self):
        for sep in ("\u2028", "\x0b", "\x0c", "\x85"):
            t = f"-- a{sep}{inst.MARK_END}\n"
            self.assertEqual(inst.drop_block(inst.put_block(t, "x")), t, repr(sep))
            self.assertIn(f"b{sep}c", inst.put_block("", f"b{sep}c"))
        t = '# c\u2028[lixo\n[t]\na = "\u2028\x85"\n'
        self.assertEqual(inst.codex_remove(inst.codex_add(t, MCP, NOTIFY)[0]), t)

    def test_nan_no_config_toml(self):
        t = "a = nan\nb = [inf, -nan]\n"
        novo, posto = inst.codex_add(t, MCP, NOTIFY)
        self.assertTrue(posto)
        self.assertEqual(inst.codex_remove(novo), t)

    def test_nosso_e_so_o_do_rice(self):
        t = 'notify = ["/x/meu-rice/bin/rice-maestro"]\n'
        novo, posto = inst.codex_add(t, MCP, NOTIFY)
        self.assertFalse(posto)
        self.assertTrue(novo.startswith(t))

    def test_notify_nosso_personalizado_fica(self):
        t = f'notify = ["{MAESTRO}", "dizer", "--codex-json", "--meu"]\n'
        novo, posto = inst.codex_add(t, MCP, NOTIFY)
        self.assertTrue(posto)
        self.assertTrue(novo.startswith(t))

    def test_corpo_lido_como_utf8(self):
        alvo = self.arquivo("b.lua", "")
        r = subprocess.run([sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
                            str(SCRIPT), "hypr-put", str(alvo), str(self.arquivo("corpo", "-- São\n"))],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_return_no_fim_recusa(self):
        for texto in ("return\n", "local M = {}\nreturn M -- fim\n\n-- c\n--[[\nx\n]]\n",
                      "return {\n  a = 1,\n}\n"):
            alvo = self.arquivo("b.lua", texto)
            r = self.run_cli("hypr-put", alvo, self.arquivo("corpo", "x()"))
            self.recusa(r, alvo, texto)
            self.assertIn("return", r.stderr)
        for texto in ("function f()\nreturn 1\nend\n", "local function f()\n  return 1\nend\n", "-- return\n"):
            self.assertIn("x()", inst.put_block(texto, "x()"))

    def test_fsync_antes_de_trocar(self):
        ordem = []
        troca = os.replace
        with mock.patch.object(inst.os, "fsync", lambda fd: ordem.append("fsync")), \
                mock.patch.object(inst.os, "replace", lambda a, b: (ordem.append("replace"), troca(a, b))):
            inst.gravar(self.dir / "novo", "x\n", None)
        self.assertEqual(ordem, ["fsync", "replace"])

    @unittest.skipUnless(shutil.which("luac"), "sem luac")
    def test_corpos_sao_lua_valido(self):
        for nome in ("bindings.lua", "looknfeel.lua"):
            r = subprocess.run(["luac", "-p", str(ROOT / "hypr" / nome)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
