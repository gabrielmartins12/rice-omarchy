.pragma library

// The Tela page's logic. Screens are rows of Pages.monitorsView; a staged change
// is { name, mode?, scale?, rotation?, x?, y? } for one screen, sent on "Aplicar".

function _parts(mode) {
  var p = /^(\d+)x(\d+)@([\d.]+)$/.exec(String(mode))
  return p ? { res: p[1] + "x" + p[2], w: +p[1], h: +p[2], hz: +p[3] } : null
}

// Resolution options in the order the modes come (biggest first).
function resolutions(modes) {
  var seen = {}, out = []
  ;(modes || []).forEach(function(m) {
    var p = _parts(m.value)
    if (p && !seen[p.res]) { seen[p.res] = true; out.push({ value: p.res, label: p.w + " × " + p.h }) }
  })
  return out
}

// The rates of one resolution; the value is the whole mode. A rate is shown
// whole unless that would read the same as another one (119,88 and 119,98).
function rates(modes, res) {
  var list = (modes || []).map(function(m) { return { value: m.value, p: _parts(m.value) } })
    .filter(function(m) { return m.p && m.p.res === res })
  return list.map(function(m) {
    var whole = Math.round(m.p.hz), clash = list.some(function(o) { return o !== m && Math.round(o.p.hz) === whole })
    var label = m.p.hz === whole || !clash ? String(whole) : m.p.hz.toFixed(2).replace(".", ",")
    return { value: m.value, label: label + " Hz" }
  })
}

// The mode for a resolution at the rate closest to `hz`.
function modeFor(modes, res, hz) {
  var best = null
  rates(modes, res).forEach(function(r) {
    var d = Math.abs(_parts(r.value).hz - hz)
    if (!best || d < best.d) best = { value: r.value, d: d }
  })
  return best ? best.value : ""
}

// The screen as it will be: staged values (for this screen) over the live ones.
function effective(screen, staged) {
  var s = staged && staged.name === screen.name ? staged : {}
  var mode = s.mode || screen.mode, scale = Number(s.scale || screen.scale)
  var rotation = s.rotation !== undefined ? Number(s.rotation) : screen.rotation
  var p = _parts(mode) || { w: screen.lw, h: screen.lh }, turned = rotation % 180 !== 0
  return {
    mode: mode, scale: scale, rotation: rotation,
    x: s.x !== undefined ? s.x : screen.x, y: s.y !== undefined ? s.y : screen.y,
    lw: Math.round((turned ? p.h : p.w) / scale), lh: Math.round((turned ? p.w : p.h) / scale)
  }
}

// rice-screen arguments for the staged values, and the ones that undo them; null
// when nothing differs. A screen whose size stays is pinned where it is, so the
// others don't move; a new size without a drag lets rice-screen re-lay the row.
function changeArgs(screen, staged) {
  if (!screen || !staged || staged.name !== screen.name) return null
  var e = effective(screen, staged), apply = [], undo = []
  function add(flag, now, was) { if (now !== was) { apply.push(flag, now); undo.push(flag, was) } }
  add("--mode", e.mode, screen.mode)
  add("--scale", String(e.scale), String(screen.scale))
  add("--rotate", String(e.rotation), String(screen.rotation))
  var moved = e.x !== screen.x || e.y !== screen.y
  if (!apply.length && !moved) return null
  if (moved || (e.lw === screen.lw && e.lh === screen.lh)) {
    apply.push("--position", e.x + "x" + e.y)
    undo.push("--position", screen.x + "x" + screen.y)
  }
  return { apply: [screen.name].concat(apply), undo: [screen.name].concat(undo) }
}

// Where every screen will sit, for the map: { name, x, y, w, h } in logical pixels.
function arrange(screens, staged) {
  var rects = (screens || []).map(function(s) {
    var e = effective(s, staged)
    return { name: s.name, x: e.x, y: e.y, w: e.lw, h: e.lh }
  })
  var target = (screens || []).filter(function(s) { return staged && s.name === staged.name })[0]
  var args = changeArgs(target, staged)
  if (!args || args.apply.indexOf("--position") >= 0) return rects
  // As rice-screen does without --position: left to right, centres on one line.
  var row = rects.slice().sort(function(a, b) { return a.x - b.x })
  var tallest = Math.max.apply(null, row.map(function(r) { return r.h })), x = 0
  row.forEach(function(r) { r.x = x; r.y = Math.floor((tallest - r.h) / 2); x += r.w })
  return rects
}

function _covers(a, b) { return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h }

// Along the side it lands on: share at least a quarter of the shorter edge, and
// line up start, centre or end when within `pull`.
function _slide(at, len, oAt, oLen, pull) {
  var keep = Math.round(Math.min(len, oLen) / 4)
  var v = Math.max(oAt - len + keep, Math.min(oAt + oLen - keep, at)), best = pull + 1
  ;[oAt, oAt + (oLen - len) / 2, oAt + oLen - len].forEach(function(a) {
    if (Math.abs(at - a) < best) { best = Math.abs(at - a); v = a }
  })
  return Math.round(v)
}

// Where a dragged screen { x, y, w, h } lands: against the nearest side of
// another screen, never over one (no gaps, no overlap). null with no others.
function snap(r, others, pull) {
  var best = null
  ;(others || []).forEach(function(o) {
    [{ x: o.x - r.w }, { x: o.x + o.w }, { y: o.y - r.h }, { y: o.y + o.h }].forEach(function(side) {
      var c = { w: r.w, h: r.h }
      c.x = side.x !== undefined ? side.x : _slide(r.x, r.w, o.x, o.w, pull)
      c.y = side.y !== undefined ? side.y : _slide(r.y, r.h, o.y, o.h, pull)
      if (others.some(function(p) { return _covers(c, p) })) return
      var d = Math.hypot(c.x - r.x, c.y - r.y)
      if (!best || d < best.d) best = { x: c.x, y: c.y, d: d }
    })
  })
  return best ? { x: best.x, y: best.y } : null
}

// The scale and offset that fit rects { x, y, w, h } into a width × height map
// whose top `headroom` pixels hold the hint line; 80% of the width at most.
function fit(rects, width, height, headroom) {
  var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
  ;(rects || []).forEach(function(r) {
    minX = Math.min(minX, r.x); minY = Math.min(minY, r.y)
    maxX = Math.max(maxX, r.x + r.w); maxY = Math.max(maxY, r.y + r.h)
  })
  if (minX === Infinity) return { x: 0, y: 0, f: 1, ox: 0, oy: headroom }
  var w = Math.max(1, maxX - minX), h = Math.max(1, maxY - minY), room = Math.max(1, height - headroom)
  var f = Math.min(width * 0.8 / w, room / h)
  return { x: minX, y: minY, f: f, ox: (width - w * f) / 2, oy: headroom + (room - h * f) / 2 }
}

// "00:00" … "23:30", the night-light schedule's choices.
function times() {
  var out = []
  for (var m = 0; m < 24 * 60; m += 30) out.push((m < 600 ? "0" : "") + Math.floor(m / 60) + ":" + (m % 60 ? "30" : "00"))
  return out
}

function _minutes(hhmm) { var p = String(hhmm).split(":"); return +p[0] * 60 + +p[1] }

// Whether `minutes` past midnight falls in the night window (it may cross midnight).
function inWindow(minutes, start, end) {
  var a = _minutes(start), b = _minutes(end)
  return a <= b ? minutes >= a && minutes < b : minutes >= a || minutes < b
}
