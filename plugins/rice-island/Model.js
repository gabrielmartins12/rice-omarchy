.pragma library

// The player the island shows: the one playing, else the last one with a track.
function pickPlayer(players) {
  var list = players || []
  var withTrack = null
  for (var i = 0; i < list.length; i++) {
    if (list[i].isPlaying) return list[i]
    if (list[i].trackTitle) withTrack = list[i]
  }
  return withTrack
}

// One island per bar, one bar per screen, but only one IPC handler wins the
// target: it routes calls to the island on the focused screen through here.
// A .pragma library is shared by every instance in the shell.
var islands = ({})

function register(screen, island) { islands[screen] = island }

function unregister(screen, island) { if (islands[screen] === island) delete islands[screen] }

function islandFor(screen) {
  if (islands[screen]) return islands[screen]
  for (var key in islands) return islands[key]
  return null
}

// "Rice Noren" → "rice-noren", the way omarchy-theme-set names a theme.
function themeSlug(name) {
  return String(name || "").trim().toLowerCase().replace(/\s+/g, "-")
}

// The rice worlds from `omarchy theme list`, labelled by their short name.
function themeOptions(listText) {
  return String(listText || "").split("\n")
    .map(function(line) { return line.trim() })
    .filter(function(line) { return /^Rice /.test(line) })
    .map(function(line) { return { value: themeSlug(line), label: line.replace(/^Rice /, "") } })
}

// The fullest limit across every agent in a usageView, or null with none.
function usagePeak(view) {
  var peak = null
  ;(view || []).forEach(function(v) { (v.limits || []).forEach(function(l) { if (peak === null || l.percent > peak) peak = l.percent }) })
  return peak
}

// --- Agents protocol -------------------------------------------------------
var EVENTS = ["session_start", "prompt", "tool_start", "tool_end", "waiting",
              "permission_request", "stop", "session_end", "error", "bot_state", "bot_say", "voz"]
var BOT_EVENTS = ["bot_state", "bot_say"]
var BOT_ID = /^[a-z][a-z0-9-]{0,31}$/
var BOT_STATES = ["idle", "thinking", "working", "talking", "waiting", "blocked", "happy"]
var MAX_LINE = 8192
var TEXT_LIMITS = { agent: 32, session: 128, cwd: 512, tool: 256, summary: 2000,
                    bot: 32, state: 16, task: 200, role: 40, text: 2000, to: 32 }

// One line off the socket → a trusted-shape event, or null. Unknown fields
// are dropped, text is cut to size; the text stays untrusted for display.
function sanitize(raw) {
  var text = String(raw || "")
  if (text.length > MAX_LINE) return null
  var data
  try { data = JSON.parse(text) } catch (e) { return null }
  if (!data || typeof data !== "object" || Array.isArray(data)) return null
  if (EVENTS.indexOf(data.event) === -1) return null
  var ts = typeof data.ts === "number" ? data.ts : Date.now() / 1000
  // The maestro's voice: two booleans and nothing else.
  if (data.event === "voz") {
    if (typeof data.on !== "boolean" || typeof data.speaking !== "boolean") return null
    return { event: "voz", on: data.on, speaking: data.speaking, ts: ts }
  }
  var out = { event: data.event }
  for (var key in TEXT_LIMITS) {
    if (typeof data[key] === "string") out[key] = Array.from(data[key]).slice(0, TEXT_LIMITS[key]).join("") // by character, never half an emoji
  }
  if (out.bot !== undefined && !BOT_ID.test(out.bot)) delete out.bot
  // A bot's own events need a valid bot and no agent session; an agent's need both.
  if (BOT_EVENTS.indexOf(data.event) !== -1) {
    if (!out.bot) return null
    if (data.event === "bot_state" && BOT_STATES.indexOf(out.state) === -1) return null
  } else if (!out.agent || !out.session) return null
  if (typeof data.pid === "number" && data.pid > 0) out.pid = Math.floor(data.pid)
  out.ts = ts
  if (data.event === "permission_request") {
    if (typeof data.request_id !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(data.request_id)) return null
    out.request_id = data.request_id
    // Never ask to approve a cut command or tool name: the island answers "ask" instead.
    if ((typeof data.summary === "string" && data.summary !== out.summary) || (typeof data.tool === "string" && data.tool !== out.tool)) out.tooLong = true
  }
  return out
}

