// Every label the island asks for exists in both languages, and the two files agree.
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync, readdirSync } from "node:fs"
import { join, dirname } from "node:path"
import { fileURLToPath } from "node:url"

const dir = join(dirname(fileURLToPath(import.meta.url)), "..")
const pt = JSON.parse(readFileSync(join(dir, "i18n/pt-BR.json"), "utf8"))
const en = JSON.parse(readFileSync(join(dir, "i18n/en.json"), "utf8"))

test("both languages carry the same keys", () => {
  assert.deepEqual(Object.keys(pt).sort(), Object.keys(en).sort())
})

test("every literal label the QML asks for exists", () => {
  const used = new Set()
  // The OmarchyAgents files are Omarchy's own panel and speak through Omarchy's translations.
  for (const f of readdirSync(dir).filter(f => f.endsWith(".qml") && !f.startsWith("OmarchyAgents"))) {
    for (const m of readFileSync(join(dir, f), "utf8").matchAll(/\bt\("([\w.]+)"\)/g)) used.add(m[1])
  }
  const missing = [...used].filter(k => !(k in pt)).sort()
  assert.deepEqual(missing, [])
})
