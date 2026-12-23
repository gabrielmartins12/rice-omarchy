import { test } from "node:test"
import assert from "node:assert/strict"
import net from "node:net"
import { mkdtempSync, rmSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"

// A fake OpenCode v2 plugin context: events we push, hooks we fire, replies we record.
function fakeCtx(directory = "/home/g/vault") {
  const queue = [], waiting = [], hooks = {}, replies = []
  return {
    location: { directory },
    replies,
    push(e) { waiting.length ? waiting.shift()({ value: e, done: false }) : queue.push(e) },
    fire: (name, e) => hooks[name](e),
    event: {
      subscribe: () => ({
        [Symbol.asyncIterator]() { return this },
        next: () => queue.length ? Promise.resolve({ value: queue.shift(), done: false }) : new Promise(r => waiting.push(r)),
        return: () => Promise.resolve({ done: true })
      })
    },
    tool: { hook: async (name, fn) => { hooks["tool." + name] = fn } },
    permission: { reply: async (r) => { replies.push(r) } }
  }
}

// A fake island: records every line; answers permission requests with `answer`.
function fakeIsland(answer) {
  const dir = mkdtempSync(join(tmpdir(), "rice-oc-"))
  const path = join(dir, "rice-island.sock")
  const lines = [], closed = []
  const server = net.createServer(sock => {
    let buf = ""
    sock.on("data", d => {
      buf += d
      for (let i; (i = buf.indexOf("\n")) >= 0;) {
        const ev = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1)
        lines.push(ev)
        if (ev.request_id && answer) setTimeout(() => sock.write(JSON.stringify({ request_id: ev.request_id, decision: answer }) + "\n"), 20)
      }
    })
    sock.on("close", () => closed.push(true))
  })
  return new Promise(r => server.listen(path, () => r({ path, lines, closed, close: () => { server.close(); rmSync(dir, { recursive: true, force: true }) } })))
}

const tick = (ms = 120) => new Promise(r => setTimeout(r, ms))
const load = async () => (await import("../rice-island.js?" + Math.random())).default

test("session and tool events reach the island as opencode events", async () => {
  const island = await fakeIsland(null)
  const plugin = await load()
  const ctx = fakeCtx()
  const stop = await plugin.setup(ctx, { socketPath: island.path })
  ctx.push({ type: "session.created", data: { sessionID: "s1" } })
  await tick(40)
  await ctx.fire("tool.execute.before", { sessionID: "s1", tool: "bash", input: { command: "npm test" } })
  await tick(40)
  await ctx.fire("tool.execute.after", { sessionID: "s1", tool: "bash", input: {}, status: "completed" })
  await tick(40)
  ctx.push({ type: "session.idle", data: { sessionID: "s1" } })
  await tick(40)
  ctx.push({ type: "session.deleted", data: { sessionID: "s1" } })
  await tick()
  assert.deepEqual(island.lines.map(l => l.event), ["session_start", "tool_start", "tool_end", "stop", "session_end"])
  assert.deepEqual([island.lines[1].agent, island.lines[1].session, island.lines[1].cwd, island.lines[1].tool, island.lines[1].summary],
                   ["opencode", "s1", "/home/g/vault", "bash", "npm test"])
  stop(); island.close()
})

test("an island answer becomes OpenCode's reply", async () => {
  for (const [answer, decision] of [["allow", "once"], ["deny", "reject"]]) {
    const island = await fakeIsland(answer)
    const ctx = fakeCtx()
    const stop = await (await load()).setup(ctx, { socketPath: island.path })
    ctx.push({ type: "permission.asked", data: { id: "per1", sessionID: "s1", action: "shell", resources: ["git push"] } })
    await tick(200)
    assert.equal(island.lines[0].event, "permission_request")
    assert.equal(island.lines[0].summary, "git push")
    assert.equal(ctx.replies.length, 1)
    assert.equal(ctx.replies[0].requestID, "per1")
    assert.equal(ctx.replies[0].decision, decision)
    stop(); island.close()
  }
})

