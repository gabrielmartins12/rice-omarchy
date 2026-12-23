// Run: node --test tests/
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

// Model.js is a QML JS library (`.pragma library`); load it as a plain script.
const src = readFileSync(new URL("../Model.js", import.meta.url), "utf8").replace(".pragma library", "")
const Model = new Function(src + "; return { windowAddress }")()

test("adds the 0x Hyprland expects to a bare Quickshell address", () => {
  assert.equal(Model.windowAddress("5600ba0fc730"), "0x5600ba0fc730")
  assert.equal(Model.windowAddress("0x5600ba0fc730"), "0x5600ba0fc730")
})

test("rejects anything that is not a hex address", () => {
  for (const bad of ["", null, undefined, "abc xyz", '0x12" })', "address:0x12", "0x"]) {
    assert.equal(Model.windowAddress(bad), "", String(bad))
  }
})
