import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from botlib.vpn import nm  # noqa: E402
from vpn_fakes import Fakes  # noqa: E402

HERE = Path(__file__).resolve().parent
RICE_VPN = HERE.parent / "bin" / "rice-vpn"
LIST = (HERE / "fixtures" / "vpn" / "nmcli-connections.txt").read_text()
LIST_CMD = "nmcli -t -f NAME,UUID,TYPE,ACTIVE,AUTOCONNECT connection show"


class Parse(unittest.TestCase):
    def test_only_vpns_with_their_fields(self):
        got = nm.parse_connections(LIST)
        self.assertEqual([c["name"] for c in got], ["VPN Exemplo ção", "Escritório: Sede", "Outra coisa"])
        self.assertEqual(got[0], {"name": "VPN Exemplo ção", "uuid": "1111-aaaa", "kind": "wireguard",
                                  "active": True, "autoconnect": False})
        self.assertEqual(got[1]["kind"], "vpn")
        self.assertTrue(got[1]["autoconnect"])

    def test_garbage_is_empty(self):
        self.assertEqual(nm.parse_connections("nada\n\n"), [])


class Cli(unittest.TestCase):
    def setUp(self):
        self.f = Fakes()
        self.f.answers([
            [LIST_CMD, LIST, 0],
            ["nmcli -g vpn.service-type connection show uuid 2222-bbbb", "org.freedesktop.NetworkManager.openvpn\n", 0],
            ["nmcli -g vpn.service-type connection show uuid 3333-cccc", "org.freedesktop.NetworkManager.vpnc\n", 0],
        ])

    def tearDown(self):
        self.f.close()

    def run_vpn(self, *args):
        r = subprocess.run([sys.executable, str(RICE_VPN), *args], capture_output=True, text=True,
                           env=self.f.env(), timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_lista_keeps_wireguard_and_openvpn(self):
        got = self.run_vpn("lista")
        self.assertEqual([(v["name"], v["kind"]) for v in got["vpns"]],
                         [("VPN Exemplo ção", "wireguard"), ("Escritório: Sede", "openvpn")])
        self.assertIn("tailscale", got)

    def test_ligar_passa_o_nome_como_um_argumento(self):
        self.assertTrue(self.run_vpn("ligar", "VPN Exemplo ção")["ok"])
        self.assertIn(["nmcli", "connection", "up", "id", "VPN Exemplo ção"], self.f.calls())

    def test_desligar_failure_comes_back_as_erro(self):
        self.f.answers([["nmcli connection down", "Erro: não está ativa.\n", 10]])
        got = self.run_vpn("desligar", "X")
        self.assertEqual(got, {"ok": False, "erro": "Erro: não está ativa."})

    def test_estado_com_duas_ligadas(self):
        self.f.answers([[LIST_CMD, "A:1:wireguard:yes:no\nB:2:vpn:yes:no\nC:3:wireguard:no:no\n", 0]])
        self.assertEqual(self.run_vpn("estado")["ligadas"], ["A", "B"])


if __name__ == "__main__":
    unittest.main()
