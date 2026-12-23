// Run: node --test tests/
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Model.js", import.meta.url), "utf8").replace(".pragma library", "")
const Model = new Function(src + "; return { realCorners, actionFor, readSettings, mainScreen, DEFAULT_MAP, gateEnter, gateFire, gateExit }")()

// Layout de exemplo: DP-1 deitado, HDMI-A-1 em pé à direita, os dois em px lógicos.
const DP1 = { name: "DP-1", x: 0, y: 200, width: 2560, height: 1440 }
const HDMI = { name: "HDMI-A-1", x: 2560, y: 0, width: 1200, height: 1920 }
const key = c => `${c.output}:${c.corner}`

test("a corner touching another screen is not a corner the cursor stops in", () => {
  const corners = Model.realCorners([DP1, HDMI]).map(key)
  assert.ok(!corners.includes("DP-1:top-right"))
  assert.ok(!corners.includes("DP-1:bottom-right"))
  assert.deepEqual(corners.sort(), [
    "DP-1:bottom-left", "DP-1:top-left",
    "HDMI-A-1:bottom-left", "HDMI-A-1:bottom-right", "HDMI-A-1:top-left", "HDMI-A-1:top-right",
  ])
})

test("a single screen has all four corners", () => {
  assert.deepEqual(Model.realCorners([DP1]).map(key).sort(),
    ["DP-1:bottom-left", "DP-1:bottom-right", "DP-1:top-left", "DP-1:top-right"])
})

test("no screens means no corners", () => {
  assert.deepEqual(Model.realCorners([]), [])
})

test("the action map picks a corner's action, and unknown actions are ignored", () => {
  const map = { "DP-1:top-left": "overview", "DP-1:bottom-left": "rm -rf", "HDMI-A-1:top-right": "settings" }
  assert.equal(Model.actionFor(map, "DP-1", "top-left"), "overview")
  assert.equal(Model.actionFor(map, "DP-1", "bottom-left"), "")
  assert.equal(Model.actionFor(map, "DP-1", "top-right"), "")
  assert.equal(Model.actionFor(null, "DP-1", "top-left"), "")
})

test("a key without an output means the main screen, and a key with one wins there", () => {
  const map = { "top-left": "overview", "bottom-left": "desktop", "DP-1:bottom-left": "settings", "DP-1:top-right": "" , "top-right": "desktop" }
  assert.equal(Model.actionFor(map, "DP-1", "top-left", "DP-1"), "overview")
  assert.equal(Model.actionFor(map, "HDMI-A-1", "top-left", "DP-1"), "", "only the main screen")
  assert.equal(Model.actionFor(map, "DP-1", "bottom-left", "DP-1"), "settings")
  assert.equal(Model.actionFor(map, "DP-1", "top-right", "DP-1"), "", "an empty key with an output turns the corner off")
  assert.equal(Model.actionFor({ "top-left": "rm -rf" }, "DP-1", "top-left", "DP-1"), "")
})

test("the main screen is the desktop widgets' one, else the first", () => {
  assert.equal(Model.mainScreen(["eDP-1", "DP-3"], "DP-3"), "DP-3")
  assert.equal(Model.mainScreen(["eDP-1"], "DP-3"), "eDP-1", "undocked: the corners move with the widgets")
  assert.equal(Model.mainScreen(["eDP-1", "DP-3"], ""), "eDP-1")
  assert.equal(Model.mainScreen([], ""), "")
})

test("the settings come from shell.json, with a default that names no monitor", () => {
  const read = plugins => Model.readSettings(JSON.stringify({ plugins }))
  assert.deepEqual(Model.DEFAULT_MAP, { "top-left": "overview", "bottom-left": "desktop" })
  assert.deepEqual(read([{ id: "rice.hotcorners" }]), { map: Model.DEFAULT_MAP, monitor: "" })
  const corners = { "HDMI-A-1:top-right": "settings" }
  assert.deepEqual(read([null, "x", { id: "rice.desktop", monitor: "DP-3" }, { id: "rice.hotcorners", corners }]), { map: corners, monitor: "DP-3" })
  assert.deepEqual(read([{ id: "rice.hotcorners", corners: {} }]).map, {}, "no corners is a choice too")
  assert.equal(Model.readSettings("{ half written"), null)
})

test("a corner that fired waits for the pointer to really leave before firing again", () => {
  let g = { armed: true, firedAt: 0 }
  assert.equal(Model.gateEnter(g), true)
  g = Model.gateFire(g, 1000)
  // The overview opening over the corner is not the pointer leaving.
  g = Model.gateExit(g, 1100)
  // Esc closes the overview with the pointer still in the corner: no reopen.
  assert.equal(Model.gateEnter(g), false)
  // The pointer moves away, then comes back: fires again.
  g = Model.gateExit(g, 6000)
  assert.equal(Model.gateEnter(g), true)
})
