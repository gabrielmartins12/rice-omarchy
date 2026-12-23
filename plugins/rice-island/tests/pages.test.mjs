// Run: node --test tests/
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Pages.js", import.meta.url), "utf8").replace(".pragma library", "")
const P = new Function(src + "; return { GROUPS, FILES, pages, rail, nextPage, ipcPage, railValue, railWaiting, parseKv, streamLabel, wifiRows, wifiDetail, btGroups, monitorsView, parseProfiles, historyView, parseUpdate, clock }")()

test("the rail lists the built pages in the approved order, with separators between groups", () => {
  assert.deepEqual(P.pages(), ["agora", "bots", "agentes", "midia", "wifi", "vpn", "bluetooth", "som", "tela", "energia", "avisos", "clima", "localsend", "sistema"])
  assert.deepEqual(P.rail().map(r => [r.id, r.separator]),
                   [["agora", false], ["bots", true], ["agentes", false], ["midia", false], ["wifi", true], ["vpn", false], ["bluetooth", false], ["som", false], ["tela", false], ["energia", false], ["avisos", true], ["clima", false], ["localsend", false], ["sistema", false]])
})

test("Tab walks the pages and wraps", () => {
  assert.equal(P.nextPage("localsend", 1), "sistema")
  assert.equal(P.nextPage("sistema", 1), "agora")
  assert.equal(P.nextPage("agora", -1), "sistema")
  assert.equal(P.nextPage("sumiu", 1), "agora")
})

test("old IPC names still open their page", () => {
  assert.equal(P.ipcPage("agents"), "agentes")
  assert.equal(P.ipcPage("media"), "midia")
  assert.equal(P.ipcPage("bots"), "bots")
  assert.equal(P.ipcPage("nada"), "agora")
  assert.equal(P.ipcPage("settings"), "agora")
})

test("rail values say the one thing worth seeing", () => {
  const t = k => ({ "rail.waiting": "%1 espera", "rail.active": "%1 ativo", "rail.playing": "tocando",
                    "rail.off": "desligado", "rail.muted": "mudo", "rail.screens": "%1 telas" })[k]
  const s = { botsWaiting: 1, botsWorking: 2, usagePeak: 0.426, playing: true, wifiOn: true, ssid: "Casa 5G",
              btOn: false, btName: "", volume: 0.62, muted: false, screens: 2, unread: 3 }
  assert.deepEqual(["bots", "agentes", "midia", "wifi", "bluetooth", "som", "tela", "avisos", "clima"].map(id => P.railValue(id, s, t)),
                   ["1 espera", "43%", "tocando", "Casa 5G", "desligado", "62%", "2 telas", "3", ""])
  assert.equal(P.railValue("bots", { ...s, botsWaiting: 0 }, t), "2 ativo")
  assert.equal(P.railValue("bots", { ...s, botsWaiting: 0, botsWorking: 0 }, t), "")
  assert.equal(P.railValue("som", { ...s, muted: true }, t), "mudo")
  assert.equal(P.railValue("agentes", { ...s, usagePeak: null }, t), "")
  assert.equal(P.railValue("tela", { ...s, screens: 1 }, t), "")
  assert.equal(P.railValue("wifi", {}, t), "desligado")
  assert.equal(P.railWaiting("bots", s), true)
  assert.equal(P.railWaiting("wifi", s), false)
})

test("rail values for agents, power, weather, LocalSend and the system, as in the sketch", () => {
  const t = k => ({ "rail.active": "%1 ativo", "rail.on": "ligado", "rail.newVersion": "%1 nova", "rail.update": "atualizar",
                    "energia.balanced": "Equilibrado", "energia.performance": "Desempenho", "energia.saver": "Economia" })[k]
  const s = { agentsActive: 1, usagePeak: 0.426, profile: "balanced", temp: "23", localsend: true,
              update: { available: true, version: "4.6.0-1" } }
  assert.deepEqual(["agentes", "energia", "clima", "localsend", "sistema"].map(id => P.railValue(id, s, t)),
                   ["1 ativo", "Equilibrado", "23°", "ligado", "4.6 nova"])
  // No agent at work: the usage peak stands in.
  assert.equal(P.railValue("agentes", { ...s, agentsActive: 0 }, t), "43%")
  assert.equal(P.railValue("energia", { ...s, profile: "performance" }, t), "Desempenho")
  assert.equal(P.railValue("energia", { ...s, profile: "power-saver" }, t), "Economia")
  assert.equal(P.railValue("energia", { ...s, profile: "custom" }, t), "custom")
  assert.equal(P.railValue("energia", { ...s, profile: "" }, t), "")
  assert.equal(P.railValue("clima", { ...s, temp: "" }, t), "")
  assert.equal(P.railValue("clima", { ...s, temp: "-2" }, t), "-2°")
  assert.equal(P.railValue("localsend", { ...s, localsend: false }, t), "")
  assert.equal(P.railValue("sistema", { ...s, update: { available: true, version: "" } }, t), "atualizar")
  assert.equal(P.railValue("sistema", { ...s, update: { available: false, version: "" } }, t), "")
  assert.equal(P.railValue("sistema", {}, t), "")
})

