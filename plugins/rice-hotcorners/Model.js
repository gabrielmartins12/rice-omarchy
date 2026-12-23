.pragma library

// The actions a corner may run; anything else in the settings is ignored.
var ACTIONS = ["overview", "desktop", "settings"]

function inside(m, x, y) {
  return x >= m.x && x < m.x + m.width && y >= m.y && y < m.y + m.height
}

// Corners the cursor actually stops in: from the corner pixel, no step outward
// (sideways, up/down, or diagonal) lands on another screen.
function realCorners(monitors) {
  var out = []
  var list = monitors || []
  for (var i = 0; i < list.length; i++) {
    var m = list[i]
    var corners = [
      ["top-left", m.x, m.y, -1, -1],
      ["top-right", m.x + m.width - 1, m.y, 1, -1],
      ["bottom-left", m.x, m.y + m.height - 1, -1, 1],
      ["bottom-right", m.x + m.width - 1, m.y + m.height - 1, 1, 1]
    ]
    for (var c = 0; c < corners.length; c++) {
      var name = corners[c][0], px = corners[c][1], py = corners[c][2], dx = corners[c][3], dy = corners[c][4]
      var blocked = false
      for (var j = 0; j < list.length && !blocked; j++) {
        if (j === i) continue
        var o = list[j]
        blocked = inside(o, px + dx, py) || inside(o, px, py + dy) || inside(o, px + dx, py + dy)
      }
      if (!blocked) out.push({ output: m.name, corner: name })
    }
  }
  return out
}

// "DP-1:top-left" is that output's corner; "top-left" alone is the main screen's.
// The key with an output wins, also when it is empty (that corner is off).
var DEFAULT_MAP = { "top-left": "overview", "bottom-left": "desktop" }

function actionFor(map, output, corner, main) {
  var action = map ? map[output + ":" + corner] : ""
  if (map && action === undefined && output === main) action = map[corner]
  return ACTIONS.indexOf(action) !== -1 ? action : ""
}

// The wanted monitor, else the first one: the same choice as rice-desktop's pickScreen.
function mainScreen(names, wanted) {
  return names.indexOf(wanted) !== -1 ? wanted : names[0] || ""
}

// shell.json text → this plugin's corners and the main monitor (the one the
// desktop widgets use), or null when the file is unreadable (e.g. half written).
function readSettings(text) {
  var plugins
  try { plugins = JSON.parse(text).plugins || [] } catch (e) { return null }
  var out = { map: DEFAULT_MAP, monitor: "" }
  for (var i = 0; i < plugins.length; i++) {
    var entry = plugins[i]
    if (!entry) continue
    if (entry.id === "rice.hotcorners" && entry.corners && typeof entry.corners === "object") out.map = entry.corners
    if (entry.id === "rice.desktop" && typeof entry.monitor === "string") out.monitor = entry.monitor
  }
  return out
}

// After a corner fires it stays off until the pointer really leaves it. A leave
// right after firing is the action's own surface (the overview) covering the
// corner, and the enter when that surface closes is not a new visit either.
var COVER_MS = 400
function gateEnter(gate) { return !!gate.armed }
function gateFire(gate, now) { return { armed: false, firedAt: now } }
function gateExit(gate, now) {
  return { armed: gate.armed || now - gate.firedAt >= COVER_MS, firedAt: gate.firedAt }
}