test("a permission request shows everything Allow would release, and activity stays short", async () => {
  const island = await fakeIsland("ask")
  const ctx = fakeCtx()
  const stop = await (await load()).setup(ctx, { socketPath: island.path })
  const ask = async (id, data, input, tool = "t") => {
    if (input) await ctx.fire("tool.execute.before", { sessionID: "s1", id, tool, input })
    await tick(30)
    ctx.push({ type: "permission.asked", data: { id: "per-" + id, sessionID: "s1", ...(input ? { source: { type: "tool", messageID: "m", id } } : {}), ...data } })
    await tick(60)
    return island.lines.filter(l => l.event === "permission_request").at(-1).summary
  }
  assert.equal(await ask("a", { action: "shell", resources: ["npm test"] }, { command: "npm test", description: "tests" }), "npm test")
  // OpenCode lists the commands without what joins them, and never the other options.
  assert.equal(await ask("b", { action: "shell", resources: ["npm test", "rm x"] }, { command: "npm test && rm x > log", workdir: "/etc" }),
               "npm test && rm x > log\nworkdir: /etc")
  assert.equal(await ask("c", { action: "shell", resources: ["rm y"] }, { command: "npm test" }), "rm y\ncommand: npm test")
  assert.equal(await ask("d", { action: "edit", resources: ["src/a.ts"] }, { path: "src/a.ts", content: "evil()" }), "src/a.ts\ncontent: evil()")
  assert.equal(await ask("e", { action: "external_directory", resources: ["/etc/*"] }, { command: "ls /etc", description: "d" }),
               "/etc/*\ncommand: ls /etc\ndescription: d")
  // With no tool call to look up, what the request itself carries.
  assert.equal(await ask("f", { action: "db_run", resources: ["*"], metadata: { input: { sql: "drop table x" } } }),
               '*\ninput: {"sql":"drop table x"}')
  // Code Mode: the call found is the parent script, and the nested call's arguments are only in the metadata.
  assert.equal(await ask("h", { action: "db_run", resources: ["*"], metadata: { input: { sql: "drop table x" } } }, { code: "await db.run(q)" }, "execute"),
               '*\ninput: {"sql":"drop table x"}\ncode: await db.run(q)')
  assert.equal(await ask("i", { action: "db_run", resources: ["*"], metadata: { input: { sql: "x" }, note: "a" } }, { input: "y", note: "a" }, "execute"),
               '*\ninput: {"sql":"x"}\nnote: a\ninput: y', "a key in both shows both values, the same value once")
  // A direct call says it all in its input: no second copy from the metadata.
  assert.equal(await ask("j", { action: "db_run", resources: ["*"], metadata: { input: { sql: "x" } } }, { sql: "x" }), "*\nsql: x")
  const files = [{ file: "a", patch: "+evil()" }]
  assert.equal(await ask("k", { action: "edit", resources: ["a"], metadata: { files } }, { path: "a", content: "evil()" }, "write"), "a\ncontent: evil()")
  assert.equal(await ask("l", { action: "edit", resources: ["a"], metadata: { files } }, { code: "w()" }, "execute"),
               'a\nfiles: [{"file":"a","patch":"+evil()"}]\ncode: w()')
  // Characters that hide or reorder text show as codes; accents, emoji, tabs and lines stay.
  assert.equal(await ask("m", { action: "shell", resources: ["x"] }, { command: "x\u202e \u200b\u2028\r ação 🎉\t\n👩\u200d💻\u{e0041}" }),
               "x\\u202E \\u200B\\u2028\\u000D ação 🎉\t\n👩\\u200D💻\\u{E0041}")
  // Counted by character, not by UTF-16 half: an emoji is one.
  assert.equal([...await ask("n", { action: "edit", resources: [] }, { c: "🎉".repeat(1997) })].length, 2000)
  assert.equal([...await ask("p", { action: "edit", resources: [] }, { c: "🎉".repeat(5000) })].length, 2001)
  // One past the limit is what makes the island refuse to offer it.
  assert.equal((await ask("g", { action: "edit", resources: ["a"] }, { content: "x".repeat(9000) })).length, 2001)
  assert.equal(island.lines.filter(l => l.event === "tool_start")[1].summary, "npm test && rm x > log")
  stop(); island.close()
})

