// OpenCode 2.6 (v2 plugin API) → rice island.
// Installed as ~/.config/opencode/plugins/rice-island.js (a link to this file).
//
// Events are fire-and-forget. A permission request goes to the island without
// holding OpenCode up: its own prompt stays in the terminal, and whichever
// answers first wins. An island allow/deny becomes ctx.permission.reply; an
// answer in the terminal closes the island's connection, so its card goes.
// No island, a bad reply or 10 minutes: nothing is sent, the terminal decides.
// As a rice bot (RICE_BOT set), events carry the bot, the request goes to
// RICE_PERM_SOCK when set (a remote maestro) and the decision is logged in
// RICE_BOT_DECISIONS for rice-bot.
import net from "node:net"
import { randomUUID } from "node:crypto"
import { appendFileSync, existsSync, mkdirSync } from "node:fs"
import { dirname, join } from "node:path"

const SUMMARY_KEYS = ["command", "filePath", "file_path", "path", "url", "pattern", "query", "description"]
const WAIT_MS = 600_000
const ON = {
  "session.created": "session_start", "session.execution.started": "prompt", "session.idle": "stop",
  "session.execution.failed": "error", "session.deleted": "session_end"
}

function defaultSocket() {
  return join(process.env.XDG_RUNTIME_DIR || `/run/user/${process.getuid()}`, "rice-island.sock")
}

function summary(input) {
  if (!input || typeof input !== "object") return ""
  for (const key of SUMMARY_KEYS) if (typeof input[key] === "string" && input[key]) return input[key]
  const text = JSON.stringify(input)
  return text === "{}" ? "" : text
}

const SHOW_LIMIT = 2000 // the island's own limit (TEXT_LIMITS.summary in Model.js)

// Characters that are invisible or reorder the text show as their code; a new line and a tab stay. Also the joiner
// inside some emoji, which then shows in parts: nothing disappears from the card.
function visible(text) {
  return text.replace(/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/gu, c => {
    if (c === "\n" || c === "\t") return c
    const code = c.codePointAt(0), hex = code.toString(16).toUpperCase()
    return code < 0x10000 ? "\\u" + hex.padStart(4, "0") : "\\u{" + hex + "}"
  })
}

// What Allow would release, for the card. OpenCode's request names only the resource it matched: "*" for any MCP
// tool, a path for an edit, and a shell's commands without what joins them. The rest is in the request's metadata
// and in the input of the tool call it points at; in Code Mode that call is the whole script, so both are shown.
// One past the limit, counted by character, makes the island answer "ask" instead of offering it.
function requestText(d, call) {
  const named = Array.isArray(d.resources) ? d.resources.map(String) : []
  const input = { ...call?.input }, meta = { ...d.metadata }
  // A direct call already says these in its input: OpenCode's copy of it, and the diff made from it.
  if (call && JSON.stringify(meta.input) === JSON.stringify(call.input)) delete meta.input
  if (d.action === "edit" && ["edit", "write", "patch"].includes(call?.tool)) for (const k of ["files", "diff", "filepath"]) delete meta[k]
  let first = named.join(" ")
  const command = input.command ?? meta.command
  if (d.action === "shell" && typeof command === "string" && named.every(r => command.includes(r))) {
    first = command
    delete input.description // the model's words about the command, not something that runs
  }
  const rest = [...Object.entries(meta), ...Object.entries(input)].filter(([, v]) => v !== first)
    .map(([k, v]) => k + ": " + (typeof v === "string" ? v : JSON.stringify(v)))
  const text = [first, ...new Set(rest)].filter(Boolean).join("\n")
  return Array.from(visible(text.slice(0, 2 * (SHOW_LIMIT + 1)))).slice(0, SHOW_LIMIT + 1).join("")
}

function line(event) {
  return JSON.stringify({ v: 1, ts: Date.now() / 1000, ...event }) + "\n"
}

function send(path, event) {
  const sock = net.createConnection({ path })
  sock.on("error", () => {})
  sock.on("connect", () => sock.end(line(event)))
}

