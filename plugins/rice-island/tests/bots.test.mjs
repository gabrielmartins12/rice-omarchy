// The Bots page: one row per bot (role, one status line, at most one action) and the maestro line.
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Model.js", import.meta.url), "utf8").replace(".pragma library", "")
const Model = new Function(src + "; return { botLine, homePath, loginCommand }")()

const PT = {
  "bot.idle": "livre", "bot.working": "trabalhando", "bot.thinking": "pensando", "bot.waiting": "esperando você",
  "bot.happy": "pronto", "bot.blocked": "travado", "bot.talking": "falando",
  "bots.waitingYou": "Esperando você:", "bots.wantsRun": "quer rodar %1", "bots.wantsTool": "quer usar %1 em %2",
  "bots.noLogin": "Sem login no %1 agora.", "bots.noTask": "Sem tarefa agora."
}
const t = k => PT[k] ?? k
const codexOut = { agent: "codex", name: "Codex", signIn: "Run `codex login` to authenticate." }

test("a free bot with nothing to do reads as livre and says so", () => {
  assert.deepEqual(Model.botLine({ state: "idle" }, null, null, t),
    { role: "livre", lead: "", text: "Sem tarefa agora.", action: "" })
  assert.equal(Model.botLine(undefined, null, null, t).role, "livre")
})

test("a working bot shows its role and its task", () => {
  const line = Model.botLine({ state: "working", role: "escritor", task: "Escrevendo duration.py\nmais" }, null, null, t)
  assert.equal(line.role, "escritor")
  assert.equal(line.text, "Escrevendo duration.py")
  assert.equal(line.action, "")
})

test("what a bot last said comes in curly quotes", () => {
  const line = Model.botLine({ state: "idle", role: "revisor", say: "Parece OK. Falta tratar o texto vazio.", task: "revisar" }, null, null, t)
  assert.equal(line.text, "“Parece OK. Falta tratar o texto vazio.”")
})

test("a line that already quotes something is not wrapped in quotes again", () => {
  const say = "Achei 2 notas: “2026-12-18 parser” e “Decisão: formato de hora”."
  assert.equal(Model.botLine({ state: "idle", say }, null, null, t).text, say)
  assert.equal(Model.botLine({ state: "idle", say: 'achei "x"' }, null, null, t).text, 'achei "x"')
})

test("a waiting request leads, with the command, and offers to see it", () => {
  const req = { request_id: "r1", bot: "otavio", tool: "Bash", summary: "npm test -- --watch" }
  assert.deepEqual(Model.botLine({ state: "waiting", role: "testador" }, req, codexOut, t),
    { role: "testador", lead: "Esperando você:", text: "quer rodar npm test -- --watch", action: "request" })
  assert.equal(Model.botLine({ state: "waiting" }, { tool: "Edit", summary: "/w/duration.py" }, null, t).text,
    "quer usar Edit em /w/duration.py")
})

test("waiting with no request on the island (the remote maestro has it) shows the task, no action", () => {
  const line = Model.botLine({ state: "waiting", task: "Bash — npm test" }, null, null, t)
  assert.equal(line.lead, "")
  assert.equal(line.role, "", "busy with no role: no role, not the state twice")
  assert.equal(line.text, "Bash — npm test")
  assert.equal(line.action, "")
})

test("an agent with no sign-in: the free bot says so and offers to sign in", () => {
  assert.deepEqual(Model.botLine({ state: "idle" }, null, codexOut, t),
    { role: "livre", lead: "", text: "Sem login no Codex agora.", action: "login" })
  assert.equal(Model.botLine({ state: "idle" }, null, { name: "Codex", signIn: "" }, t).action, "")
})

test("a bot at work is signed in, whatever a stale usage record says", () => {
  const line = Model.botLine({ state: "working", task: "x" }, null, codexOut, t)
  assert.equal(line.text, "x")
  assert.equal(line.action, "")
})

test("the maestro's folder reads from home", () => {
  assert.equal(Model.homePath("/home/g/Work/parser", "/home/g"), "~/Work/parser")
  assert.equal(Model.homePath("/home/g", "/home/g/"), "~")
  assert.equal(Model.homePath("/home/gx/a", "/home/g"), "/home/gx/a")
  assert.equal(Model.homePath("/srv/a", ""), "/srv/a")
})

test("signing in runs the agent's own login in a terminal, as an argv list", () => {
  assert.deepEqual(Model.loginCommand("codex"), ["xdg-terminal-exec", "codex", "login"])
  assert.deepEqual(Model.loginCommand("opencode"), ["xdg-terminal-exec", "opencode", "auth", "login"])
  assert.deepEqual(Model.loginCommand("claude"), ["xdg-terminal-exec", "claude"])
  assert.deepEqual(Model.loginCommand("agy"), ["xdg-terminal-exec", "agy"])
  assert.deepEqual(Model.loginCommand("rm -rf"), [])
})
