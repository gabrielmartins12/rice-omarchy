.pragma library

// LocalSend's settings file also holds its private key: read only the alias and
// the receive history out of it, and hand back nothing else.
var DAY_MS = 24 * 3600 * 1000
var BATCH_GAP_MS = 2 * 60 * 1000

function localSend(text, nowMs) {
  var prefs = null
  try { prefs = JSON.parse(String(text || "")) } catch (e) {}
  if (!prefs || typeof prefs !== "object" || Array.isArray(prefs)) return { alias: "", last: null }
  var alias = typeof prefs["flutter.ls_alias"] === "string" ? prefs["flutter.ls_alias"] : ""
  var history = Array.isArray(prefs["flutter.ls_receive_history"]) ? prefs["flutter.ls_receive_history"] : []
  var rows = []
  history.forEach(function(item) {
    var e = item
    if (typeof e === "string") { try { e = JSON.parse(e) } catch (err) { return } }
    var at = e ? Date.parse(e.timestamp) : NaN
    if (!isNaN(at)) rows.push({ at: at, from: String(e.senderAlias || ""), type: String(e.fileType || "") })
  })
  rows.sort(function(a, b) { return b.at - a.at })
  if (!rows.length || nowMs - rows[0].at > DAY_MS) return { alias: alias, last: null }
  // The newest transfer: what one sender sent in a row, each file close to the next.
  var batch = [rows[0]]
  for (var i = 1; i < rows.length && rows[i].from === rows[0].from && batch[batch.length - 1].at - rows[i].at <= BATCH_GAP_MS; i++)
    batch.push(rows[i])
  var kind = batch.every(function(r) { return r.type === "image" }) ? "image"
           : batch.every(function(r) { return r.type === "video" }) ? "video" : "file"
  return { alias: alias, last: { count: batch.length, kind: kind, from: rows[0].from, at: rows[0].at } }
}

// The request waiting for you, in pieces the page words: the bot's name (empty
// for an agent session), whether it runs a command, what, and where under ~.
function askView(request, team, home) {
  var r = request || {}
  var member = (team || []).filter(function(b) { return b && r.bot && b.id === r.bot })[0]
  var summary = String(r.summary || "").split("\n").map(function(l) { return l.trim() }).filter(Boolean)[0] || ""
  if (summary.length > 80) summary = summary.slice(0, 79) + "…"
  var run = r.tool === "Bash"
  var cwd = String(r.cwd || "").replace(/\/+$/, ""), h = String(home || "")
  return {
    name: member ? String(member.name || "") : "",
    run: run,
    what: run ? summary || "Bash" : [r.tool, summary].filter(Boolean).join(": "),
    where: h && (cwd === h || cwd.indexOf(h + "/") === 0) ? "~" + cwd.slice(h.length) : cwd
  }
}
