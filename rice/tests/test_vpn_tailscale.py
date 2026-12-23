import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from botlib.vpn import tailscale  # noqa: E402
from vpn_fakes import Fakes  # noqa: E402

STATUS = (HERE / "fixtures" / "vpn" / "tailscale-status.json").read_text()
PREFS_OK = json.dumps({"OperatorUser": "user"})


class Tailscale(unittest.TestCase):
    def setUp(self):
        self.f = Fakes(("tailscale",))
        (self.f.dir / "bin" / "python3").symlink_to(sys.executable)  # o PATH do teste é só esta pasta
        self.env = mock.patch.dict(os.environ, {"PATH": str(self.f.dir / "bin"), "FAKE_VPN_DIR": str(self.f.dir),
                                                "USER": "user"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.f.close()

    def test_not_installed(self):
        (self.f.dir / "bin" / "tailscale").unlink()
        self.assertEqual(tailscale.estado()["falta"], "instalar")

    def test_service_down(self):
        self.f.answers([["tailscale status", "failed to connect to local tailscaled; it doesn't appear to be running\n", 0]])
        got = tailscale.estado()
        self.assertEqual((got["instalado"], got["servico"], got["falta"]), (True, False, "servico"))

    def test_no_operator(self):
        self.f.answers([["tailscale status", STATUS, 0], ["tailscale debug prefs", json.dumps({"OperatorUser": ""}), 0]])
        self.assertEqual(tailscale.estado()["falta"], "operador")

    def test_needs_login(self):
        self.f.answers([["tailscale status", json.dumps({"BackendState": "NeedsLogin"}), 0],
                        ["tailscale debug prefs", PREFS_OK, 0]])
        got = tailscale.estado()
        self.assertEqual((got["falta"], got["logado"], got["ligado"]), ("entrar", False, False))

    def test_running(self):
        self.f.answers([["tailscale status", STATUS, 0], ["tailscale debug prefs", PREFS_OK, 0]])
        got = tailscale.estado()
        self.assertEqual((got["falta"], got["ligado"], got["saida"], got["saidas"]), ("", True, "servidor-casa", ["servidor-casa"]))
        self.assertEqual(got["aparelhos"][0], {"nome": "notebook", "ip": "100.64.0.1", "online": True})
        self.assertEqual(len(got["aparelhos"]), 3)

    def test_exit_node_none(self):
        self.assertTrue(tailscale.saida("-")["ok"])
        self.assertIn(["tailscale", "set", "--exit-node="], self.f.calls())

    def test_entrar_gives_up_when_no_url_comes(self):
        (self.f.dir / "bin" / "tailscale").write_text("#!/bin/sh\nsleep 30\n")
        import time
        start = time.monotonic()
        got = tailscale.entrar(prazo=1)
        self.assertLess(time.monotonic() - start, 5)
        self.assertFalse(got["ok"])

    def test_access_denied_is_operator_hint(self):
        self.f.answers([["tailscale up", "Access denied: checkprefs access denied\n", 1]])
        self.assertEqual(tailscale.ligar(), {"ok": False, "erro": "Access denied: checkprefs access denied", "falta": "operador"})


if __name__ == "__main__":
    unittest.main()
