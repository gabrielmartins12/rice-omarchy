// Run: node --test tests/live.test.mjs
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Live.js", import.meta.url), "utf8").replace(".pragma library", "")
const L = new Function(src + "; return { inUnits, conditionKey, CITY_KEYS, cityKey, citiesFrom, clockRows, pickMoment, downloadEvent, isPartial, elapsed, askKey }")()
const pt = JSON.parse(readFileSync(new URL("../i18n/pt-BR.json", import.meta.url), "utf8"))

test("a WMO weather code reads as a short pt-BR condition", () => {
  const say = code => pt[L.conditionKey(code)]
  assert.equal(say(0), "céu limpo")
  assert.equal(say(61), "chuva fraca")
  assert.equal(say(3), "nublado")
  assert.equal(say(95), "trovoada")
  assert.equal(say("80"), "pancadas fracas")
  assert.equal(L.conditionKey(42), "")
  assert.equal(L.conditionKey(null), "")
  for (const c of [0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 99])
    assert.ok(pt[L.conditionKey(c)], "code " + c)
})

test("the weather reads in Omarchy's units: °F and mph where imperial, °C and km/h elsewhere", () => {
  const en = JSON.parse(readFileSync(new URL("../i18n/en.json", import.meta.url), "utf8"))
  const now = { temp_C: "20", temp_F: "68", FeelsLikeC: "19", FeelsLikeF: "66", windspeedKmph: "16", windspeedMiles: "10" }
  assert.deepEqual(L.inUnits(now, false), { temp: "20", feels: "19", wind: "16", windKey: "clima.wind" })
  assert.deepEqual(L.inUnits(now, true), { temp: "68", feels: "66", wind: "10", windKey: "clima.windMph" })
  assert.deepEqual(L.inUnits(null, true), { temp: "", feels: "", wind: "", windKey: "clima.windMph" })
  for (const lang of [pt, en]) {
    assert.match(lang["clima.wind"], /%1 km\/h/)
    assert.match(lang["clima.windMph"], /%1 mph/)
  }
})

test("an empty clock list says where cities are added", () => {
  const en = JSON.parse(readFileSync(new URL("../i18n/en.json", import.meta.url), "utf8"))
  for (const lang of [pt, en]) assert.match(lang["clima.noClocks"], /Elsewhen/)
})

test("well-known cities get their pt-BR name; others keep theirs", () => {
  assert.equal(pt[L.cityKey("London")], "Londres")
  assert.equal(pt[L.cityKey("Tokyo")], "Tóquio")
  assert.equal(pt[L.cityKey("New York")], "Nova York")
  assert.equal(L.cityKey("Casa da Vó"), "")
  assert.equal(L.cityKey(""), "")
  for (const k of Object.values(L.CITY_KEYS)) assert.ok(pt[k], k)
})

test("the clocks' cities come from the island's entry, else from the elsewhen widget", () => {
  const island = { id: "rice.island", cities: [{ name: "London", zone: "Europe/London" }, { name: "x", zone: "rm -rf /" }, null] }
  const elsewhen = { id: "omarchy.elsewhen", cities: [{ name: "Tokyo", zone: "Asia/Tokyo" }] }
  assert.deepEqual(L.citiesFrom({ bar: { layout: { center: [island], right: [elsewhen] } } }), [{ name: "London", zone: "Europe/London" }])
  assert.deepEqual(L.citiesFrom({ bar: { layout: { center: [{ id: "rice.island" }], right: [elsewhen] } } }), [{ name: "Tokyo", zone: "Asia/Tokyo" }])
  assert.deepEqual(L.citiesFrom({ bar: { layout: { left: [{ id: "omarchy.menu" }] } } }), [])
  assert.deepEqual(L.citiesFrom(null), [])
})

test("clock rows: pt-BR names, HH:mm in each zone, the local zone left out", () => {
  const t = k => pt[k]
  const cities = [{ name: "Sao Paulo", zone: "America/Sao_Paulo" }, { name: "London", zone: "Europe/London" },
                  { name: "Tokyo", zone: "Asia/Tokyo" }, { name: "Marte", zone: "Mars/Base" }]
  const offsets = { "America/Sao_Paulo": { offsetMinutes: -180 }, "Europe/London": { offsetMinutes: 0 }, "Asia/Tokyo": { offsetMinutes: 540 } }
  const now = Date.UTC(2026, 11, 19, 20, 42, 30)
  assert.deepEqual(L.clockRows(cities, offsets, "America/Sao_Paulo", now, t), [
    { name: "Londres", zone: "Europe/London", time: "20:42" },
    { name: "Tóquio", zone: "Asia/Tokyo", time: "05:42" }])
  // Without translations the city keeps the name it was given.
  assert.equal(L.clockRows(cities, offsets, "", now, () => "")[1].name, "London")
  assert.equal(L.clockRows([{ name: "", zone: "America/New_York" }], { "America/New_York": { offsetMinutes: -300 } }, "", now, t)[0].name, "New York")
})

test("one moment at a time, the most urgent first", () => {
  assert.equal(L.pickMoment({}), "quiet")
  assert.equal(L.pickMoment({ download: true }), "download")
  assert.equal(L.pickMoment({ download: true, volume: true }), "volume")
  assert.equal(L.pickMoment({ volume: true, localsend: true }), "localsend")
  assert.equal(L.pickMoment({ localsend: true, recording: true }), "recording")
  assert.equal(L.pickMoment({ recording: true, request: true, download: true }), "request")
})

test("download events: finished files only, never partial or temp ones", () => {
  assert.deepEqual(L.downloadEvent("MOVED_TO|relatorio.pdf"), { kind: "to", name: "relatorio.pdf" })
  assert.deepEqual(L.downloadEvent("CLOSE_WRITE,CLOSE|a|b.txt"), { kind: "write", name: "a|b.txt" })
  assert.deepEqual(L.downloadEvent("MOVED_FROM|x.pdf.part"), { kind: "from", name: "x.pdf.part" })
  assert.equal(L.downloadEvent("MOVED_TO,ISDIR|pasta"), null)
  assert.equal(L.downloadEvent("nonsense"), null)
  assert.equal(L.downloadEvent("MOVED_TO|"), null)
  for (const n of ["x.pdf.part", "Unconfirmed 1.crdownload", "a.tmp", ".goutputstream-AB12", "~$doc.docx", "f.download", "f.partial"])
    assert.equal(L.isPartial(n), true, n)
  for (const n of ["relatorio.pdf", "fotos.zip", "part.txt"]) assert.equal(L.isPartial(n), false, n)
})

test("recording time reads as mm:ss, h:mm:ss past an hour", () => {
  assert.equal(L.elapsed(42), "00:42")
  assert.equal(L.elapsed(725), "12:05")
  assert.equal(L.elapsed(3723), "1:02:03")
  assert.equal(L.elapsed(-5), "00:00")
  assert.equal(L.elapsed(NaN), "00:00")
})

test("a request to run a command says so; anything else just asks", () => {
  assert.equal(pt[L.askKey("Bash")], "quer rodar %1")
  assert.equal(L.askKey("run_shell_command"), "pill.run")
  assert.equal(L.askKey("exec_command"), "pill.run")
  assert.equal(pt[L.askKey("Edit")], "pede: %1")
  assert.equal(L.askKey(""), "pill.asks")
})