// --- Avatars ------------------------------------------------------------------
var STATUS_FOR = {
  session_start: "idle", prompt: "thinking", tool_start: "working", tool_end: "thinking",
  waiting: "waiting", permission_request: "waiting", stop: "done", error: "blocked"
}
var DONE_SECONDS = 3
// An agent that vanished without session_end (killed, terminal closed, or none
// like agy) leaves the island after this long with no event, whatever its status.
var STALE_SECONDS = 30 * 60

// state: { sessions: { "agent:session": session }, order: n }
// "tick" ({event:"tick", ts}) is internal: it turns an old "done" into "idle".
function reduce(state, event) {
  var sessions = Object.assign({}, state && state.sessions)
  var order = state && state.order || 0
  if (event.event === "tick") {
    for (var k in sessions) {
      if (sessions[k].status === "done" && event.ts - sessions[k].since >= DONE_SECONDS)
        sessions[k] = Object.assign({}, sessions[k], { status: "idle", since: event.ts })
      if (event.ts - (sessions[k].seen || sessions[k].since) >= STALE_SECONDS)
        delete sessions[k]
    }
    return { sessions: sessions, order: order }
  }
  // Bots live on the stage (reduceBots), never as session avatars.
  if (event.bot || event.event === "voz") return { sessions: sessions, order: order }
  var key = event.agent + ":" + event.session
  if (event.event === "session_end") {
    delete sessions[key]
    return { sessions: sessions, order: order }
  }
  var old = sessions[key] || { key: key, agent: event.agent, session: event.session, order: order++ }
  var status = STATUS_FOR[event.event] || old.status || "idle"
  sessions[key] = Object.assign({}, old, {
    cwd: event.cwd || old.cwd || "",
    pid: event.pid || old.pid || 0,
    status: status,
    tool: event.tool !== undefined ? event.tool : (status === "working" || status === "waiting" ? old.tool : ""),
    summary: event.summary !== undefined ? event.summary : (status === "working" || status === "waiting" ? old.summary : ""),
    since: status === old.status ? old.since : event.ts,
    seen: event.ts
  })
  return { sessions: sessions, order: order }
}

// --- Bots and voice ------------------------------------------------------------
var BOT_FROM_AGENT = { tool_start: "working", prompt: "thinking", tool_end: "thinking", permission_request: "waiting" }
var HAPPY_SECONDS = 3
// A failed bot leaves the island after STALE_SECONDS; the chat keeps what it said. Any other state this long without
// news is a bot that was killed: the longest turn, a maestro waiting for its bots, is one hour.
var BOT_LOST_SECONDS = 61 * 60

// bots: { id: {state, task, role, say, since, seen} }. A tick rests a happy bot, and one that has gone quiet.
function reduceBots(bots, event) {
  bots = bots || {}
  if (event.event === "tick") {
    var rested = null
    for (var id in bots) {
      var b = bots[id], quiet = event.ts - b.seen
      if (b.state === "happy" && event.ts - b.since >= HAPPY_SECONDS || b.state === "blocked" && quiet >= STALE_SECONDS
          || b.state !== "idle" && quiet >= BOT_LOST_SECONDS) {
        rested = rested || Object.assign({}, bots)
        rested[id] = Object.assign({}, bots[id], { state: "idle", since: event.ts })
      }
    }
    return rested || bots
  }
  if (!event.bot) return bots
  var old = bots[event.bot] || { state: "idle", task: "", role: "", say: "", since: event.ts, seen: event.ts }
  var next = Object.assign({}, old, { seen: event.ts })
  if (event.event === "bot_state") {
    next.state = event.state
    if (event.task !== undefined) next.task = event.task
    if (event.role !== undefined) next.role = event.role
    if (event.state === "thinking") next.say = ""
  } else if (event.event === "bot_say") {
    next.state = "talking"
    next.say = event.text || ""
  } else if (BOT_FROM_AGENT[event.event]) {
    next.state = BOT_FROM_AGENT[event.event]
  } else {
    return bots
  }
  if (next.state !== old.state) next.since = event.ts
  var out = Object.assign({}, bots)
  out[event.bot] = next
  return out
}

