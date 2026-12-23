.pragma library

// The island's pages: the rail on the left, one page per function on the right.

var GROUPS = [["agora"], ["bots", "agentes", "midia"], ["wifi", "vpn", "bluetooth", "som", "tela", "energia"],
              ["avisos", "clima", "localsend", "sistema"]]

// Page id -> its QML file. A page shows in the rail once it has a file here.
var FILES = { agora: "PageAgora.qml", bots: "BotsTab.qml", agentes: "AgentsTab.qml", midia: "PageMidia.qml", wifi: "PageWifi.qml", vpn: "PageVpn.qml", bluetooth: "PageBluetooth.qml",
              som: "PageSom.qml", tela: "PageTela.qml",
              energia: "PageEnergia.qml", avisos: "PageAvisos.qml",
              clima: "PageClima.qml", localsend: "PageLocalSend.qml",
              sistema: "PageSistema.qml" }

// Old pages that have no place in GROUPS yet sit at the end in their own group.
function _groups() {
  var known = {}
  GROUPS.forEach(function(g) { g.forEach(function(id) { known[id] = true }) })
  var rest = Object.keys(FILES).filter(function(id) { return !known[id] })
  return rest.length ? GROUPS.concat([rest]) : GROUPS
}

function rail() {
  var out = []
  _groups().forEach(function(group) {
    var first = true
    group.forEach(function(id) {
      if (!FILES[id]) return
      out.push({ id: id, separator: first && out.length > 0 })
      first = false
    })
  })
  return out
}

function pages() {
  return rail().map(function(r) { return r.id })
}

function nextPage(current, dir) {
  var ids = pages(), i = ids.indexOf(current)
  if (i < 0) return ids[0]
  return ids[(i + dir + ids.length) % ids.length]
}

var IPC = { agents: "agentes", media: "midia", settings: "agora" }

function ipcPage(name) {
  var id = IPC[name] || name, ids = pages()
  return ids.indexOf(id) >= 0 ? id : ids[0]
}

// The short value at the right of a rail item. `s` holds what the island
// already knows without running anything; `t` translates a label key.
function railValue(id, s, t) {
  s = s || {}
  function fill(key, n) { return t(key).replace("%1", n) }
  switch (id) {
  case "bots":
    if (s.botsWaiting > 0) return fill("rail.waiting", s.botsWaiting)
    return s.botsWorking > 0 ? fill("rail.active", s.botsWorking) : ""
  case "agentes":
    // Agents at work, as in the sketch; with none, how close the plans are to their limits.
    if (s.agentsActive > 0) return fill("rail.active", s.agentsActive)
    return s.usagePeak === null || s.usagePeak === undefined ? "" : Math.round(s.usagePeak * 100) + "%"
  case "energia": return s.profile ? (PROFILE_KEYS[s.profile] ? t(PROFILE_KEYS[s.profile]) : String(s.profile)) : ""
  case "clima": return s.temp === undefined || s.temp === null || s.temp === "" ? "" : s.temp + "°"
  case "localsend": return s.localsend ? t("rail.on") : ""
  case "sistema":
    if (!s.update || !s.update.available) return ""
    var short = /^\d+\.\d+/.exec(String(s.update.version || ""))
    return short ? fill("rail.newVersion", short[0]) : t("rail.update")
  case "midia": return s.playing ? t("rail.playing") : ""
  case "wifi": return s.wifiOn ? (s.ssid || "") : t("rail.off")
  case "vpn":
    var on = s.vpnOn || []
    return !on.length ? t("rail.off") : on.length === 1 ? on[0] : on[0] + " +" + (on.length - 1)
  case "bluetooth": return s.btOn ? (s.btName || "") : t("rail.off")
  case "som": return s.muted ? t("rail.muted") : Math.round((s.volume || 0) * 100) + "%"
  case "tela": return s.screens > 1 ? fill("rail.screens", s.screens) : ""
  case "avisos": return s.unread > 0 ? String(s.unread) : ""
  }
  return ""
}

// powerprofilesctl names -> the Energia page's labels.
var PROFILE_KEYS = { "power-saver": "energia.saver", balanced: "energia.balanced", performance: "energia.performance" }

function railWaiting(id, s) {
  return id === "bots" && !!s && s.botsWaiting > 0
}

// The rail's line icon for each page (names in Icons.js).
var ICONS = {
  agora: "home", bots: "bot", agentes: "agent", midia: "music", wifi: "wifi", vpn: "lock", bluetooth: "bt",
  som: "vol", tela: "mon", energia: "zap", avisos: "bell", clima: "cloud", localsend: "send", sistema: "cpu"
}

function icon(id) {
  return ICONS[id] || ""
}

// "key\tvalue" lines, as the omarchy-* status commands print them.
function parseKv(text) {
  var out = {}
  String(text || "").split("\n").forEach(function(line) {
    var tab = line.indexOf("\t")
    if (tab > 0) out[line.slice(0, tab).trim()] = line.slice(tab + 1).trim()
  })
  return out
}

function streamLabel(props, description, name) {
  props = props || {}
  return props["application.name"] || description || props["media.name"] || name || ""
}

