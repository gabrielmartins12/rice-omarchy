.pragma library

// --- Tasks (~/.local/share/rice/todo.json) ------------------------------------
var MAX_TEXT = 200

function _clean(items) {
  return items.filter(function(i) {
    return i && typeof i === "object" && typeof i.id === "string" && typeof i.text === "string"
  }).map(function(i) { return { id: i.id, text: i.text.slice(0, MAX_TEXT), done: i.done === true } })
}

// File text → { items, backup }. backup is the text to keep as todo.json.bad
// when the file is there but unreadable; the widget then starts empty.
function loadTodos(text) {
  if (text === null || text === undefined || String(text).trim() === "") return { items: [], backup: null }
  var data
  try { data = JSON.parse(text) } catch (e) { return { items: [], backup: String(text) } }
  if (!data || !Array.isArray(data.items)) return { items: [], backup: String(text) }
  return { items: _clean(data.items), backup: null }
}

function saveTodos(items) {
  return JSON.stringify({ v: 1, items: items }, null, 2) + "\n"
}

function addTodo(items, text, id) {
  var clean = String(text || "").trim().slice(0, MAX_TEXT)
  return clean ? items.concat([{ id: String(id), text: clean, done: false }]) : items
}

function toggleTodo(items, id) {
  return items.map(function(i) { return i.id === id ? { id: i.id, text: i.text, done: !i.done } : i })
}

function removeTodo(items, id) {
  return items.filter(function(i) { return i.id !== id })
}

// --- Calendar -------------------------------------------------------------------
// 42 cells (6 weeks) for a month; weekStart 0 = Sunday … 6 = Saturday.
function monthGrid(year, month, weekStart, today) {
  var first = new Date(year, month, 1)
  var lead = (first.getDay() - weekStart + 7) % 7
  var cells = []
  for (var i = 0; i < 42; i++) {
    var d = new Date(year, month, 1 - lead + i)
    cells.push({
      day: d.getDate(),
      inMonth: d.getMonth() === month,
      today: !!today && d.getFullYear() === today.getFullYear() && d.getMonth() === today.getMonth() && d.getDate() === today.getDate()
    })
  }
  return cells
}

// Until a location is known (the network may be down at login) retry each minute.
function weatherRefreshMs(hasPlace) {
  return hasPlace ? 30 * 60 * 1000 : 60 * 1000
}

// --- Screen ---------------------------------------------------------------------
// shell.json text → the "monitor" of the rice.desktop plugins[] entry, "" when
// not set, null when the file is unreadable (e.g. half written).
function monitorFrom(text) {
  try {
    var entry = (JSON.parse(text).plugins || []).find(function(p) { return p && p.id === "rice.desktop" })
    return entry && typeof entry.monitor === "string" ? entry.monitor : ""
  } catch (e) { return null }
}

// Index of the wanted monitor, else the first one; -1 with no screens.
function pickScreen(names, wanted) {
  return names.length ? Math.max(0, names.indexOf(wanted)) : -1
}