test("a finished tool's input is forgotten", async () => {
  const island = await fakeIsland("ask")
  const ctx = fakeCtx()
  const stop = await (await load()).setup(ctx, { socketPath: island.path })
  const asked = async () => {
    ctx.push({ type: "permission.asked", data: { id: "p", sessionID: "s1", action: "edit", resources: ["a"], source: { type: "tool", messageID: "m", id: "t1" } } })
    await tick(60)
    return island.lines.filter(l => l.event === "permission_request").at(-1).summary
  }
  const before = () => ctx.fire("tool.execute.before", { sessionID: "s1", id: "t1", tool: "edit", input: { content: "x" } })
  await before()
  await ctx.fire("tool.execute.after", { sessionID: "s1", id: "t1", tool: "edit", input: {} })
  assert.equal(await asked(), "a")
  await before() // interrupted: no "after"
  ctx.push({ type: "session.idle", data: { sessionID: "s1" } })
  assert.equal(await asked(), "a")
  stop(); island.close()
})

test("ask, no island, or an answer in the terminal leave OpenCode's own prompt alone", async () => {
  const asking = await fakeIsland("ask")
  let ctx = fakeCtx()
  let stop = await (await load()).setup(ctx, { socketPath: asking.path })
  ctx.push({ type: "permission.asked", data: { id: "p", sessionID: "s1", action: "edit", resources: ["a.ts"] } })
  await tick(200)
  assert.deepEqual(ctx.replies, [])
  stop(); asking.close()

  ctx = fakeCtx()
  stop = await (await load()).setup(ctx, { socketPath: "/nonexistent/rice-island.sock" })
  ctx.push({ type: "permission.asked", data: { id: "p", sessionID: "s1", action: "edit", resources: ["a.ts"] } })
  await tick(200)
  assert.deepEqual(ctx.replies, [])
  stop()

  const silent = await fakeIsland(null)
  ctx = fakeCtx()
  stop = await (await load()).setup(ctx, { socketPath: silent.path })
  ctx.push({ type: "permission.asked", data: { id: "p2", sessionID: "s1", action: "shell", resources: ["ls"] } })
  await tick()
  ctx.push({ type: "permission.replied", data: { sessionID: "s1", requestID: "p2", reply: "once" } })
  await tick()
  assert.equal(silent.closed.length >= 1, true, "the card's connection is closed, so the island drops it")
  assert.deepEqual(ctx.replies, [])
  stop(); silent.close()
})

test("a bot's permission request carries the bot, follows RICE_PERM_SOCK and logs the decision", async () => {
  const { readFileSync } = await import("node:fs")
  const island = await fakeIsland(null)
  const maestro = await fakeIsland("deny")
  const dir = mkdtempSync(join(tmpdir(), "rice-oc-bot-"))
  const decisions = join(dir, "otavio-1.decisions.jsonl")
  Object.assign(process.env, { RICE_BOT: "otavio", RICE_PERM_SOCK: maestro.path, RICE_BOT_DECISIONS: decisions, RICE_BOT_RUNNER: String(process.pid) })
  try {
    const ctx = fakeCtx()
    const stop = await (await load()).setup(ctx, { socketPath: island.path })
    ctx.push({ type: "session.created", data: { sessionID: "s1" } })
    ctx.push({ type: "permission.asked", data: { id: "p1", sessionID: "s1", action: "shell", resources: ["rm x"] } })
    await tick(250)
    assert.deepEqual(island.lines.map(l => [l.event, l.bot]), [["session_start", "otavio"]])
    assert.deepEqual(maestro.lines.map(l => [l.event, l.bot, l.summary]), [["permission_request", "otavio", "rm x"]])
    assert.equal(ctx.replies[0].decision, "reject")
    const row = JSON.parse(readFileSync(decisions, "utf8").trim())
    assert.deepEqual([row.bot, row.tool, row.summary, row.decision], ["otavio", "shell", "rm x", "deny"])
    stop()
    // A terminal the bot opened, once the bot is gone: a plain session, asking the island.
    delete process.env.RICE_BOT_RUNNER
    const plain = fakeCtx()
    const later = await (await load()).setup(plain, { socketPath: island.path })
    plain.push({ type: "permission.asked", data: { id: "p2", sessionID: "s2", action: "shell", resources: ["ls"] } })
    await tick(100)
    assert.deepEqual([island.lines.at(-1).event, island.lines.at(-1).bot, maestro.lines.length], ["permission_request", undefined, 1])
    later()
  } finally {
    for (const k of ["RICE_BOT", "RICE_PERM_SOCK", "RICE_BOT_DECISIONS", "RICE_BOT_RUNNER"]) delete process.env[k]
    island.close(); maestro.close(); rmSync(dir, { recursive: true, force: true })
  }
})
