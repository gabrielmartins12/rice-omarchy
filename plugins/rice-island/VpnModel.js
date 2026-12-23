.pragma library

// The VPN page's pure helpers: what `rice-vpn` answers, turned into rows. Secrets never reach here:
// `rice-vpn campos` only says whether one is kept.

var KIND_LABELS = { wireguard: "WireGuard", openvpn: "OpenVPN" }
var FIELDS = {
  wireguard: ["servidor", "endereco", "dns", "rotas", "chave_servidor", "keepalive", "mtu"],
  openvpn: ["servidor", "usuario", "dns"]
}

function rows(lista) {
  var list = (lista && lista.vpns) || []
  return list.map(function(v) {
    return { name: v.name, kind: v.kind, active: !!v.active, autoconnect: !!v.autoconnect, label: KIND_LABELS[v.kind] || v.kind }
  }).sort(function(a, b) {
    if (a.active !== b.active) return a.active ? -1 : 1
    return a.name.localeCompare(b.name)
  })
}

function fieldRows(kind, campos, t) {
  var c = campos || {}
  var out = (FIELDS[kind] || []).map(function(k) {
    return { key: k, label: t("vpn.field." + k), value: String(c[k] === undefined ? "" : c[k]), secret: false }
  })
  var wg = kind === "wireguard"
  var kept = wg ? c.chave_guardada : c.senha_guardada
  out.push({ key: wg ? "private-key" : "password", label: t(wg ? "vpn.field.privateKey" : "vpn.field.password"),
             value: t(kept ? "vpn.saved" : "vpn.notSaved"), secret: true })
  return out
}

function tailscaleStep(ts) {
  var falta = ts ? ts.falta : "instalar"
  return falta ? "vpn.ts." + falta : ""
}

function detectKind(text) {
  var s = String(text || "")
  if (/^\s*\[Interface\]/m.test(s)) return "wireguard"
  if (/^\s*(client|remote)\b/m.test(s)) return "openvpn"
  return ""
}
