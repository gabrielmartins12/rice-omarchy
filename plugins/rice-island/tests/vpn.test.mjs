import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../VpnModel.js", import.meta.url), "utf8").replace(".pragma library", "")
const V = new Function(src + "; return { rows, fieldRows, tailscaleStep, detectKind }")()
const t = k => k

test("VPNs on come first, then by name", () => {
  const got = V.rows({ vpns: [{ name: "b", kind: "openvpn", active: false }, { name: "Á", kind: "wireguard", active: false },
                              { name: "z", kind: "wireguard", active: true }] })
  assert.deepEqual(got.map(r => [r.name, r.label]), [["z", "WireGuard"], ["Á", "WireGuard"], ["b", "OpenVPN"]])
  assert.deepEqual(V.rows(null), [])
})

test("fields come in the spec's order and secrets only say whether they are kept", () => {
  const wg = V.fieldRows("wireguard", { servidor: "h:1", endereco: "10.0.0.2/32", dns: "", rotas: "0.0.0.0/0",
    chave_servidor: "K", keepalive: "25", mtu: "0", ligar_sozinha: true, chave_guardada: true }, t)
  assert.deepEqual(wg.map(r => r.key), ["servidor", "endereco", "dns", "rotas", "chave_servidor", "keepalive", "mtu", "private-key"])
  const key = wg[wg.length - 1]
  assert.equal(key.secret, true)
  assert.equal(key.value, "vpn.saved")
  const ov = V.fieldRows("openvpn", { servidor: "s", usuario: "u", dns: "", senha_guardada: false }, t)
  assert.deepEqual(ov.map(r => [r.key, r.value]), [["servidor", "s"], ["usuario", "u"], ["dns", ""], ["password", "vpn.notSaved"]])
})

test("tailscale says the step that is missing", () => {
  assert.equal(V.tailscaleStep({ falta: "servico" }), "vpn.ts.servico")
  assert.equal(V.tailscaleStep({ falta: "" }), "")
  assert.equal(V.tailscaleStep(null), "vpn.ts.instalar")
})

test("a pasted conf is told apart by its first lines", () => {
  assert.equal(V.detectKind("# casa\n[Interface]\nPrivateKey = x"), "wireguard")
  assert.equal(V.detectKind("client\ndev tun\nremote a 1194"), "openvpn")
  assert.equal(V.detectKind("olá"), "")
})
