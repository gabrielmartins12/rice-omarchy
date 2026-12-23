import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../WifiModel.js", import.meta.url), "utf8").replace(".pragma library", "")
const W = new Function(src + "; return { fields, band, parseList, parseDevice, parseSaved, allAuto, summary, details }")()
const pt = JSON.parse(readFileSync(new URL("../i18n/pt-BR.json", import.meta.url), "utf8"))

// nmcli -t -f SSID,FREQ,SIGNAL,CHAN,SECURITY,IN-USE device wifi list --rescan no
const LIST = [
  "MinhaRede 2G:2447 MHz:84:8:WPA2: ",
  ":5600 MHz:75:120:WPA1 WPA2: ",
  "MinhaRede 5G:5600 MHz:66:120:WPA2:*",
  "MinhaRede 5G:2412 MHz:40:1:WPA2: ",
  "Caf\\\\e\\: Esquina:5180 MHz:50:36:: ",
  "Lab6:5955 MHz:20:1:WPA3: ",
].join("\n")

test("terse fields split on bare colons and unescape \\: and \\\\", () => {
  assert.deepEqual(W.fields("a\\:b:c\\\\:"), ["a:b", "c\\", ""])
  assert.deepEqual(W.fields("02\\:00\\:00"), ["02:00:00"])
})

test("a frequency reads as its band", () => {
  assert.equal(W.band("2447 MHz"), "2,4 GHz")
  assert.equal(W.band("5600.0"), "5 GHz")
  assert.equal(W.band(5955), "6 GHz")
  assert.equal(W.band(""), "")
})

test("the scan list gives each name the band of its strongest radio, and the one in use", () => {
  const r = W.parseList(LIST)
  assert.deepEqual({ ...r.bands }, { "MinhaRede 2G": "2,4 GHz", "MinhaRede 5G": "5 GHz", "Caf\\e: Esquina": "5 GHz", "Lab6": "6 GHz" })
  assert.deepEqual(r.current, { ssid: "MinhaRede 5G", band: "5 GHz", chan: "120", security: "WPA2" })
  assert.deepEqual({ ...W.parseList("").bands }, {})
})

test("device show gives the address, gateway, DNS and MAC", () => {
  const text = "GENERAL.HWADDR:02:00:00:00:00:01\nIP4.ADDRESS[1]:10.0.0.53/24\nIP4.GATEWAY:10.0.0.1\nIP4.DNS[1]:10.0.0.1\nIP4.DNS[2]:1.1.1.1\n"
  assert.deepEqual(W.parseDevice(text), { mac: "02:00:00:00:00:01", ip: "10.0.0.53/24", gateway: "10.0.0.1", dns: "10.0.0.1, 1.1.1.1" })
  assert.deepEqual(W.parseDevice(""), { mac: "", ip: "", gateway: "", dns: "" })
})

test("saved Wi-Fi connections leave out other types and the hotspot, which is reported apart", () => {
  const text = [
    "MinhaRede 5G:00000000-0000-4000-8000-000000000001:802-11-wireless:yes:yes",
    "lo:d17a3823:loopback:yes:yes",
    "Cabo:6195fea7:802-3-ethernet:yes:no",
    "Hotspot:aaaa-bbbb:802-11-wireless:no:no",
    "Caf\\: Esquina:cccc:802-11-wireless:no:no",
  ].join("\n")
  const s = W.parseSaved(text)
  assert.deepEqual(s.nets, [
    { name: "Caf: Esquina", uuid: "cccc", auto: false, active: false },
    { name: "MinhaRede 5G", uuid: "00000000-0000-4000-8000-000000000001", auto: true, active: true },
  ])
  assert.deepEqual(s.hotspot, { uuid: "aaaa-bbbb", active: false })
  assert.equal(W.parseSaved("").hotspot, null)
})

test("connect-on-its-own is on only when every saved network has it", () => {
  assert.equal(W.allAuto([{ auto: true }, { auto: true }]), true)
  assert.equal(W.allAuto([{ auto: true }, { auto: false }]), false)
  assert.equal(W.allAuto([]), false)
})

test("the current network line reads band, signal, rate and IP in the sketch's order", () => {
  const kv = { freq: "5600.0", bitrate: "325.0 MBit/s", ip: "10.0.0.53" }
  assert.equal(W.summary(kv, "sinal 66%"), "5 GHz · sinal 66% · 325 Mb/s · IP 10.0.0.53")
  assert.equal(W.summary({}, "sinal 66%"), "sinal 66%")
})

test("details list only what is known, labelled by keys that exist", () => {
  const rows = W.details({ ip: "10.0.0.53", prefix: "24", gateway: "10.0.0.1" },
                         { mac: "02:00", ip: "", gateway: "", dns: "10.0.0.1" },
                         { band: "5 GHz", chan: "120", security: "" }, "aberta")
  assert.deepEqual(rows.map(r => [r.key, r.value]), [
    ["wifi.ip", "10.0.0.53/24"], ["wifi.gateway", "10.0.0.1"], ["wifi.dns", "10.0.0.1"],
    ["wifi.mac", "02:00"], ["wifi.security", "aberta"], ["wifi.channel", "120 · 5 GHz"],
  ])
  for (const r of rows) assert.ok(r.key in pt, r.key)
  assert.deepEqual(W.details({}, {}, null, "aberta"), [])
})

test("a name that is not in the list has no band, whatever it is called", () => {
  assert.equal(W.parseList("").bands["constructor"], undefined)
})
