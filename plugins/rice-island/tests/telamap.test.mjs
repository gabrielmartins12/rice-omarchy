import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../TelaModel.js", import.meta.url), "utf8").replace(".pragma library", "")
const T = new Function(src + "; return { snap, fit }")()

// Par de exemplo: DP-1 deitado à esquerda, HDMI-A-1 em pé à direita.
const DP = { name: "DP-1", x: 0, y: 120, w: 2560, h: 1440 }
const HDMI = { name: "HDMI-A-1", x: 2560, y: 0, w: 1050, h: 1680 }
const inside = (box, r, W, H) => {
  const x = box.ox + (r.x - box.x) * box.f, y = box.oy + (r.y - box.y) * box.f
  return x >= -0.5 && y >= -0.5 && x + r.w * box.f <= W + 0.5 && y + r.h * box.f <= H + 0.5
}

test("the map fits the screens inside its area, below the hint line", () => {
  const box = T.fit([DP, HDMI], 600, 126, 22)
  for (const r of [DP, HDMI]) assert.ok(inside(box, r, 600, 126), r.name)
  assert.ok(box.oy >= 22)
})
