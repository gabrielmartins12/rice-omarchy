import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Sunset.js", import.meta.url), "utf8").replace(".pragma library", "")
const S = new Function(src + "; return { parse, render }")()

const STOCK = `# comment
profile {
    time = 07:00
    identity = true
}
`

test("the stock hyprsunset file has no night schedule", () => {
  assert.equal(S.parse(STOCK), null)
  assert.equal(S.parse(""), null)
})

test("a night profile reads as start, end and warmth", () => {
  const text = STOCK + "\nprofile {\n    time = 20:00\n    temperature = 4000\n}\n"
  assert.deepEqual(S.parse(text), { start: "20:00", end: "07:00", temperature: 4000 })
})

test("a schedule renders back to the same schedule, and none renders the stock day profile", () => {
  const sched = { start: "21:30", end: "06:00", temperature: 3500 }
  assert.deepEqual(S.parse(S.render(sched)), sched)
  assert.equal(S.parse(S.render(null)), null)
  assert.match(S.render(null), /identity = true/)
})