function reduceVoice(voice, event) {
  return event.event === "voz" ? { on: event.on, speaking: event.speaking } : voice
}

// "Claudio · BOT · escritor" over one short line: what it said, else its task, else its state.
function botBubble(team, bot, statusLabel) {
  bot = bot || {}
  return { title: [team && team.name, "BOT", bot.role].filter(function(p) { return p }).join(" · "),
           line: brief(bot.say) || brief(bot.task) || statusLabel || "" }
}

// --- The Bots page ---------------------------------------------------------------
// A bot's row: its role (the owner's, per activity; "livre" when it has none),
// one status line with an optional bold lead, and at most one action.
// request: its permission request on the island, or null; usage: its agent's usageView entry.
// Outside text into a "%1 … %2" string as it is: String.replace would expand "$&" and "$$" in it.
function put(text, a, b) {
  return String(text).replace(/%([12])/g, function(m, n) { return String(n === "1" ? a : b) })
}

function botLine(st, request, usage, t) {
  st = st || {}
  var state = st.state || "idle"
  var out = { role: st.role || (state === "idle" ? t("bot.idle") : ""), lead: "", text: "", action: "" }
  if (request) {
    var what = brief(request.summary) || request.tool || ""
    out.lead = t("bots.waitingYou")
    out.text = request.tool === "Bash" || !request.tool ? put(t("bots.wantsRun"), what)
      : put(t("bots.wantsTool"), request.tool, what)
    out.action = "request"
    return out
  }
  // At work it is signed in, whatever a stale usage record says.
  var busy = ["thinking", "working", "talking", "waiting"].indexOf(state) >= 0
  if (!busy && usage && usage.signIn) {
    out.text = put(t("bots.noLogin"), usage.name || usage.agent || "")
    out.action = "login"
    return out
  }
  var said = (state === "talking" || !busy) && brief(st.say)
  // What it said, in quotes, unless it already quotes something itself.
  out.text = said ? (/[“”"]/.test(said) ? said : "“" + said + "”")
    : brief(st.task) || (state === "idle" ? t("bots.noTask") : t("bot." + state))
  return out
}

// "/home/u/Work/parser" → "~/Work/parser".
function homePath(path, home) {
  var p = String(path || ""), h = String(home || "").replace(/\/+$/, "")
  return h && (p === h || p.indexOf(h + "/") === 0) ? "~" + p.slice(h.length) : p
}

// The agent's own sign-in, in a terminal: the user types the credentials there.
var LOGIN = { claude: ["claude"], codex: ["codex", "login"], agy: ["agy"], opencode: ["opencode", "auth", "login"],
              copilot: ["copilot", "login"] }
function loginCommand(agent) {
  return LOGIN.hasOwnProperty(agent) ? ["xdg-terminal-exec"].concat(LOGIN[agent]) : []
}

function sessionList(state) {
  var out = []
  for (var k in (state && state.sessions || {})) out.push(state.sessions[k])
  return out.sort(function(a, b) { return a.order - b.order })
}

// Identity you can tell from the corner of your eye: shape + colour per agent.
var LOOKS = {
  claude:   { name: "Claude",      color: "#D97757", shape: "square" },
  codex:    { name: "Codex",       color: "#5FC49A", shape: "circle" },
  opencode: { name: "OpenCode",    color: "#E4E4E4", shape: "block" },
  agy:      { name: "Antigravity", color: "#7DA7F5", shape: "capsule" },
  copilot:  { name: "Copilot",     color: "#E3B341", shape: "circle" }
}

// The agents a bot can run on, in the order the new-bot form lists them (the engine's agentes.NAMES).
var BOT_AGENTS = ["claude", "codex", "agy", "opencode", "copilot"]
function agentOptions() {
  return BOT_AGENTS.map(function(id) { return { value: id, label: agentLook(id).name } })
}

function agentLook(agent) {
  var id = String(agent || "")
  return (LOOKS.hasOwnProperty(id) && LOOKS[id]) || { name: id.charAt(0).toUpperCase() + id.slice(1), color: "", shape: "circle" }
}

function _elapsed(seconds) {
  var s = Math.max(0, Math.floor(seconds))
  if (s < 60) return s + " s"
  if (s < 3600) return Math.floor(s / 60) + " min"
  return Math.floor(s / 3600) + " h"
}

// One short line for lists and hints: the first non-empty line, cut at 80.
function brief(text) {
  var line = String(text || "").split("\n").map(function(l) { return l.trim() })
    .filter(function(l) { return l })[0] || ""
  return line.length > 80 ? line.slice(0, 79) + "…" : line
}

// "Claude · rice · npm test · 2 min"; statusLabel stands in when there is no action.
function hint(session, now, statusLabel) {
  var project = String(session.cwd || "").replace(/\/+$/, "").split("/").pop()
  var action = brief(session.summary) || session.tool || statusLabel
  return [agentLook(session.agent).name, project, action, _elapsed(now - (typeof session.since === "number" ? session.since : now))]
    .filter(function(part) { return part }).join(" · ")
}

// --- Permission queue -------------------------------------------------------
function queuePush(queue, request) {
  if (queue.some(function(r) { return r.request_id === request.request_id })) return queue
  return queue.concat([request])
}

// Removes the request; `taken` is null when it was already answered.
function queueTake(queue, requestId) {
  var taken = null
  var rest = queue.filter(function(r) {
    if (r.request_id !== requestId) return true
    taken = r
    return false
  })
  return { queue: taken ? rest : queue, taken: taken }
}

// Hyprland's Lua dispatch to focus a window; "" unless the address is plain hex.
function focusCommand(address) {
  var a = String(address || "")
  return /^0x[0-9a-fA-F]+$/.test(a) ? 'hl.dsp.focus({ window = hl.get_window("address:' + a + '") })' : ""
}

// A card that just appeared, or just swapped to another request, ignores clicks
// for a moment, so a click aimed at something else never approves it.
var ARM_MS = 600
function clickAllowed(shownSince, now) {
  return shownSince > 0 && now - shownSince >= ARM_MS
}

// ---- Consumption of the LLMs the bots use (records by omarchy-agent-usage-update) ----

function compactTokens(n) {
  n = Math.max(0, Math.round(Number(n) || 0))
  if (n < 1000) return String(n)
  if (n < 1000000) return Math.round(n / 1000) + " mil"
  return (n / 1000000).toFixed(1).replace(".", ",") + " mi"
}

function resetsIn(iso, nowMs) {
  var at = Date.parse(iso)
  if (isNaN(at)) return ""
  var minutes = Math.round((at - nowMs) / 60000)
  if (minutes <= 0) return "agora"
  if (minutes < 60) return minutes + " min"
  var hours = Math.floor(minutes / 60), rest = minutes % 60
  if (hours < 24) return hours + " h" + (rest ? " " + rest + " min" : "")
  var days = Math.floor(hours / 24), h = hours % 24
  return days + " d" + (h ? " " + h + " h" : "")
}

function limitKind(label) {
  var text = String(label || "")
  if (/session|5-hour/i.test(text)) return { kind: "session", model: "" }
  if (/^weekly/i.test(text)) return { kind: "week", model: "" }
  var m = /^(.+?)\s+weekly$/i.exec(text)
  return m ? { kind: "modelWeek", model: m[1] } : { kind: "other", model: text }
}

// `agy usage --json` → limits in the usage records' shape ({label, percent used,
// resetsAt}). Omarchy 4.5's collector can't read agy 1.6's sign-in, but agy can.
function agyQuota(text) {
  var data
  try { data = JSON.parse(String(text || "")) } catch (e) { return null }
  var groups = data && data.command && data.command.data && data.command.data.groups
  if (!Array.isArray(groups)) return null
  var out = []
  groups.forEach(function(g) {
    ;(g && g.buckets || []).forEach(function(b) {
      var left = Number(b && b.remaining_fraction)
      if (!isFinite(left)) return
      var label = groups.length === 1 && b.window === "weekly" ? "Weekly (7-day)" : String(g.name || "") + " " + String(b.window || "")
      out.push({ label: label, percent: Math.max(0, Math.min(1, 1 - left)), resetsAt: String(b.reset_time || "") })
    })
  })
  return out.length ? out : null
}

// A record with a quota read elsewhere in place of its own, never changing the original.
function withQuota(record, limits) {
  if (!limits) return record
  return Object.assign({ name: "Antigravity" }, record, { ready: true, limits: limits, limitsStale: false, usageStatusText: "", authHelpText: "" })
}

// One entry per agent the team uses, in team order: who uses it, its limit
// meters, today's tokens and the model behind most of them, or why it can't say.
function usageView(records, team, nowMs) {
  var order = [], bots = {}
  ;(team || []).forEach(function(b) {
    if (!bots[b.agent]) { bots[b.agent] = []; order.push(b.agent) }
    bots[b.agent].push(b.name)
  })
  return order.map(function(agent) {
    var r = records ? records[agent] : null
    if (!r) return { agent: agent, name: agent, bots: bots[agent], missing: true, limits: [], today: "", topModel: "", signIn: "" }
    var byModel = r.todayTokensByModel || {}, top = ""
    Object.keys(byModel).forEach(function(m) { if (!top || byModel[m] > byModel[top]) top = m })
    var limits = (r.limits || []).map(function(l) {
      var p = Math.max(0, Math.min(1, Number(l.percent) || 0)), k = limitKind(l.label)
      return { kind: k.kind, model: k.model, percent: p, level: p >= 0.9 ? "high" : p >= 0.7 ? "mid" : "low",
               resetsIn: resetsIn(l.resetsAt, nowMs) }
    })
    var needsAuth = !r.ready || /auth|sign.?in|login/i.test(String(r.usageStatusText || ""))
    return { agent: agent, name: String(r.name || agent), bots: bots[agent], missing: false, limits: limits,
             today: compactTokens(r.todayTotalTokens), topModel: top, stale: !!r.limitsStale,
             signIn: needsAuth && !limits.length ? String(r.authHelpText || r.usageStatusText || "") : "" }
  })
}

// Parse an Obsidian job note written by botlib/saidas/cofre.py into chat entries.
// A bot's conversations: "nova conversa" starts a new one and keeps the old; "voltar" drops the new and resumes the old.
function _conversations(messages, bot) {
  var kept = [], now = []
  ;(messages || []).forEach(function(m) {
    if (m.kind === "reset" && m.botId === bot) { kept.push(now); now = [] }
    else if (m.kind === "back" && m.botId === bot) { if (kept.length) now = kept.pop() }
    else if (m.botId === bot || m.kind === "decision") now.push(m)
  })
  return { kept: kept, now: now }
}

// One channel's messages: a bot's chat is its current conversation; Todos shows everything but the marks.
function channelMessages(messages, channel) {
  if (channel !== "all") return _conversations(messages, channel).now
  return (messages || []).filter(function(m) { return m.kind !== "reset" && m.kind !== "back" })
}

function canGoBack(messages, bot) { return _conversations(messages, bot).kept.length > 0 }

function parseChatNote(markdown, team) {
  var byName = []
  ;(team || []).forEach(function(b) { if (b && b.name) byName.push(b) })
  function cleanLinks(s) {
    return String(s || "").replace(/\[\[[^\]|]+\|([^\]]+)\]\]/g, "$1").replace(/\[\[([^\]]+)\]\]/g, "$1")
  }
  function findBot(header) {
    for (var i = byName.length - 1; i >= 0; i--) {
      if (header.indexOf(byName[i].name) >= 0) return byName[i]
    }
    return null
  }
  var lines = String(markdown || "").split("\n")
  var entries = [], cur = null, inConv = false
  function pushCur() {
    if (!cur) return
    cur.text = cur.lines.join("\n").replace(/&lt;/g, "<").trim()
    delete cur.lines
    entries.push(cur)
    cur = null
  }
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i]
    if (/^##\s+Conversa\s*$/.test(line)) { inConv = true; continue }
    if (!inConv) continue
    var h = /^###\s+(\d{2}:\d{2})\s+·\s+(.+)$/.exec(line)
    if (h) {
      pushCur()
      var header = cleanLinks(h[2]).trim()
      var kind = header.indexOf("Você pela ilha") === 0 ? "user"
               : header.indexOf("↻ nova conversa") >= 0 ? "reset"
               : header.indexOf("↺ voltou à conversa anterior") >= 0 ? "back"
               : header.indexOf("✗") >= 0 ? "fail"
               : header.indexOf("← tarefa") >= 0 ? "task"
               : "reply"
      var bot = findBot(header)
      cur = {
        time: h[1], header: header, kind: kind,
        botId: bot ? String(bot.id || "") : "",
        botName: bot ? String(bot.name || "") : "",
        color: bot ? String(bot.color || "") : "",
        lines: []
      }
      continue
    }
    var dec = /^\*\*Decisão:\*\*\s+(.+)$/.exec(line)
    if (dec) {
      pushCur()
      entries.push({ time: "", header: "Decisão", kind: "decision", botId: "", botName: "", color: "", text: cleanLinks(dec[1]).trim() })
      continue
    }
    if (cur) {
      if (line.indexOf("> ") === 0) cur.lines.push(line.slice(2))
      else if (line === ">") cur.lines.push("")
    }
  }
  pushCur()
  return entries
}

