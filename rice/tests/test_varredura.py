import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "varredura.sh"
CHAVE = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
MAC = "02:ab:cd:00:00:07"
UUID = "1234abcd-0000-4000-8000-00000000beef"


class Varredura(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.repo, bin_, casa, rede = base / "repo", base / "bin", base / "casa", base / "net"
        self.perfil = base / "perfil"
        for d in (self.repo, bin_, casa / ".ssh", rede / "eth0", rede / "lo", self.perfil):
            d.mkdir(parents=True)
        (rede / "eth0" / "address").write_text(MAC + "\n")
        (rede / "lo" / "address").write_text("00:00:00:00:00:00\n")
        (casa / ".ssh" / "config").write_text(
            "Host a\n  HostName servidorfalso\n  User usuariofalso\nHost *\n  HostName=*.curinga\n  User git\n")
        nmcli = f'case "$*" in *TYPE,NAME*) echo "802-11-wireless:RedeFalsa";; *"-f UUID"*) echo {UUID};; esac'
        for nome, corpo in (("nmcli", nmcli), ("ip", ":")):
            (bin_ / nome).write_text(f"#!/bin/sh\n{corpo}\n")
            (bin_ / nome).chmod(0o755)
        self.casa, self.bin = str(casa), bin_
        self.env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "USER": "fulano",
                    "HOME": self.casa, "RICE_PERFIL": str(self.perfil), "RICE_SYS_NET": str(rede),
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://github.com/fulano99/x.git")
        (self.repo / "limpo.txt").write_text(
            "nada aqui\nhttps://github.com/fulano99/x\nPrivate" "Key = (guardada)\n00:00:00:00:00:00\ngit *.curinga\n")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], env=self.env, check=True)

    def varrer(self, *args):
        return subprocess.run(["bash", str(SCRIPT), *args], cwd=self.repo, env=self.env, capture_output=True, text=True,
                              timeout=60)

    def test_achados_sem_mostrar_o_valor(self):
        (self.perfil / "varredura.txt").write_text("Segredinho\n\n")
        linhas = ["ok", CHAVE, f"cd {self.casa}/x", "ssid RedeFalsa", "Private" "Key = " + "a" * 43 + "=",
                  f"mac {MAC.upper()}", f"id {UUID}", "ssh servidorfalso", "ssh usuariofalso@x", "o segredinho.",
                  "eu sou Fulano", "segredinhos usuariofalso2"]
        nome = "sujo: com espaço.txt"
        (self.repo / nome).write_text("\n".join(linhas) + "\n")
        r = self.varrer()
        self.assertEqual(r.returncode, 1, r.stderr)
        tipos = ["chave-privada", "home", "rede", "token", "mac", "uuid", "ssh", "ssh", "privado", "usuario"]
        for n, tipo in enumerate(tipos, 2):
            self.assertIn(f"{nome}:{n}: {tipo}\n", r.stdout)
        self.assertNotIn(f"{nome}:12:", r.stdout)
        self.assertNotIn("limpo.txt", r.stdout)
        for valor in ("OPENSSH", self.casa, "RedeFalsa", MAC.upper(), UUID, "servidorfalso", "egredinho"):
            self.assertNotIn(valor, r.stdout + r.stderr)

    def test_nomes_de_arquivo(self):
        nomes = ["foto-fulano.txt", "RedeFalsa.conf", "servidorfalso.pub"]
        for nome in nomes + ["zz.txt"]:
            (self.repo / nome).write_text("nada\n")
        (self.repo / "RedeFalsa.conf").write_text("ssh servidorfalso\n")
        r = self.varrer()
        self.assertEqual(r.returncode, 1, r.stderr)
        lista = subprocess.run(["git", "-C", str(self.repo), "ls-files", "-co", "--exclude-standard"],
                               env=self.env, capture_output=True, text=True).stdout.splitlines()
        for nome, tipo in zip(nomes, ("usuario", "rede", "ssh")):
            self.assertIn(f"nome-de-arquivo: {tipo} (arquivo nº {lista.index(nome) + 1} de git ls-files)\n", r.stdout)
        self.assertIn(f"arquivo nº {lista.index('RedeFalsa.conf') + 1} de git ls-files:1: ssh\n", r.stdout)
        for valor in nomes + ["fulano", "RedeFalsa", "servidorfalso"]:
            self.assertNotIn(valor, r.stdout + r.stderr)

    def escrever(self, nome, texto):
        (self.repo / nome).write_text(texto)

    def test_falha_fechada(self):
        self.escrever("fechado.txt", "x\n")
        (self.repo / "fechado.txt").chmod(0)
        r = self.varrer()
        self.assertEqual(r.returncode, 2, "arquivo ilegível: " + r.stdout)
        self.assertIn("varredura:", r.stderr)
        (self.repo / "fechado.txt").unlink()
        for programa, corpo in (("nmcli", "exit 8"), ("grep", "exit 2")):
            falso = self.bin / programa
            antes = falso.read_text() if falso.exists() else None
            falso.write_text(f"#!/bin/sh\n{corpo}\n")
            falso.chmod(0o755)
            r = self.varrer()
            self.assertEqual(r.returncode, 2, f"{programa}: {r.stdout}{r.stderr}")
            self.assertIn("varredura:", r.stderr)
            falso.write_text(antes) if antes else falso.unlink()

    def test_lista_privada_com_crlf_e_espacos(self):
        (self.perfil / "varredura.txt").write_bytes(b"  Segredinho \t\r\n\r\n")
        self.escrever("a.txt", "um segredinho aqui\n")
        r = self.varrer()
        self.assertEqual((r.returncode, r.stdout), (1, "a.txt:1: privado\n"), r.stderr)

    def test_padroes_de_segredo(self):
        chave = "a" * 43 + "="
        linhas = ["sk-" + "ant-api03_" + "a" * 20, "github_" + "pat_" + "a" * 22, "gh" + "s_" + "a" * 20,
                  "AKIA" + "ABCD1234EFGH5678", "tskey" + "-auth-kABC123-def456", "Preshared" "Key = " + chave,
                  "private" "-key=" + chave, "preshared" "-key = " + chave, "xox" + "b-1"]
        self.escrever("t.txt", "\n".join(linhas) + "\n")
        self.escrever("u.txt", "task-abcdefghij-klmnopqrst-uvwx\n")
        r = self.varrer()
        self.assertCountEqual(r.stdout.splitlines(), [f"t.txt:{n}: token" for n in range(1, len(linhas) + 1)], r.stderr)

    def test_indice_e_link(self):
        self.escrever("a.txt", "ssh servidorfalso\n")
        self.git("add", "a.txt")
        self.escrever("a.txt", "limpo\n")
        os.symlink("/srv/RedeFalsa/x", self.repo / "atalho")
        r = self.varrer()
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(sorted(r.stdout.splitlines()), ["a.txt:1: ssh", "atalho:1: rede"])

    def commit(self, mensagem, autor="ninguem <n@users.noreply.github.com>"):
        self.git("add", "-A")
        self.git("-c", "user.name=ci", "-c", "user.email=ci@users.noreply.github.com",
                 "commit", "-qm", mensagem, f"--author={autor}")
        return subprocess.run(["git", "-C", str(self.repo), "rev-parse", "--short", "HEAD"], env=self.env,
                              capture_output=True, text=True).stdout.strip()

    def test_historico(self):
        self.escrever("a.txt", "ssh servidorfalso\n")
        self.escrever("RedeFalsa.conf", "x\n")
        um = self.commit("um")
        (self.repo / "a.txt").unlink()
        (self.repo / "RedeFalsa.conf").unlink()
        dois = self.commit("sobre usuariofalso", "Fulano <f@users.noreply.github.com>")
        self.assertEqual(self.varrer().returncode, 0)
        r = self.varrer("--historico")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(f"{um}:a.txt:1: ssh\n", r.stdout)
        self.assertIn(f"{um}: nome-de-arquivo: rede (arquivo nº 1 de git ls-tree -r {um})\n", r.stdout)
        self.assertRegex(r.stdout, f"{dois}:\\(commit\\):\\d+: usuario\n")
        self.assertRegex(r.stdout, f"{dois}:\\(commit\\):\\d+: ssh\n")
        for valor in ("RedeFalsa", "servidorfalso", "usuariofalso", "Fulano"):
            self.assertNotIn(valor, r.stdout + r.stderr)

    def test_historico_limpo_com_o_dono_como_autor(self):
        self.commit("um", "fulano99 <1+fulano99@users.noreply.github.com>")
        r = self.varrer("--historico")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_utf16(self):
        (self.repo / "com-bom.txt").write_bytes("olá mundo".encode("utf-16"))
        (self.repo / "sem-bom.txt").write_bytes("hello world".encode("utf-16-le"))
        r = self.varrer()
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(sorted(r.stdout.splitlines()), ["com-bom.txt: utf-16", "sem-bom.txt: utf-16"])

    def test_dono_igual_ao_usuario(self):
        self.env["USER"] = "fulano99"
        self.escrever("a.txt", "https://github.com/fulano99/x\n1+fulano99@users.noreply.github.com\n"
                               "fulano99@users.noreply.github.com\ncd /srv/fulano99\n")
        r = self.varrer()
        self.assertEqual(r.stdout, "a.txt:4: usuario\n", r.stderr)

    def test_email_generico(self):
        ruins = ["ana" + "@" + "empresa.com.br", "x.y+z" + "@" + "mail.net"]
        bons = ["a@users.noreply.github.com", "noreply@anthropic.com", "a@example.org", "a@x.test",
                "a@x.exemplo", "a@x.invalid", "a@localhost", "git@github.com:x/y.git", "@media print"]
        self.escrever("a.txt", "\n".join(ruins + bons) + "\n")
        r = self.varrer()
        self.assertEqual(r.stdout.splitlines(), ["a.txt:1: email", "a.txt:2: email"], r.stderr)

    def test_binario_so_acha_email_em_trecho_legivel(self):
        fim = "@" + "empresa.com.br"
        # acasos de bytes comprimidos: trecho curto, TLD com dígito, domínio de uma ou duas letras
        a = b"a" + b"@"
        acaso = [a + b"bcd.ef", b"xxxxxxxx " + a + b"bc.de xxxxxxxx", b"xxxxxxxx " + a + b"bcd.e1 xxxxxxxx"]
        (self.repo / "acaso.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00" + b"\x01".join(acaso) + b"\x00\xff\xd9")
        self.assertEqual(self.varrer().stdout, "")
        for nome, cabeca in (("c.jpg", b"\xff\xd8\xff\xfe\x00\x20"), ("p.png", b"\x89PNG\r\n\x1a\n\x00\x00tEXtAuthor\x00"),
                             ("v.mp4", b"\x00\x00\x00\x18ftypmp42\x00")):
            (self.repo / nome).write_bytes(cabeca + b"Artist ana" + fim.encode() + b"\x00\xff")
        (self.perfil / "varredura.txt").write_text("Segredinho\n")
        (self.repo / "s.jpg").write_bytes(b"\xff\xd8\x00\x01Segredinho\x02\xff")
        self.commit("um")
        for args in ((), ("--historico",)):
            r = self.varrer(*args)
            self.assertEqual(r.returncode, 1, r.stderr)
            achados = sorted({re.sub(r"^[0-9a-f]+:|:\d+(?=: )", "", linha) for linha in r.stdout.splitlines()})
            self.assertEqual(achados, ["c.jpg: email", "p.png: email", "s.jpg: privado", "v.mp4: email"], r.stderr)
        for nome in ("c.jpg", "p.png", "v.mp4", "s.jpg"):
            (self.repo / nome).unlink()
        self.commit("dois")
        r = self.varrer("--historico")
        self.assertRegex(r.stdout, "[0-9a-f]+:c.jpg:\\d+: email\n")

    def test_email_em_binario_seguido_de_digito_ou_byte_de_tamanho(self):
        fim = b"@" + b"empresa.com"
        for n, depois in enumerate((b"5", b"$", b"\x07")):
            (self.repo / f"{n}.jpg").write_bytes(b"\x00Artist: ana" + fim + depois + b"\x00\xff")
        r = self.varrer()
        self.assertCountEqual(r.stdout.splitlines(), [f"{n}.jpg:1: email" for n in range(3)], r.stderr)

    def test_chave_com_sublinhado_e_json_escapado(self):
        chave = "a" * 43 + "="
        linhas = ["private" "_key = " + chave, "PRESHARED" "_KEY=" + chave,
                  '"{\\"p' 'sk\\": \\"senha do wifi\\"}"', '"{\\"Private' 'Key\\": \\"' + chave + '\\"}"']
        self.escrever("t.txt", "\n".join(linhas) + "\n")
        self.escrever("u.txt", '"{\\"p' 'sk\\": \\"$SENHA_DO_WIFI\\"}"\n')
        r = self.varrer()
        self.assertCountEqual(r.stdout.splitlines(), [f"t.txt:{n}: token" for n in range(1, 5)], r.stderr)

    def test_nome_de_arquivo_nao_forja_linha_nem_pinta_o_terminal(self):
        self.escrever("a\nb.txt:9: token\x1b[31m\tx", "ssh servidorfalso\n")
        r = self.varrer()
        self.assertEqual(r.stdout, "a?b.txt:9: token?[31m?x:1: ssh\n", r.stderr)

    def test_codificacao_da_lista_privada(self):
        self.escrever("a.txt", "um segredinho aqui\n")
        lista = self.perfil / "varredura.txt"
        lista.write_bytes(b"\xef\xbb\xbfSegredinho\n")
        r = self.varrer()
        self.assertEqual((r.returncode, r.stdout), (1, "a.txt:1: privado\n"), r.stderr)
        for ruim in ("Segredinho\n".encode("utf-16"), "Segredinho\n".encode("utf-16-le"), b"\xfe\xff\x30\x42",
                     b"outra\nSegre\x00dinho\n",
                     "Segredão\n".encode("latin-1")):
            lista.write_bytes(ruim)
            r = self.varrer()
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertNotIn("egre", r.stderr)

    def test_pasta_ilegivel_nao_passa(self):
        pasta = self.repo / "fechada"
        pasta.mkdir()
        (pasta / "x").write_text("x\n")
        pasta.chmod(0)
        self.addCleanup(pasta.chmod, 0o755)
        r = self.varrer()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn("fechada", r.stderr)

    def test_historico_de_clone_raso_nao_passa(self):
        self.commit("um")
        self.commit_vazio()
        raso = self.repo.parent / "raso"
        subprocess.run(["git", "clone", "-q", "--depth=1", f"file://{self.repo}", str(raso)], env=self.env, check=True)
        self.repo = raso
        self.git("remote", "set-url", "origin", "https://github.com/fulano99/x.git")
        self.assertEqual(self.varrer().returncode, 0)
        self.assertEqual(self.varrer("--historico").returncode, 2)

    def commit_vazio(self):
        self.git("-c", "user.name=ci", "-c", "user.email=ci@users.noreply.github.com", "commit", "-qm", "v",
                 "--allow-empty")

    def test_nmcli_nao_vaza_no_erro(self):
        (self.bin / "nmcli").write_text("#!/bin/sh\necho 'conexao RedeFalsa quebrada' >&2\nexit 8\n")
        r = self.varrer()
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("RedeFalsa", r.stderr)

    def test_nomes_de_chave_com_caixa_tab_aspas_e_json(self):
        chave = "a" * 43 + "="
        linhas = ["private" "key = " + chave, "PRESHARED" "KEY\t=\t" + chave, "Private" 'Key = "' + chave + '"',
                  '{"private' '-key": "' + chave + '"}', "Private" "Key='" + chave + "'",
                  "p" "sk=" + "senha-do-wifi", '"p' 'sk": "senha do wifi"', "P" "SK\t= 'senha1234'"]
        self.escrever("t.txt", "\n".join(linhas) + "\n")
        r = self.varrer()
        self.assertCountEqual(r.stdout.splitlines(), [f"t.txt:{n}: token" for n in range(1, len(linhas) + 1)], r.stderr)

    def test_grep_do_usuario_que_falha_nao_passa(self):
        self.escrever("a.txt", "eu sou Fulano\n")
        falso = self.bin / "grep"
        falso.write_text(f'#!/bin/sh\n[ "$1" = -qiF ] && exit 2\nexec {shutil.which("grep")} "$@"\n')
        falso.chmod(0o755)
        r = self.varrer()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_nome_que_parece_opcao_e_impresso(self):
        self.escrever("-n", "ssh servidorfalso\n")
        self.assertEqual(self.varrer().stdout, "-n:1: ssh\n")

    def test_limpo(self):
        r = self.varrer()
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertIn("aviso", r.stderr)  # sem e-mail global e sem lista: o e-mail não é procurado
        (self.perfil / "varredura.txt").write_text("outracoisa\n")
        self.assertNotIn("aviso", self.varrer().stderr)

    def test_fora_de_um_repositorio_nao_passa(self):
        self.repo = self.repo.parent
        self.assertEqual(self.varrer().returncode, 2)


if __name__ == "__main__":
    unittest.main()
