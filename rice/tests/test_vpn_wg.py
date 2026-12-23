import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from botlib.vpn import nmlib, wg  # noqa: E402
from vpn_fakes import Fakes  # noqa: E402

loader = importlib.machinery.SourceFileLoader("rice_vpn", str(HERE.parent / "bin" / "rice-vpn"))
spec = importlib.util.spec_from_loader("rice_vpn", loader)
rice_vpn = importlib.util.module_from_spec(spec)
loader.exec_module(rice_vpn)

KEY = "qEZikORBjnbTI8HvzUJRKOw0Cf6+m8Fsx6eVQCg0GX4="
SCALARS = "10.9.0.2/32\nfd00::2/128\n10.9.0.1\n\n1420\nyes\n0\n"
PEERS = f"{KEY} allowed-ips=10.9.0.0/24;10.8.0.0/24 endpoint=198.51.100.7\\:51820 persistent-keepalive=25\n"
NAME = "VPN Exemplo ção"


class WireGuard(unittest.TestCase):
    def setUp(self):
        self.f = Fakes()
        self.f.answers([
            [f"nmcli -g ipv4.addresses,ipv6.addresses,ipv4.dns,ipv6.dns,wireguard.mtu,connection.autoconnect,"
             f"wireguard.private-key-flags connection show id {NAME}", SCALARS, 0],
            [f"nmcli -g wireguard.peers connection show id {NAME}", PEERS, 0],
        ])
        self.env = mock.patch.dict(os.environ, {"PATH": self.f.env()["PATH"], "FAKE_VPN_DIR": str(self.f.dir)})
        self.env.start()
        self.edits = []
        self.patch = mock.patch.object(nmlib, "editar", lambda nome, fn: self.edits.append((nome, fn)) or {"ok": True, "erro": ""})
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.env.stop()
        self.f.close()

    def test_campos(self):
        self.assertEqual(wg.campos(NAME), {
            "servidor": "198.51.100.7:51820", "endereco": "10.9.0.2/32, fd00::2/128", "dns": "10.9.0.1",
            "rotas": "10.9.0.0/24, 10.8.0.0/24", "chave_servidor": KEY, "keepalive": "25", "mtu": "1420",
            "ligar_sozinha": True, "chave_guardada": True, "peers_extras": 0})

    def test_mudar_dns_goes_to_nmcli_by_family(self):
        self.assertTrue(wg.mudar(NAME, "dns", "1.1.1.1, 2606:4700::1111")["ok"])
        self.assertIn(["nmcli", "connection", "modify", "id", NAME, "ipv4.dns", "1.1.1.1", "ipv6.dns", "2606:4700::1111"],
                      self.f.calls())

    def test_mudar_servidor_edits_the_peer_through_libnm(self):
        self.assertTrue(wg.mudar(NAME, "servidor", "203.0.113.9:51820")["ok"])
        self.assertEqual([e[0] for e in self.edits], [NAME])
        self.assertFalse([c for c in self.f.calls() if "modify" in c])

    def test_unknown_or_bad_field_never_runs_anything(self):
        self.assertFalse(wg.mudar(NAME, "cor", "azul")["ok"])
        self.assertFalse(wg.mudar(NAME, "keepalive", "muito")["ok"])
        self.assertFalse(wg.mudar(NAME, "servidor", "sem porta")["ok"])
        self.assertEqual(self.edits, [])
        self.assertFalse([c for c in self.f.calls() if "modify" in c])

    def test_texto_hides_the_private_key(self):
        text = wg.texto(NAME)
        self.assertIn("PrivateKey = (guardada)", text)
        self.assertIn("Endpoint = 198.51.100.7:51820", text)
        self.assertEqual(wg.parse_text(text)["dns"], "10.9.0.1")

    def test_aplicar_broken_text_changes_nothing(self):
        self.assertFalse(wg.aplicar(NAME, "[Interfase]\nAddress = 1\n")["ok"])
        self.assertEqual(self.edits, [])
        self.assertFalse([c for c in self.f.calls() if "modify" in c])

    def test_aplicar_saves_every_change_at_once(self):
        text = wg.texto(NAME).replace("DNS = 10.9.0.1", "DNS = 9.9.9.9").replace("198.51.100.7:51820", "203.0.113.9:51820")
        self.assertTrue(wg.aplicar(NAME, text)["ok"])
        self.assertEqual(len(self.edits), 1)  # uma gravação só: o NM aceita tudo ou nada
        self.assertFalse([c for c in self.f.calls() if "modify" in c])

    def test_aplicar_unchanged_text_saves_nothing(self):
        self.assertTrue(wg.aplicar(NAME, wg.texto(NAME))["ok"])
        self.assertEqual(self.edits, [])

    def test_errors_never_repeat_what_the_line_holds(self):
        secret = "SEGREDOabcdefghijklmnopqrstuvwxyz0123456789A="
        for bad in (f"[Interface]\nPrivateKey: {secret}\n[Peer]\n", f"PrivateKey = {secret}\n[Interface]\n",
                    f"[Interface]\nPrivateKey = {secret}\nFoo = {secret}\n[Peer]\n"):
            erro = wg.aplicar(NAME, bad)["erro"]
            self.assertTrue(erro)
            self.assertNotIn(secret, erro)

    def test_segredo_nao_vai_para_argv(self):
        secret = "aGVsbG8gdGhpcyBpcyBhIHRlc3Qga2V5IGZvciB3Zz0="
        with mock.patch("sys.stdin", io.StringIO(secret + "\n")), redirect_stdout(io.StringIO()) as out:
            rice_vpn.main(["segredo", NAME, "private-key"])
        self.assertTrue(json.loads(out.getvalue())["ok"])
        self.assertEqual(len(self.edits), 1)
        self.assertFalse(any(secret in " ".join(c) for c in self.f.calls()))


if __name__ == "__main__":
    unittest.main()


class EditorWaits(unittest.TestCase):
    def test_each_editor_is_started_so_that_it_waits(self):
        self.assertEqual(rice_vpn.editor_argv("code", "/r/a.conf"), ["code", "--wait", "/r/a.conf"])
        self.assertEqual(rice_vpn.editor_argv("nvim", "/r/a.conf"), ["xdg-terminal-exec", "--", "nvim", "/r/a.conf"])
        self.assertEqual(rice_vpn.editor_argv("plain", "/r/a.conf"), ["omarchy-launch-editor", "--inline", "/r/a.conf"])