test("tab-separated command output reads as key and value", () => {
  assert.deepEqual(P.parseKv("iface\twlan0\nbitrate\t325.0 MBit/s\n\nbad line\nname\ta\tb\n"),
                   { iface: "wlan0", bitrate: "325.0 MBit/s", name: "a\tb" })
  assert.deepEqual(P.parseKv(""), {})
})

test("an app stream is named by its app", () => {
  assert.equal(P.streamLabel({ "application.name": "Firefox" }, "x", "y"), "Firefox")
  assert.equal(P.streamLabel({ "media.name": "Song" }, "", "y"), "Song")
  assert.equal(P.streamLabel(null, "", "spotify"), "spotify")
})

test("nearby networks: one row per name, the connected one first, then saved, then by signal", () => {
  const rows = P.wifiRows([
    { ssid: "Vizinho", signal: 0.9, secure: true, known: false, connected: false },
    { ssid: "Casa", signal: 0.4, secure: true, known: true, connected: false },
    { ssid: "Casa", signal: 0.8, secure: true, known: true, connected: false },
    { ssid: "", signal: 1, secure: false, known: false, connected: false },
    { ssid: "Oficina", signal: 0.2, secure: true, known: true, connected: true },
    { ssid: "Cafe", signal: 0.3, secure: false, known: false, connected: false },
  ])
  assert.deepEqual(rows.map(r => [r.ssid, r.percent, r.bars]),
                   [["Oficina", 20, 1], ["Casa", 80, 4], ["Vizinho", 90, 4], ["Cafe", 30, 2]])
  assert.deepEqual(P.wifiRows([]), [])
})

test("the current network reads as band, speed and address", () => {
  assert.equal(P.wifiDetail({ freq: "5600.0", bitrate: "325.0 MBit/s", ip: "192.168.0.12" }), "5 GHz · 325 Mb/s · IP 192.168.0.12")
  assert.equal(P.wifiDetail({ freq: "2437" }), "2,4 GHz")
  assert.equal(P.wifiDetail({ freq: "5955" }), "6 GHz")
  assert.equal(P.wifiDetail({}), "")
})

test("Bluetooth devices group as connected, known and found, junk names dropped", () => {
  const dev = (label, extra) => ({ address: label + "-addr", label, connected: false, paired: false, bonded: false, trusted: false, battery: -1, ...extra })
  const g = P.btGroups([
    dev("Fones", { connected: true, paired: true, battery: 0.8 }),
    dev("Teclado", { trusted: true }),
    dev("Caixa Acme"),
    dev("AA:BB:CC:DD:EE:FF"),
    dev("0000110b-0000-1000-8000-00805f9b34fb"),
    dev(""),
    dev("Alto-falante"),
  ])
  assert.deepEqual([g.connected.map(d => d.label), g.known.map(d => d.label), g.found.map(d => d.label)],
                   [["Fones"], ["Teclado"], ["Alto-falante", "Caixa Acme"]])
  assert.equal(g.connected[0].battery, 0.8)
})