// ---- Chat: what the owner picks for one message, and the files that go with it ----

var PROFILES = ["ler", "editar", "editar+comandos"]
// The modes the chat offers: Planejar, Aceitar edições, Automático, up to the bot's ceiling.
function modesFor(ceiling) {
  var i = PROFILES.indexOf(ceiling)
  return PROFILES.slice(0, i < 0 ? PROFILES.length : i + 1)
}

var EFFORTS = ["none", "low", "medium", "high", "xhigh", "max", "ultra"]

// Efforts of the picked model, from the list `rice-bot modelos` reads off the agent;
// no model or an alias: every effort the agent's models have. Before the list: what the CLI takes.
function effortsFor(agent, models, model) {
  var list = models || []
  var hit = list.filter(function(m) { return m.id === model })[0]
  if (hit) return hit.efforts
  if (list.length) return EFFORTS.filter(function(e) { return list.some(function(m) { return m.efforts.indexOf(e) >= 0 }) })
  return agent === "opencode" ? [] : EFFORTS.slice(1, 6)
}

function isImage(path) {
  return /\.(png|jpe?g|gif|webp)$/i.test(String(path || ""))
}

// The note keeps the files as "📎 path" lines after "Arquivos anexados:"; the bubble shows them as cards.
function splitFiles(text) {
  var files = [], keep = []
  String(text || "").split("\n").forEach(function(line) {
    if (line.indexOf("📎 ") === 0) files.push(line.slice(3))
    else if (line !== "Arquivos anexados:") keep.push(line)
  })
  return { text: keep.join("\n").trim(), files: files }
}

