import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../BluetoothModel.js", import.meta.url), "utf8").replace(".pragma library", "")
const B = new Function(src + "; return { icon, action, batteryText }")()
const icons = readFileSync(new URL("../Icons.js", import.meta.url), "utf8")

test("BlueZ icon names map to line icons that exist", () => {
  const cases = { "audio-headset": "head", "audio-headphones": "head", "audio-card": "speaker", "phone": "phone",
                  "input-keyboard": "keyboard", "input-mouse": "mouse", "input-gaming": "gamepad", "computer": "mon", "": "bt", "printer": "bt" }
  for (const [bluez, name] of Object.entries(cases)) {
    assert.equal(B.icon(bluez), name, bluez)
    assert.match(icons, new RegExp(`^  "${name}": `, "m"), name)
  }
})

test("a row's button disconnects, connects a known device, or pairs a new one", () => {
  assert.equal(B.action({ connected: true, paired: true }), "disconnect")
  assert.equal(B.action({ paired: true }), "connect")
  assert.equal(B.action({ trusted: true }), "connect")
  assert.equal(B.action({}), "pair")
})

test("battery reads as a whole percent, or nothing when the device does not say", () => {
  assert.equal(B.batteryText({ battery: 0.8 }), "80%")
  assert.equal(B.batteryText({ battery: 0.255 }), "26%")
  assert.equal(B.batteryText({ battery: -1 }), "")
})

test("a fixture of devices lands in the right groups with the right icon and button", () => {
  const pages = readFileSync(new URL("../Pages.js", import.meta.url), "utf8").replace(".pragma library", "")
  const { btGroups } = new Function(pages + "; return { btGroups }")()
  const g = btGroups([
    { address: "A", label: "Fone Acme", icon: "audio-headset", connected: true, paired: true, battery: 0.8 },
    { address: "B", label: "Pixel 8", icon: "phone", paired: true, battery: -1 },
    { address: "C", label: "MX Keys", icon: "input-keyboard", trusted: true, battery: -1 },
    { address: "D", label: "Caixa Acme", icon: "audio-card", battery: -1 },
    { address: "E", label: "AA:BB:CC:DD:EE:FF", icon: "", battery: -1 },
  ])
  const view = rows => rows.map(r => [r.label, B.icon(r.icon), B.action(r), B.batteryText(r)])
  assert.deepEqual(view(g.connected), [["Fone Acme", "head", "disconnect", "80%"]])
  assert.deepEqual(view(g.known), [["MX Keys", "keyboard", "connect", ""], ["Pixel 8", "phone", "connect", ""]])
  assert.deepEqual(view(g.found), [["Caixa Acme", "speaker", "pair", ""]])
})