// → "allow" | "deny" | "ask", never rejects. onOpen(withdraw) lets the caller drop the card.
function request(path, event, onOpen) {
  return new Promise(resolve => {
    const id = randomUUID().replace(/-/g, "")
    const sock = net.createConnection({ path })
    let buffer = "", done = false
    const finish = (decision) => {
      if (done) return
      done = true
      clearTimeout(timer)
      sock.destroy()
      resolve(decision)
    }
    const timer = setTimeout(() => finish("ask"), WAIT_MS)
    onOpen(() => finish("ask"))
    sock.on("error", () => finish("ask"))
    sock.on("close", () => finish("ask"))
    sock.on("connect", () => sock.write(line({ ...event, request_id: id })))
    sock.on("data", chunk => {
      buffer += chunk
      for (let i; (i = buffer.indexOf("\n")) >= 0;) {
        const text = buffer.slice(0, i)
        buffer = buffer.slice(i + 1)
        let reply
        try { reply = JSON.parse(text) } catch { return finish("ask") }
        if (reply && reply.request_id === id) {
          return finish(["allow", "deny", "ask"].includes(reply.decision) ? reply.decision : "ask")
        }
      }
    })
  })
}

export default {
  id: "rice-island",
  async setup(ctx, options = {}) {
    const path = options.socketPath || defaultSocket()
    const cwd = ctx.location?.directory || ""
    // A terminal the bot opened inherits its environment and outlives it: then this is no bot (botlib/identidade.py).
    const env = !process.env.RICE_BOT || (/^\d+$/.test(process.env.RICE_BOT_RUNNER || "") && existsSync("/proc/" + process.env.RICE_BOT_RUNNER)) ? process.env : {}
    const bot = env.RICE_BOT || ""
    const permPath = env.RICE_PERM_SOCK || path
    const decisions = env.RICE_BOT_DECISIONS || ""
    const base = (sessionID) => ({ agent: "opencode", session: String(sessionID || ""), cwd, ...(bot ? { bot } : {}) })
    const open = new Map() // OpenCode permission id → withdraw the card
    const inputs = new Map() // tool call → { sessionID, tool, input }, while it runs: a permission request points at it
    const callKey = (sessionID, id) => sessionID + ":" + id
    const controller = new AbortController()

    await ctx.tool.hook("execute.before", e => {
      if (e.id && e.input && typeof e.input === "object") inputs.set(callKey(e.sessionID, e.id), { sessionID: e.sessionID, tool: e.tool, input: e.input })
      send(path, { ...base(e.sessionID), event: "tool_start", tool: String(e.tool || ""), summary: summary(e.input) })
    })
    await ctx.tool.hook("execute.after", e => {
      inputs.delete(callKey(e.sessionID, e.id))
      send(path, { ...base(e.sessionID), event: "tool_end" })
    })

    const reply = (r) => Promise.resolve().then(() => ctx.permission.reply(r)).catch(() => {})

    function ask(d) {
      const event = { ...base(d.sessionID), event: "permission_request", tool: String(d.action || ""),
                      summary: requestText(d, inputs.get(callKey(d.sessionID, d.source?.id))) }
      request(permPath, event, withdraw => open.set(d.id, withdraw)).then(decision => {
        open.delete(d.id)
        if (bot && decisions) {
          try {
            mkdirSync(dirname(decisions), { recursive: true, mode: 0o700 })
            appendFileSync(decisions, JSON.stringify({ bot, tool: event.tool, summary: event.summary, decision }) + "\n")
          } catch {}
        }
        if (decision === "allow") reply({ sessionID: d.sessionID, requestID: d.id, decision: "once" })
        else if (decision === "deny") reply({ sessionID: d.sessionID, requestID: d.id, decision: "reject",
                                               message: "The user denied this from the rice island." })
      })
    }

    ;(async () => {
      try {
        const types = [...Object.keys(ON), "permission.asked", "permission.replied"]
        for await (const e of ctx.event.subscribe({ types, signal: controller.signal })) {
          const d = e.data || {}
          // A turn that ended, also one interrupted with no "after".
          if (["stop", "error", "session_end"].includes(ON[e.type]))
            for (const [key, call] of inputs) if (call.sessionID === d.sessionID) inputs.delete(key)
          if (ON[e.type]) send(path, { ...base(d.sessionID), event: ON[e.type] })
          else if (e.type === "permission.asked") ask(d)
          else if (e.type === "permission.replied") open.get(d.requestID)?.()
        }
      } catch {
        // subscription ended: OpenCode is shutting the plugin down
      }
    })()

    return () => {
      controller.abort()
      for (const withdraw of open.values()) withdraw()
    }
  }
}
