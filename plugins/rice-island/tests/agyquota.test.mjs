import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Model.js", import.meta.url), "utf8").replace(".pragma library", "")
const M = new Function(src + "; return { agyQuota, withQuota, usageView }")()

// `agy usage --json` as Antigravity CLI 1.6.1 prints it (the description trimmed).
const AGY = JSON.stringify({ status: "SUCCESS", command: { name: "usage", data: { groups: [
  { name: "Gemini Models", buckets: [{ id: "gemini-weekly", window: "weekly", remaining_fraction: 0.8461536169052124, reset_time: "2026-12-26T21:11:19Z" }] }
] } } })

test("agy's weekly bucket becomes a used-share limit the usage view reads as the week", () => {
  const limits = M.agyQuota(AGY)
  assert.deepEqual(limits, [{ label: "Weekly (7-day)", percent: 1 - 0.8461536169052124, resetsAt: "2026-12-26T21:11:19Z" }])
})

test("several groups keep their names, so each reads as its own model's week", () => {
  const two = JSON.stringify({ command: { data: { groups: [
    { name: "Gemini Models", buckets: [{ window: "weekly", remaining_fraction: 1, reset_time: "" }] },
    { name: "Claude Models", buckets: [{ window: "weekly", remaining_fraction: 0.5, reset_time: "" }] }
  ] } } })
  assert.deepEqual(M.agyQuota(two).map(l => [l.label, l.percent]), [["Gemini Models weekly", 0], ["Claude Models weekly", 0.5]])
})

test("an answer that is not a quota gives nothing", () => {
  for (const bad of ["", "not json", JSON.stringify({ status: "ERROR" }), JSON.stringify({ command: { data: { groups: [] } } })]) {
    assert.equal(M.agyQuota(bad), null, bad)
  }
})

test("a quota replaces the collector's 'waiting for auth' and keeps today's tokens", () => {
  const record = { name: "Antigravity", ready: true, usageStatusText: "Sign-in expired", authHelpText: "Google refused…", limits: [], todayTotalTokens: 27410 }
  const view = M.usageView({ agy: M.withQuota(record, M.agyQuota(AGY)) }, [{ name: "Eugenio", agent: "agy" }], 0)[0]
  assert.equal(view.signIn, "")
  assert.equal(view.limits.length, 1)
  assert.equal(view.limits[0].kind, "week")
  assert.equal(record.limits.length, 0, "the record read from disk is not changed")
})

test("with no quota the record stays as the collector wrote it", () => {
  const record = { name: "Antigravity", ready: false, limits: [] }
  assert.equal(M.withQuota(record, null), record)
})
