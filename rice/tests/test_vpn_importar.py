import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from botlib.vpn import importar, nmlib, ovpn  # noqa: E402
from vpn_fakes import Fakes  # noqa: E402

loader = importlib.machinery.SourceFileLoader("rice_vpn_i", str(HERE.parent / "bin" / "rice-vpn"))
spec = importlib.util.spec_from_loader("rice_vpn_i", loader)
rice_vpn = importlib.util.module_from_spec(spec)
loader.exec_module(rice_vpn)


class Import(unittest.TestCase):
    def setUp(self):
        self.f = Fakes()
        self.env = mock.patch.dict(os.environ, {"PATH": self.f.env()["PATH"], "FAKE_VPN_DIR": str(self.f.dir),
                                                "XDG_RUNTIME_DIR": str(self.f.dir)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.f.close()

    @unittest.skipUnless(importlib.util.find_spec("gi"), "precisa do PyGObject e do libnm")
    def test_flags_block_autoconnect(self):
        import gi
        gi.require_version("NM", "1.0")
        from gi.repository import NM
        self.assertTrue(importar.flags(NM) & NM.SettingsAddConnection2Flags.BLOCK_AUTOCONNECT)

    def test_free_name(self):
        self.assertEqual(importar.nome_livre("casa", ["casa", "casa 2", "x"]), "casa 3")
        self.assertEqual(importar.nome_livre("casa", []), "casa")

    def test_unknown_file_type(self):
        self.assertEqual(importar.de_arquivo("/tmp/notas.txt")["erro"], "Tipo não suportado: use .conf ou .ovpn.")

    def test_texto_temp_file_is_removed_even_on_error(self):
        seen = []
        run_dir = tempfile.mkdtemp()
        with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": run_dir}), \
                mock.patch.object(importar, "de_arquivo", lambda p, nome=None: seen.append(p) or {"ok": False, "erro": "x"}), \
                mock.patch("sys.stdin", io.StringIO("[Interface]\n")), redirect_stdout(io.StringIO()) as out:
            rice_vpn.main(["importar", "--texto", "wireguard"])
        self.assertFalse(json.loads(out.getvalue())["ok"])
        self.assertTrue(seen[0].endswith(".conf"))
        self.assertEqual(os.listdir(run_dir), [])

    def test_ovpn_aplicar_failed_import_keeps_the_old_one(self):
        with mock.patch.object(importar, "substituir", lambda nome, caminho: {"ok": False, "erro": "conf ruim"}):
            self.assertEqual(ovpn.aplicar("Escritório", "client\nremote x 1194\n")["erro"], "conf ruim")
        self.assertFalse([c for c in self.f.calls() if "delete" in c])

    def test_esquecer_one_argument(self):
        with redirect_stdout(io.StringIO()):
            rice_vpn.main(["esquecer", "VPN Exemplo ção"])
        self.assertIn(["nmcli", "connection", "delete", "id", "VPN Exemplo ção"], self.f.calls())

    def test_ovpn_campos_from_vpn_data(self):
        self.f.answers([["nmcli -g vpn.data,ipv4.dns,connection.autoconnect connection show id E",
                         "remote = vpn.exemplo.test:1194, username = user, password-flags = 0, "
                         "connection-type = password-tls\n8.8.8.8\nno\n", 0]])
        self.assertEqual(ovpn.campos("E"), {"servidor": "vpn.exemplo.test:1194", "usuario": "user", "dns": "8.8.8.8",
                                            "ligar_sozinha": False, "senha_guardada": True})

    def test_ovpn_servidor_goes_through_libnm(self):
        edits = []
        with mock.patch.object(nmlib, "editar", lambda nome, fn: edits.append(nome) or {"ok": True, "erro": ""}):
            self.assertTrue(ovpn.mudar("E", "servidor", "vpn2.exemplo.test:443")["ok"])
            self.assertFalse(ovpn.mudar("E", "porta", "1")["ok"])
        self.assertEqual(edits, ["E"])


if __name__ == "__main__":
    unittest.main()
