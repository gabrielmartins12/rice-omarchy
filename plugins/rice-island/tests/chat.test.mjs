// Run: node --test tests/
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../Model.js", import.meta.url), "utf8").replace(".pragma library", "")
const Model = new Function(src + "; return { splitFiles, modesFor, effortsFor, sayCommand, isImage, modelName, parseChatNote, channelMessages, canGoBack }")()

test("attached files leave the text and come back as a list", () => {
  const m = Model.splitFiles("o que é isso?\n\nArquivos anexados:\n📎 /tmp/a b.png\n📎 /tmp/c.pdf")
  assert.equal(m.text, "o que é isso?")
  assert.deepEqual(m.files, ["/tmp/a b.png", "/tmp/c.pdf"])
  assert.deepEqual(Model.splitFiles("só texto"), { text: "só texto", files: [] })
})

test("the chat offers only the modes under the bot's ceiling", () => {
  assert.deepEqual(Model.modesFor("editar"), ["ler", "editar"])
  assert.deepEqual(Model.modesFor("editar+comandos"), ["ler", "editar", "editar+comandos"])
  assert.deepEqual(Model.modesFor("ler"), ["ler"])
})

const LIVE = [{ id: "claude-opus-5-6", name: "Opus 5.6", efforts: ["low", "medium", "high", "xhigh", "max"] },
              { id: "claude-haiku-4-5-20251001", name: "Haiku 4.5", efforts: [] },
              { id: "x-ultra", name: "X", efforts: ["low", "ultra"] }]

test("effort comes from the model the agent says it has", () => {
  assert.deepEqual(Model.effortsFor("claude", LIVE, "claude-haiku-4-5-20251001"), [])
  assert.deepEqual(Model.effortsFor("claude", LIVE, "claude-opus-5-6"), ["low", "medium", "high", "xhigh", "max"])
  // no model picked (or an alias like "opus"): every effort any model has, in order
  assert.deepEqual(Model.effortsFor("claude", LIVE, ""), ["low", "medium", "high", "xhigh", "max", "ultra"])
  // before the list arrives: what the agent's CLI takes
  assert.equal(Model.effortsFor("opencode").length, 0)
  assert.ok(Model.effortsFor("codex").includes("max"))
})

test("a model reads by the name its agent gives it", () => {
  assert.equal(Model.modelName("claude-haiku-4-5-20251001", LIVE), "Haiku 4.5")
  assert.equal(Model.modelName("claude-opus-4-8", LIVE), "Opus 4.8")
})

test("a message from the island carries the choice as flags and the text last", () => {
  const argv = Model.sayCommand("/r/", "claudio", "--olha", { model: "opus", effort: "high", profile: "ler", files: ["/tmp/a.png"] })
  assert.deepEqual(argv, ["/r/rice-bot", "say", "claudio", "--from-island", "--modelo", "opus", "--esforco", "high",
                          "--perfil", "ler", "--anexo", "/tmp/a.png", "--", "--olha"])
  assert.deepEqual(Model.sayCommand("/r/", "claudio", "oi", {}), ["/r/rice-bot", "say", "claudio", "--from-island", "--", "oi"])
})

test("images are told apart by their name", () => {
  assert.ok(Model.isImage("/x/Foto.JPG"))
  assert.ok(!Model.isImage("/x/notas.pdf"))
})

test("a model reads as people say it", () => {
  assert.equal(Model.modelName("claude-opus-5-5"), "Opus 5.5")
  assert.equal(Model.modelName("opus"), "Opus")
  assert.equal(Model.modelName("github-copilot/claude-fable-5.2"), "Fable 5.2")
  assert.equal(Model.modelName("gpt-5.3-codex"), "GPT 5.3 Codex")
  assert.equal(Model.modelName("gemini-4-hydrogen-high"), "Gemini 4 Hydrogen High")
  assert.equal(Model.modelName(""), "")
  assert.equal(Model.modelName("claude-haiku-4-5"), "Haiku 4.5")
})

const TEAM = [{ id: "claudio", name: "Claudio" }, { id: "gepeto", name: "Gepeto" }]
const NOTE = [
  "## Conversa",
  "### 10:00 · Você pela ilha → [[Bots/Equipe/Claudio|Claudio]]", "> oi",
  "### 10:01 · [[Bots/Equipe/Claudio|Claudio]] →", "> olá",
  "### 10:02 · [[Bots/Equipe/Gepeto|Gepeto]] →", "> eu também",
  "### 10:03 · [[Bots/Equipe/Claudio|Claudio]] ↻ nova conversa", "> começa do zero",
  "### 10:04 · Você pela ilha → [[Bots/Equipe/Claudio|Claudio]]", "> de novo",
].join("\n")

test("a new conversation shows up as a reset mark for its bot", () => {
  const all = Model.parseChatNote(NOTE, TEAM)
  assert.equal(all[3].kind, "reset")
  assert.equal(all[3].botId, "claudio")
})

test("a bot's chat starts blank after its new conversation; Todos keeps everything but the mark", () => {
  const all = Model.parseChatNote(NOTE, TEAM)
  assert.deepEqual(Model.channelMessages(all, "claudio").map(m => m.text), ["de novo"])
  assert.deepEqual(Model.channelMessages(all, "gepeto").map(m => m.text), ["eu também"])
  assert.deepEqual(Model.channelMessages(all, "all").map(m => m.text), ["oi", "olá", "eu também", "de novo"])
})

test("going back shows the previous conversation again and drops the new one", () => {
  const note = NOTE + "\n" + [
    "### 10:05 · [[Bots/Equipe/Claudio|Claudio]] ↺ voltou à conversa anterior", "> retoma a conversa anterior",
    "### 10:06 · Você pela ilha → [[Bots/Equipe/Claudio|Claudio]]", "> lembra?",
  ].join("\n")
  const all = Model.parseChatNote(note, TEAM)
  assert.equal(all[5].kind, "back")
  assert.deepEqual(Model.channelMessages(all, "claudio").map(m => m.text), ["oi", "olá", "lembra?"])
  assert.equal(Model.canGoBack(all, "claudio"), false)
  assert.equal(Model.canGoBack(Model.parseChatNote(NOTE, TEAM), "claudio"), true)
  assert.equal(Model.canGoBack(all, "gepeto"), false)
})
