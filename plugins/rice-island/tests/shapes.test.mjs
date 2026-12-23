// Run: node --test tests/
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Shapes.js", import.meta.url), "utf8").replace(".pragma library", "")
const Shapes = new Function(src + "; return { paint, eyes, tone, top, SHAPES, SUIT }")()

function fakeCanvas() {
  const calls = [], stops = [], fills = []
  const ctx = { calls, stops, fills, fillStyle: "", strokeStyle: "", lineWidth: 0, lineCap: "" }
  for (const name of ["reset", "save", "restore", "clip", "beginPath", "closePath", "moveTo", "lineTo", "quadraticCurveTo", "ellipse", "fill", "fillRect", "stroke"])
    ctx[name] = (...args) => calls.push([name, ...args])
  ctx.fill = () => { calls.push(["fill"]); fills.push(ctx.fillStyle) }
  ctx.createRadialGradient = () => ({ addColorStop: (o, c) => stops.push(c) })
  ctx.createLinearGradient = ctx.createRadialGradient
  return ctx
}

test("every shape is a clay body in the bot's colour, drawn inside its square", () => {
  assert.deepEqual(Shapes.SHAPES, ["circle", "square", "triangle", "hexagon", "pill", "star", "drop"])
  for (const shape of Shapes.SHAPES) {
    const ctx = fakeCanvas()
    assert.equal(Shapes.paint(ctx, shape, "#5FC49A", 100), true, shape)
    assert.equal(ctx.stops[1], "#5FC49A", shape + " keeps its colour")
    assert.notEqual(ctx.stops[0], ctx.stops[2], shape + " has a lit and a shaded side")
    const names = ctx.calls.map(c => c[0])
    assert.ok(names.indexOf("clip") < names.indexOf("fillRect"), shape + " paints only inside its outline")
    for (const [name, ...xy] of ctx.calls.filter(c => ["moveTo", "lineTo", "quadraticCurveTo"].includes(c[0])))
      assert.ok(xy.every(v => v >= -3 && v <= 103), `${shape} ${name} stays in the square: ${xy}`)
    assert.ok(names.filter(n => n === "quadraticCurveTo").length > 30, shape + " has a furry edge")
    assert.ok(ctx.stops.includes("rgba(0, 0, 0, 0.34)") && ctx.stops.includes("rgba(255, 255, 255, 0.3)"), shape + " is shaded underneath and lit at the rim")
    assert.ok(names.includes("stroke"), shape + " has strands of fur on the body")
    const small = fakeCanvas(); Shapes.paint(small, shape, "#5FC49A", 24)
    assert.ok(!small.calls.some(c => c[0] === "stroke"), shape + " drops the strands when tiny")
    const e = Shapes.eyes(shape)
    assert.ok(e.right[0] - e.left[0] >= 0.26, shape + " leaves room for two big eyes")
    assert.ok(e.left[0] < 0.5 && e.right[0] > 0.5 && e.left[1] === e.right[1], shape + " has level eyes either side of the middle")
  }
})

test("an unknown shape or a colour that is not #RRGGBB draws nothing", () => {
  assert.equal(Shapes.paint(fakeCanvas(), "cloud", "#5FC49A", 100), false)
  assert.equal(Shapes.paint(fakeCanvas(), "circle", "red", 100), false)
  assert.equal(Shapes.tone("#808080", 0.5), "#c0c0c0")
  assert.equal(Shapes.tone("#808080", -0.5), "#404040")
})

test("a hat knows where each head ends", () => {
  assert.ok(Shapes.top("pill") > Shapes.top("circle") && Shapes.top("circle") > 0.05 && Shapes.top("pill") < 0.3)
  assert.ok(Shapes.top("drop") > Shapes.top("circle"), "the drop's tip is rounded off, below its corner point")
  assert.equal(Shapes.top("cloud"), Shapes.top("circle"))
})

test("the maestro's suit is a dark jacket, a white shirt and a bow tie, inside the body", () => {
  const plain = fakeCanvas(), dressed = fakeCanvas()
  Shapes.paint(plain, "drop", "#B5475F", 100)
  Shapes.paint(dressed, "drop", "#B5475F", 100, true)
  for (const c of [Shapes.SUIT.jacket, Shapes.SUIT.shirt, Shapes.SUIT.tie]) {
    assert.ok(dressed.fills.includes(c), "suit has " + c)
    assert.ok(!plain.fills.includes(c), "no suit without asking")
  }
  const names = dressed.calls.map(c => c[0])
  assert.ok(names.indexOf("clip") < names.indexOf("fill"), "the suit stays inside the furry outline")
})
