import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Agora.js", import.meta.url), "utf8").replace(".pragma library", "")
const A = new Function(src + "; return { localSend, askView }")()

const NOW = Date.parse("2026-12-19T17:42:00")
const entry = (o) => JSON.stringify(Object.assign({ id: "x", fileName: "a.jpg", fileType: "image", isMessage: false,
  fileSize: 1, senderAlias: "Celular", timestamp: "2026-12-19T17:40:00.000" }, o))

test("LocalSend: only the alias and the last receive come out, never the key", () => {
  const prefs = JSON.stringify({ "flutter.ls_alias": "PC-sala", "flutter.ls_security_context": "-----BEGIN " + "PRIVATE KEY-----" })
  const out = A.localSend(prefs, NOW)
  assert.deepEqual(out, { alias: "PC-sala", last: null })
  assert.doesNotMatch(JSON.stringify(out), /PRIVATE/)
})

test("LocalSend: unreadable or foreign text is no alias and no history", () => {
  assert.deepEqual(A.localSend("", NOW), { alias: "", last: null })
  assert.deepEqual(A.localSend("{oops", NOW), { alias: "", last: null })
  assert.deepEqual(A.localSend("[1,2]", NOW), { alias: "", last: null })
  assert.deepEqual(A.localSend(JSON.stringify({ "flutter.ls_alias": 7 }), NOW), { alias: "", last: null })
})

test("LocalSend: the newest batch from one sender, counted and aged", () => {
  const prefs = JSON.stringify({ "flutter.ls_alias": "PC", "flutter.ls_receive_history": [
    entry({ timestamp: "2026-12-19T17:40:00.000" }), entry({ timestamp: "2026-12-19T17:39:50.000" }),
    entry({ timestamp: "2026-12-19T17:39:30.000" }), entry({ senderAlias: "Notebook", timestamp: "2026-12-19T17:00:00.000" })] })
  assert.deepEqual(A.localSend(prefs, NOW).last, { count: 3, kind: "image", from: "Celular", at: Date.parse("2026-12-19T17:40:00") })
})

test("LocalSend: mixed kinds are files; an old receive or a broken entry is skipped", () => {
  const mixed = JSON.stringify({ "flutter.ls_receive_history": [entry({ fileType: "pdf" }), entry({}), "{bad"] })
  assert.equal(A.localSend(mixed, NOW).last.kind, "file")
  assert.equal(A.localSend(mixed, NOW).last.count, 2)
  const old = JSON.stringify({ "flutter.ls_receive_history": [entry({ timestamp: "2026-12-17T10:00:00.000" })] })
  assert.equal(A.localSend(old, NOW).last, null)
})

test("the waiting request: a bot's name, the command, and the folder under ~", () => {
  const team = [{ id: "otavio", name: "Otavio" }]
  const req = { agent: "opencode", bot: "otavio", tool: "Bash", summary: "npm test -- --watch\nmore", cwd: "/home/u/Work/parser" }
  assert.deepEqual(A.askView(req, team, "/home/u"), { name: "Otavio", run: true, what: "npm test -- --watch", where: "~/Work/parser" })
})

test("the waiting request: an agent session names its tool; no cwd is no folder", () => {
  const req = { agent: "claude", tool: "Edit", summary: "src/a.ts" }
  assert.deepEqual(A.askView(req, [], "/home/u"), { name: "", run: false, what: "Edit: src/a.ts", where: "" })
  assert.equal(A.askView({ tool: "Bash", cwd: "/srv/x" }, null, "/home/u").where, "/srv/x")
  assert.equal(A.askView({ tool: "Bash", cwd: "/home/user" }, null, "/home/u").where, "/home/user")
})
