import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"

const src = readFileSync(fileURLToPath(new URL("../Model.js", import.meta.url)), "utf8").replace(".pragma library", "")
const M = new Function(src + "\nreturn { pickScreen, monitorFrom }")()

test("pickScreen", () => {
  assert.equal(M.pickScreen(["HDMI-A-1", "DP-1"], "DP-1"), 1)
  assert.equal(M.pickScreen(["HDMI-A-1", "DP-1"], ""), 0)
  assert.equal(M.pickScreen(["HDMI-A-1"], "DP-9"), 0)
  assert.equal(M.pickScreen([], "DP-1"), -1)
})

test("monitorFrom reads the rice.desktop entry of shell.json", () => {
  const json = plugins => JSON.stringify({ plugins })
  assert.equal(M.monitorFrom(json(["rice.island", { id: "rice.desktop", monitor: "DP-1" }])), "DP-1")
  assert.equal(M.monitorFrom(json(["rice.desktop"])), "")
  assert.equal(M.monitorFrom(json([null, { id: "rice.desktop" }])), "")
  assert.equal(M.monitorFrom("{}"), "")
  for (const monitor of [1, {}, ["DP-1"], true])
    assert.equal(M.monitorFrom(json([{ id: "rice.desktop", monitor }])), "")
})

test("monitorFrom gives null on bad JSON, so the last choice is kept", () => {
  assert.equal(M.monitorFrom("{ half written"), null)
  assert.equal(M.monitorFrom("null"), null)
})
