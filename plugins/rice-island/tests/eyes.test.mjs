// Run: node --test tests/
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Eyes.js", import.meta.url), "utf8").replace(".pragma library", "")
const Eyes = new Function(src + "; return { paint, STYLES }")()

// A canvas that only remembers what was asked of it.
function fakeCanvas() {
  const calls = [], fills = []
  const ctx = { calls, fills, fillStyle: "", strokeStyle: "", shadowBlur: 0, shadowColor: "" }
  for (const name of ["reset", "beginPath", "closePath", "moveTo", "quadraticCurveTo", "ellipse", "roundedRect", "stroke"])
    ctx[name] = (...args) => calls.push([name, ...args])
  ctx.fill = () => { calls.push(["fill"]); fills.push(ctx.fillStyle) }
  ctx.createRadialGradient = ctx.createLinearGradient = () => { const g = { stops: [], addColorStop: (o, c) => g.stops.push(c) }; return g }
  return ctx
}

test("every cute style draws inside its spot with its own colours", () => {
  assert.deepEqual(Eyes.STYLES, ["sparkle", "cat", "button", "led", "glow"])
  for (const style of Eyes.STYLES) {
    const ctx = fakeCanvas()
    assert.equal(Eyes.paint(ctx, { style, color: "#112233", accent: "#445566" }, 16, 20, 20), true, style)
    const used = ctx.fills.flatMap(f => typeof f === "string" ? [f] : f.stops)
    assert.ok(used.includes("#112233"), style + " uses its colour")
    assert.ok(ctx.fills.length >= 3, style + " has a shape and a shine")
    assert.deepEqual(ctx.fills[1].stops, ["#FFFFFF", "#FFFFFF", "#B9C0D2"], style + " sits on a big white eyeball, shaded as a ball")
    for (const [name, x, y, w, h] of ctx.calls.filter(c => c[0] === "ellipse" || c[0] === "roundedRect")) {
      assert.ok(x >= 0 && y >= 0 && x + w <= 40 && y + h <= 40, `${style} ${name} stays on the canvas`)
    }
  }
})

test("without an accent the eye uses its own colour, and unknown styles draw nothing", () => {
  const ctx = fakeCanvas()
  Eyes.paint(ctx, { style: "cat", color: "#4FB585" }, 16, 20, 20)
  assert.ok(!ctx.fills.includes(undefined))
  const none = fakeCanvas()
  assert.equal(Eyes.paint(none, { style: "dots", color: "#000000" }, 16, 20, 20), false)
  assert.equal(none.fills.length, 0)
})