// Nearby Wi-Fi as rows: one per name (the connected one, else the strongest),
// connected first, then saved, then by signal.
function wifiRows(list) {
  var best = Object.create(null)  // a network may be called "constructor"
  ;(list || []).forEach(function(n) {
    if (!n || !n.ssid) return
    var had = best[n.ssid]
    if (!had || (n.connected && !had.connected) || (!had.connected && n.signal > had.signal)) best[n.ssid] = n
  })
  return Object.keys(best).map(function(k) {
    var n = best[k], percent = Math.round(Math.max(0, Math.min(1, Number(n.signal) || 0)) * 100)
    return { ssid: n.ssid, secure: !!n.secure, known: !!n.known, connected: !!n.connected, percent: percent,
             bars: percent >= 75 ? 4 : percent >= 50 ? 3 : percent >= 25 ? 2 : percent > 0 ? 1 : 0 }
  }).sort(function(a, b) {
    if (a.connected !== b.connected) return a.connected ? -1 : 1
    if (a.known !== b.known) return a.known ? -1 : 1
    return b.percent - a.percent
  })
}

// "5 GHz · 325 Mb/s · IP 192.168.0.12" from omarchy-network-status --verbose.
function wifiDetail(kv) {
  kv = kv || {}
  var parts = [], freq = parseFloat(kv.freq), rate = parseFloat(kv.bitrate)
  if (!isNaN(freq)) parts.push(freq >= 5925 ? "6 GHz" : freq >= 4900 ? "5 GHz" : "2,4 GHz")
  if (!isNaN(rate)) parts.push(Math.round(rate) + " Mb/s")
  if (kv.ip) parts.push("IP " + kv.ip)
  return parts.join(" · ")
}

var JUNK_LABEL = /^([0-9A-F]{2}[:-]){5}[0-9A-F]{2}$|^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$/i

// Bluetooth devices as rows in three groups, each sorted by name.
function btGroups(rows) {
  var out = { connected: [], known: [], found: [] }
  ;(rows || []).forEach(function(d) {
    var label = String(d && d.label || "").trim()
    if (!label || JUNK_LABEL.test(label)) return
    var group = d.connected ? out.connected : (d.paired || d.bonded || d.trusted) ? out.known : out.found
    group.push(d)
  })
  function byName(a, b) { return a.label.localeCompare(b.label) }
  out.connected.sort(byName); out.known.sort(byName); out.found.sort(byName)
  return out
}

function _rate(hz) {
  return String(Number(Number(hz).toFixed(2))).replace(".", ",") + " Hz"
}

function _modeLabel(w, h, hz) {
  return w + " × " + h + " · " + _rate(hz)
}

// Screens from `hyprctl monitors -j`: what the Tela page shows and offers.
// lw/lh are the logical size (rotation and scale applied), for the drawing.
function monitorsView(list) {
  return (list || []).map(function(m) {
    var brand = String(m.make || "").split(" ")[0], model = String(m.model || "")
    var title = model.indexOf(brand) === 0 ? model : (brand + " " + model).trim()
    var seen = {}, modes = []
    ;(m.availableModes || []).forEach(function(raw) {
      var value = String(raw).replace(/Hz$/, ""), p = /^(\d+)x(\d+)@([\d.]+)$/.exec(value)
      if (!p || seen[value]) return
      seen[value] = true
      modes.push({ value: value, label: _modeLabel(p[1], p[2], p[3]), w: +p[1], h: +p[2], hz: +p[3] })
    })
    modes.sort(function(a, b) { return b.w - a.w || b.h - a.h || b.hz - a.hz })
    var turned = (m.transform % 2) === 1, scale = Number(m.scale) || 1
    return {
      name: m.name, title: title || m.description || m.name, focused: !!m.focused, scale: scale,
      mode: m.width + "x" + m.height + "@" + Number(m.refreshRate).toFixed(2),
      modeLabel: _modeLabel(m.width, m.height, m.refreshRate), rotation: (m.transform % 4) * 90,
      x: m.x, y: m.y,
      lw: Math.round((turned ? m.height : m.width) / scale), lh: Math.round((turned ? m.width : m.height) / scale),
      modes: modes.map(function(o) { return { value: o.value, label: o.label } })
    }
  })
}

// `omarchy-powerprofiles-list --active-state`: "name\t0|1" per line.
function parseProfiles(text) {
  var kv = parseKv(text)
  return Object.keys(kv).map(function(name) { return { name: name, active: kv[name] === "1" } })
}

function _two(n) { return (n < 10 ? "0" : "") + n }

// Omarchy's notification history (newest first, `ts` in seconds) as rows,
// and how many arrived after `seenMs`.
function historyView(entries, nowMs, seenMs) {
  var today = new Date(nowMs).toDateString(), unread = 0
  var rows = (entries || []).map(function(e) {
    var at = new Date(Number(e.ts) * 1000)
    if (at.getTime() > seenMs) unread++
    return {
      key: String(e.key || e.ts), app: String(e.app || ""), summary: String(e.summary || ""),
      body: String(e.body || "").replace(/\n{2,}/g, "\n").trim(),
      time: at.toDateString() === today ? _two(at.getHours()) + ":" + _two(at.getMinutes())
                                        : _two(at.getDate()) + "/" + _two(at.getMonth() + 1)
    }
  })
  return { rows: rows, unread: unread }
}

// `omarchy update available`: exit 1 means up to date; otherwise one line per
// update, the package one as "omarchy <old> -> <new>".
function parseUpdate(text, code) {
  var body = String(text || "").trim()
  if (code === 1 || !body || /up to date/i.test(body)) return { available: false, version: "" }
  var m = body.match(/^omarchy(?:-dev)?\s+\S+\s+->\s+(\S+)/m)
  return { available: true, version: m ? m[1] : "" }
}

// Media time: "1:42", or "1:02:03" past an hour; nonsense reads as "0:00".
function clock(seconds) {
  var t = Math.floor(Number(seconds))
  if (!(t > 0)) return "0:00"
  var h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60
  return (h ? h + ":" + _two(m) : m) + ":" + _two(s)
}
