.pragma library

// Pure parsing for the Wi-Fi page: what nmcli prints, read-only, turned into
// plain rows. Nothing here runs a command.

// One `nmcli -t` / `-g` line as fields: a bare ":" splits, "\:" and "\\" are literal.
function fields(line) {
  var out = [""], s = String(line || "")
  for (var i = 0; i < s.length; i++) {
    var c = s[i]
    if (c === "\\" && i + 1 < s.length) out[out.length - 1] += s[++i]
    else if (c === ":") out.push("")
    else out[out.length - 1] += c
  }
  return out
}

function band(freq) {
  var mhz = parseFloat(freq)
  if (isNaN(mhz)) return ""
  return mhz >= 5925 ? "6 GHz" : mhz >= 4900 ? "5 GHz" : "2,4 GHz"
}

function _lines(text) {
  return String(text || "").split("\n").filter(function(l) { return l.trim() !== "" })
}

// `nmcli -t -f SSID,FREQ,SIGNAL,CHAN,SECURITY,IN-USE device wifi list --rescan no`:
// the band of each name's strongest radio, and the radio in use.
function parseList(text) {
  var bands = Object.create(null), best = Object.create(null), current = null
  _lines(text).forEach(function(line) {
    var f = fields(line), ssid = f[0], signal = Number(f[2]) || 0
    if (f[5] === "*") current = { ssid: ssid, band: band(f[1]), chan: f[3] || "", security: f[4] || "" }
    if (!ssid || (ssid in best && best[ssid] >= signal)) return
    best[ssid] = signal
    bands[ssid] = band(f[1])
  })
  return { bands: bands, current: current }
}

// `nmcli -t -f GENERAL.HWADDR,IP4.ADDRESS,IP4.GATEWAY,IP4.DNS device show <dev>`:
// "FIELD[n]:value", the value printed raw (not escaped).
function parseDevice(text) {
  var out = { mac: "", ip: "", gateway: "", dns: "" }, dns = []
  _lines(text).forEach(function(line) {
    var colon = line.indexOf(":"), key = line.slice(0, colon).replace(/\[\d+\]$/, ""), value = line.slice(colon + 1).trim()
    if (colon < 0 || !value) return
    if (key === "GENERAL.HWADDR") out.mac = value
    else if (key === "IP4.ADDRESS" && !out.ip) out.ip = value
    else if (key === "IP4.GATEWAY") out.gateway = value
    else if (key === "IP4.DNS") dns.push(value)
  })
  out.dns = dns.join(", ")
  return out
}

// NetworkManager's own name for what `nmcli device wifi hotspot` creates.
var HOTSPOT = "Hotspot"

// `nmcli -t -f NAME,UUID,TYPE,AUTOCONNECT,ACTIVE connection show`: the saved
// Wi-Fi networks by name, and the hotspot apart (it must never autoconnect).
function parseSaved(text) {
  var nets = [], hotspot = null
  _lines(text).forEach(function(line) {
    var f = fields(line)
    if (f[2] !== "802-11-wireless" || !f[1]) return
    if (f[0] === HOTSPOT) { hotspot = { uuid: f[1], active: f[4] === "yes" }; return }
    nets.push({ name: f[0], uuid: f[1], auto: f[3] === "yes", active: f[4] === "yes" })
  })
  nets.sort(function(a, b) { return a.name.localeCompare(b.name) })
  return { nets: nets, hotspot: hotspot }
}

function allAuto(nets) {
  return (nets || []).length > 0 && nets.every(function(n) { return n.auto })
}

// "5 GHz · sinal 82% · 866 Mb/s · IP 192.168.0.12", from omarchy-network-status --verbose.
function summary(kv, signalText) {
  kv = kv || {}
  var rate = parseFloat(kv.bitrate)
  return [band(kv.freq), signalText, isNaN(rate) ? "" : Math.round(rate) + " Mb/s", kv.ip ? "IP " + kv.ip : ""]
    .filter(function(s) { return !!s }).join(" · ")
}

// The rows "Detalhes" opens, labelled by i18n keys; unknown values are left out.
function details(kv, dev, cur, openText) {
  kv = kv || {}; dev = dev || {}
  var ip = dev.ip || (kv.ip ? kv.ip + (kv.prefix ? "/" + kv.prefix : "") : "")
  return [
    { key: "wifi.ip", value: ip },
    { key: "wifi.gateway", value: dev.gateway || kv.gateway || "" },
    { key: "wifi.dns", value: dev.dns || "" },
    { key: "wifi.mac", value: dev.mac || "" },
    { key: "wifi.security", value: cur ? cur.security || openText : "" },
    { key: "wifi.channel", value: cur && cur.chan ? cur.chan + (cur.band ? " · " + cur.band : "") : "" },
  ].filter(function(r) { return r.value !== "" })
}