test("screens read as name, model, mode, rotation and the modes they offer", () => {
  const view = P.monitorsView([
    { name: "HDMI-A-1", make: "ACME Electronics", model: "ACME FULL HD", description: "ACME Electronics ACME FULL HD 0x01", width: 1680, height: 1050,
      refreshRate: 60.0, x: 2560, y: 0, scale: 1, transform: 3, focused: false,
      availableModes: ["1680x1050@60.00Hz", "1680x1050@59.94Hz", "1280x720@60.00Hz", "1680x1050@60.00Hz"] },
    { name: "DP-1", make: "Umbra COMPUTER INC", model: "ACME27", description: "", width: 2560, height: 1440,
      refreshRate: 119.88, x: 0, y: 100, scale: 1.25, transform: 0, focused: true, availableModes: [] },
  ])
  const [hdmi, dp] = view
  assert.deepEqual([hdmi.title, hdmi.mode, hdmi.modeLabel, hdmi.rotation, hdmi.lw, hdmi.lh, hdmi.x, hdmi.y],
                   ["ACME FULL HD", "1680x1050@60.00", "1680 × 1050 · 60 Hz", 270, 1050, 1680, 2560, 0])
  assert.deepEqual(hdmi.modes.map(m => [m.value, m.label]),
                   [["1680x1050@60.00", "1680 × 1050 · 60 Hz"], ["1680x1050@59.94", "1680 × 1050 · 59,94 Hz"],
                    ["1280x720@60.00", "1280 × 720 · 60 Hz"]])
  assert.deepEqual([dp.title, dp.mode, dp.modeLabel, dp.scale, dp.focused, dp.lw, dp.lh],
                   ["Umbra ACME27", "2560x1440@119.88", "2560 × 1440 · 119,88 Hz", 1.25, true, 2048, 1152])
})

test("power profiles read as name and which one is on", () => {
  assert.deepEqual(P.parseProfiles("power-saver\t0\nbalanced\t0\nperformance\t1\n"),
                   [{ name: "power-saver", active: false }, { name: "balanced", active: false }, { name: "performance", active: true }])
  assert.deepEqual(P.parseProfiles(""), [])
})

test("notification history reads as rows with a time, and counts what came after the last look", () => {
  const now = new Date(2026, 11, 20, 9, 30).getTime()
  const sec = d => d.getTime() / 1000
  const entries = [
    { key: "a", app: "Firefox", summary: "Baixou", body: "relatorio.pdf\n\n\nok", ts: sec(new Date(2026, 11, 20, 9, 29)) },
    { key: "b", app: "omarchy", summary: "Tema", body: "", ts: sec(new Date(2026, 11, 20, 9, 20)) },
    { key: "c", app: "Slack", summary: "Oi", body: "x", ts: sec(new Date(2026, 11, 19, 15, 5)) },
  ]
  const view = P.historyView(entries, now, now - 5 * 60000)
  assert.deepEqual(view.rows.map(r => [r.key, r.app, r.time]), [["a", "Firefox", "09:29"], ["b", "omarchy", "09:20"], ["c", "Slack", "19/12"]])
  assert.equal(view.rows[0].body, "relatorio.pdf\nok")
  assert.equal(view.unread, 1)
  assert.deepEqual(P.historyView(null, now, 0), { rows: [], unread: 0 })
})

test("an Omarchy update reads as available with its new version", () => {
  assert.deepEqual(P.parseUpdate("omarchy 4.5.0-3 -> 4.6.1-1\nfoo 1 -> 2\n", 0), { available: true, version: "4.6.1-1" })
  assert.deepEqual(P.parseUpdate("Omarchy is up to date\n", 1), { available: false, version: "" })
  assert.deepEqual(P.parseUpdate("", 0), { available: false, version: "" })
})

test("media times read as m:ss, or h:mm:ss past an hour", () => {
  assert.equal(P.clock(102), "1:42")
  assert.equal(P.clock(5), "0:05")
  assert.equal(P.clock(3723), "1:02:03")
  assert.equal(P.clock(-1), "0:00")
  assert.equal(P.clock(NaN), "0:00")
})

test("a network named like an object key is still a row", () => {
  const rows = P.wifiRows([{ ssid: "constructor", signal: 0.5 }, { ssid: "__proto__", signal: 0.4 }])
  assert.deepEqual(rows.map(r => r.ssid).sort(), ["__proto__", "constructor"])
})

test("the VPN rail value names the one on, counts the rest, or says off", () => {
  const t = k => ({ "rail.off": "desligado" })[k] || k
  assert.equal(P.railValue("vpn", { vpnOn: [] }, t), "desligado")
  assert.equal(P.railValue("vpn", { vpnOn: ["Oficina"] }, t), "Oficina")
  assert.equal(P.railValue("vpn", { vpnOn: ["Oficina", "Casa"] }, t), "Oficina +1")
})