// rice-bot say for one island message; the text goes last, after "--", never through a shell.
function sayCommand(riceBin, bot, text, choice) {
  choice = choice || {}
  var argv = [riceBin + "rice-bot", "say", bot, "--from-island"]
  if (choice.model) argv.push("--modelo", choice.model)
  if (choice.effort) argv.push("--esforco", choice.effort)
  if (choice.profile) argv.push("--perfil", choice.profile)
  ;(choice.files || []).forEach(function(f) { argv.push("--anexo", f) })
  return argv.concat(["--", text])
}

// "claude-opus-5-5" → "Opus 5.5", "github-copilot/claude-fable-5.2" → "Fable 5.2", "gpt-5.3-codex" → "GPT 5.3 Codex".
function modelName(id, models) {
  var hit = (models || []).filter(function(m) { return m.id === id })[0]
  if (hit) return hit.name
  var words = String(id || "").split("/").pop().replace(/^claude-/, "").split("-").filter(function(w) { return w })
  var out = []
  words.forEach(function(w) {
    var last = out.length ? out[out.length - 1] : ""
    if (/^\d+$/.test(w) && /^\d+(\.\d+)*$/.test(last)) out[out.length - 1] = last + "." + w
    else out.push(w === "gpt" ? "GPT" : /^\d/.test(w) ? w : w.charAt(0).toUpperCase() + w.slice(1))
  })
  return out.join(" ")
}

// The last non-empty line of a command's stderr: warnings come first, the error last.
function lastLine(text) {
  return String(text || "").trim().split("\n").pop().trim()
}
