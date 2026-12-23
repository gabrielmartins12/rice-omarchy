import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../TelaModel.js", import.meta.url), "utf8").replace(".pragma library", "")
const T = new Function(src + "; return { resolutions, rates, modeFor, effective, changeArgs, arrange, snap, times, inWindow }")()

const mode = v => ({ value: v, label: v })
const DP_MODES = ["2560x1440@240.00", "2560x1440@143.98", "2560x1440@119.98", "2560x1440@119.88", "2560x1440@100.00",
                  "2560x1440@60.00", "2560x1440@59.94", "2560x1440@29.97", "1600x900@60.00", "1280x720@60.00"].map(mode)
// Duas telas de exemplo, no formato que Pages.monitorsView entrega.
const DP = { name: "DP-1", mode: "2560x1440@60.00", scale: 1, rotation: 0, x: 0, y: 120, lw: 2560, lh: 1440, modes: DP_MODES }
const HDMI = { name: "HDMI-A-1", mode: "1680x1050@60.00", scale: 1, rotation: 270, x: 2560, y: 0, lw: 1050, lh: 1680, modes: [mode("1680x1050@60.00")] }

test("modes split into resolutions and the rates of one resolution", () => {
  assert.deepEqual(T.resolutions(DP_MODES), [
    { value: "2560x1440", label: "2560 × 1440" }, { value: "1600x900", label: "1600 × 900" }, { value: "1280x720", label: "1280 × 720" }])
  assert.deepEqual(T.rates(DP_MODES, "2560x1440").map(r => r.label),
                   ["240 Hz", "144 Hz", "119,98 Hz", "119,88 Hz", "100 Hz", "60 Hz", "59,94 Hz", "30 Hz"])
  assert.equal(T.rates(DP_MODES, "2560x1440")[1].value, "2560x1440@143.98")
})

test("a new resolution keeps the rate closest to the one in use", () => {
  assert.equal(T.modeFor(DP_MODES, "1600x900", 144), "1600x900@60.00")
  assert.equal(T.modeFor(DP_MODES, "2560x1440", 120), "2560x1440@119.98")
})

test("staged values show over the live ones, with the logical size they give", () => {
  const e = T.effective(DP, { name: "DP-1", rotation: 90, scale: "1.25" })
  assert.deepEqual([e.mode, e.scale, e.rotation, e.lw, e.lh, e.x, e.y], ["2560x1440@60.00", 1.25, 90, 1152, 2048, 0, 120])
  assert.equal(T.effective(DP, { name: "HDMI-A-1", rotation: 90 }).rotation, 0)
})

test("nothing staged, or staged back to what it is, changes nothing", () => {
  assert.equal(T.changeArgs(DP, {}), null)
  assert.equal(T.changeArgs(DP, { name: "DP-1", mode: "2560x1440@60.00", scale: "1", rotation: 0, x: 0, y: 120 }), null)
  assert.equal(T.changeArgs(DP, { name: "HDMI-A-1", scale: "2" }), null)
})

test("one call carries every staged value, and the undo carries the old ones", () => {
  assert.deepEqual(T.changeArgs(HDMI, { name: "HDMI-A-1", rotation: 90, x: -1050, y: 0 }), {
    apply: ["HDMI-A-1", "--rotate", "90", "--position", "-1050x0"],
    undo: ["HDMI-A-1", "--rotate", "270", "--position", "2560x0"] })
})

test("a change that keeps the size pins the screen; a new size without a drag lets rice-screen re-lay", () => {
  assert.deepEqual(T.changeArgs(DP, { name: "DP-1", mode: "2560x1440@143.98" }).apply,
                   ["DP-1", "--mode", "2560x1440@143.98", "--position", "0x120"])
  assert.deepEqual(T.changeArgs(DP, { name: "DP-1", scale: "1.25" }), {
    apply: ["DP-1", "--scale", "1.25"], undo: ["DP-1", "--scale", "1"] })
})

test("the map previews what rice-screen will do", () => {
  const at = rects => Object.fromEntries(rects.map(r => [r.name, [r.x, r.y, r.w, r.h]]))
  assert.deepEqual(at(T.arrange([DP, HDMI], {})), { "DP-1": [0, 120, 2560, 1440], "HDMI-A-1": [2560, 0, 1050, 1680] })
  assert.deepEqual(at(T.arrange([DP, HDMI], { name: "DP-1", scale: "1.25" })),
                   { "DP-1": [0, 264, 2048, 1152], "HDMI-A-1": [2048, 0, 1050, 1680] })
  assert.deepEqual(at(T.arrange([DP, HDMI], { name: "HDMI-A-1", x: -1050, y: 0 })),
                   { "DP-1": [0, 120, 2560, 1440], "HDMI-A-1": [-1050, 0, 1050, 1680] })
})

test("a dragged screen lands against the nearest side of another, lined up when close", () => {
  const dp = { x: 0, y: 120, w: 2560, h: 1440 }, hdmi = { x: 2560, y: 0, w: 1050, h: 1680 }
  assert.deepEqual(T.snap({ x: -1200, y: 200, w: 1050, h: 1680 }, [dp], 150), { x: -1050, y: 120 })
  assert.deepEqual(T.snap({ x: 3700, y: 140, w: 2560, h: 1440 }, [hdmi], 150), { x: 3610, y: 120 })
  assert.deepEqual(T.snap({ x: 3500, y: -1400, w: 2560, h: 1440 }, [hdmi], 10), { x: 3347, y: -1440 })
})

test("a screen never lands on another, and always shares a real stretch of edge", () => {
  const a = { x: 0, y: 0, w: 1000, h: 1000 }, b = { x: 1000, y: 0, w: 1000, h: 1000 }
  const got = T.snap({ x: 900, y: -100, w: 1000, h: 1000 }, [a, b], 0)
  assert.deepEqual(got, { x: 900, y: -1000 })
  assert.deepEqual(T.snap({ x: 0, y: 5000, w: 500, h: 500 }, [a], 0), { x: 0, y: 1000 })
  assert.deepEqual(T.snap({ x: 5000, y: 6000, w: 500, h: 500 }, [a], 0), { x: 875, y: 1000 })
  assert.equal(T.snap({ x: 0, y: 0, w: 500, h: 500 }, [], 0), null)
})

test("the schedule's times run in half hours, and a window can cross midnight", () => {
  const all = T.times()
  assert.equal(all.length, 48)
  assert.deepEqual([all[0], all[1], all[47]], ["00:00", "00:30", "23:30"])
  assert.equal(T.inWindow(21 * 60, "20:00", "06:00"), true)
  assert.equal(T.inWindow(3 * 60, "20:00", "06:00"), true)
  assert.equal(T.inWindow(6 * 60, "20:00", "06:00"), false)
  assert.equal(T.inWindow(12 * 60, "20:00", "06:00"), false)
  assert.equal(T.inWindow(13 * 60, "12:00", "14:00"), true)
})
