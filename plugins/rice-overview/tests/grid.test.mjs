// Run: node --test tests/
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Model.js", import.meta.url), "utf8").replace(".pragma library", "")
const Model = new Function(src + "; return { gridLayout }")()

const AREA = { x: 0, y: 0, width: 1920, height: 1000 }
const win = (w, h) => ({ width: w, height: h })
const overlaps = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height

function check(windows) {
  const rects = Model.gridLayout(windows, AREA)
  assert.equal(rects.length, windows.length)
  rects.forEach((r, i) => {
    assert.ok(r.x >= AREA.x && r.y >= AREA.y, `rect ${i} starts inside`)
    assert.ok(r.x + r.width <= AREA.x + AREA.width + 0.5 && r.y + r.height <= AREA.y + AREA.height + 0.5, `rect ${i} ends inside`)
    const want = windows[i].width / windows[i].height
    assert.ok(Math.abs(r.width / r.height - want) < 0.02, `rect ${i} keeps its aspect`)
    for (let j = 0; j < i; j++) assert.ok(!overlaps(r, rects[j]), `rects ${i} and ${j} overlap`)
  })
  return rects
}

test("no windows, no tiles", () => assert.deepEqual(Model.gridLayout([], AREA), []))
test("one window fills a good part of the screen", () => {
  const [r] = check([win(1100, 734)])
  assert.ok(r.width > AREA.width * 0.5)
})
test("mixed sizes fit, keep their shape and never overlap", () => check([win(1100, 734), win(1916, 1016), win(600, 900), win(1080, 1920)]))
test("twelve windows still fit", () => check(Array.from({ length: 12 }, (_, i) => win(800 + i * 40, 600))))

test("an area too small for any window gives no slots instead of failing", () => {
  assert.deepEqual(Model.gridLayout([win(800, 600)], { x: 0, y: 0, width: 10, height: 10 }), [])
})
