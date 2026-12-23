.pragma library
// The bots' bodies: one furry shape each, drawn in the bot's colour with a
// light from the top left. Points are in a 0..1 square; `soft` rounds the
// corners (0.5 turns a polygon into a blob), `eyes` is where the face sits
// ([height, half the gap], wide enough for two big eyeballs) and `shine` where the light lands.

function ring(n, r, r2, turn) {
  var out = []
  for (var i = 0; i < n; i++) {
    var a = turn + i * 2 * Math.PI / n, k = r2 && i % 2 ? r2 : r
    out.push([0.5 + k * Math.cos(a), 0.5 + k * Math.sin(a)])
  }
  return out
}

var TABLE = {
  circle:   { points: ring(8, 0.5, 0, 0), soft: 0.5, eyes: [0.5, 0.13], shine: [0.34, 0.28] },
  square:   { points: [[0.06, 0.06], [0.94, 0.06], [0.94, 0.94], [0.06, 0.94]], soft: 0.3, eyes: [0.5, 0.14], shine: [0.3, 0.26] },
  triangle: { points: [[0.5, 0.04], [0.98, 0.93], [0.02, 0.93]], soft: 0.3, eyes: [0.66, 0.13], shine: [0.44, 0.4] },
  hexagon:  { points: ring(6, 0.5, 0, -Math.PI / 2), soft: 0.25, eyes: [0.5, 0.13], shine: [0.36, 0.26] },
  pill:     { points: [[0.02, 0.2], [0.98, 0.2], [0.98, 0.8], [0.02, 0.8]], soft: 0.5, eyes: [0.5, 0.17], shine: [0.28, 0.36] },
  star:     { points: ring(10, 0.52, 0.34, -Math.PI / 2), soft: 0.4, eyes: [0.54, 0.13], shine: [0.42, 0.34] },
  drop:     { points: [[0.5, 0.0], [0.93, 0.62], [0.74, 0.97], [0.26, 0.97], [0.07, 0.62]], soft: 0.42, eyes: [0.62, 0.13], shine: [0.4, 0.44] }
}
var SHAPES = Object.keys(TABLE)

// Where a shape's eyes sit by default: { left: [x, y], right: [x, y] }.
function eyes(shape) {
  var e = (TABLE[shape] || TABLE.circle).eyes
  return { left: [0.5 - e[1], e[0]], right: [0.5 + e[1], e[0]] }
}

// "#RRGGBB" pulled toward white (t > 0) or black (t < 0).
function tone(hex, t) {
  var to = t > 0 ? 255 : 0, k = Math.abs(t), out = "#"
  for (var i = 1; i < 7; i += 2) {
    var v = Math.round(parseInt(hex.substr(i, 2), 16) * (1 - k) + to * k)
    out += (v < 16 ? "0" : "") + v.toString(16)
  }
  return out
}

// The body is drawn smaller than its square so the fur fits around it.
var BODY = 0.84, FUR = 0.06

// The same "random" every time, so a bot's fur never changes between paints.
function noise(i) { var v = Math.sin(i * 12.9898) * 43758.5453; return v - Math.floor(v) }

// The rounded outline as evenly spaced points, one every `step` of the square.
function outline(s, step) {
  var p = s.points, n = p.length, dense = [], i, t
  function toward(v, o) { return [v[0] + (o[0] - v[0]) * s.soft, v[1] + (o[1] - v[1]) * s.soft] }
  for (i = 0; i < n; i++) {
    var v = p[i], a = toward(v, p[(i + n - 1) % n]), b = toward(v, p[(i + 1) % n]), next = toward(p[(i + 1) % n], v)
    for (t = 0; t < 1; t += 0.0625) dense.push([(1 - t) * (1 - t) * a[0] + 2 * t * (1 - t) * v[0] + t * t * b[0],
                                                (1 - t) * (1 - t) * a[1] + 2 * t * (1 - t) * v[1] + t * t * b[1]])
    for (t = 0; t < 1; t += 0.0625) dense.push([b[0] + (next[0] - b[0]) * t, b[1] + (next[1] - b[1]) * t])
  }
  var m = dense.length, lengths = [0], total = 0
  for (i = 0; i < m; i++) {
    var q = dense[(i + 1) % m]
    total += Math.hypot(q[0] - dense[i][0], q[1] - dense[i][1])
    lengths.push(total)
  }
  var count = Math.round(total * BODY / step), out = [], k = 0
  for (i = 0; i < count; i++) {
    var want = total * i / count
    while (lengths[k + 1] < want) k++
    var d = dense[k], e = dense[(k + 1) % m], f = (want - lengths[k]) / ((lengths[k + 1] - lengths[k]) || 1)
    out.push([0.5 + (d[0] + (e[0] - d[0]) * f - 0.5) * BODY, 0.5 + (d[1] + (e[1] - d[1]) * f - 0.5) * BODY])
  }
  return out
}

// The furry edge: one leaning tuft between each pair of outline points.
function trace(ctx, s, size) {
  var o = outline(s, 0.07), n = o.length, area = 0, i
  for (i = 0; i < n; i++) area += o[i][0] * o[(i + 1) % n][1] - o[(i + 1) % n][0] * o[i][1]
  var out = area > 0 ? 1 : -1
  ctx.beginPath()
  ctx.moveTo(o[0][0] * size, o[0][1] * size)
  for (i = 0; i < n; i++) {
    var a = o[i], b = o[(i + 1) % n], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1
    var nx = out * dy / len, ny = -out * dx / len, h = FUR * (0.7 + 0.6 * noise(i))
    ctx.quadraticCurveTo((a[0] + dx * 0.3 + nx * h * 0.7) * size, (a[1] + dy * 0.3 + ny * h * 0.7) * size,
                         (a[0] + dx * 0.85 + nx * h) * size, (a[1] + dy * 0.85 + ny * h) * size)
    ctx.lineTo(b[0] * size, b[1] * size)
  }
  ctx.closePath()
}

// How high the body really reaches in its square (0 is the top edge): where a hat sits.
function top(shape) {
  var o = outline(TABLE[shape] || TABLE.circle, 0.05), y = 1
  for (var i = 0; i < o.length; i++) y = Math.min(y, o[i][1])
  return y
}

// The maestro's suit, from `line` down: a dark jacket with rounded shoulders,
// the white of the shirt in a V, and a bow tie.
var SUIT = { jacket: "#1B1B21", shirt: "#F4F1EA", tie: "#E3B341", line: 0.68 }
function suit(ctx, size) {
  var y = SUIT.line * size, m = size / 2
  function shape(color, points) {
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.moveTo(points[0][0], points[0][1])
    for (var i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1])
    ctx.closePath()
    ctx.fill()
  }
  ctx.fillStyle = SUIT.jacket
  ctx.beginPath()
  ctx.moveTo(0, y + size * 0.04)
  ctx.quadraticCurveTo(m, y - size * 0.05, size, y + size * 0.04)
  ctx.lineTo(size, size)
  ctx.lineTo(0, size)
  ctx.closePath()
  ctx.fill()
  shape(SUIT.shirt, [[m - size * 0.1, y - size * 0.02], [m + size * 0.1, y - size * 0.02], [m, y + size * 0.2]])
  var t = y + size * 0.035, w = size * 0.085, h = size * 0.045
  shape(SUIT.tie, [[m, t], [m - w, t - h], [m - w, t + h]])
  shape(SUIT.tie, [[m, t], [m + w, t - h], [m + w, t + h]])
}

function paint(ctx, shape, color, size, dressed) {
  ctx.reset()
  var s = TABLE[shape]
  if (!s || !/^#[0-9A-Fa-f]{6}$/.test(String(color))) return false
  var g = ctx.createRadialGradient(s.shine[0] * size, s.shine[1] * size, 0, size / 2, size / 2, size * 0.7)
  g.addColorStop(0, tone(color, 0.3))
  g.addColorStop(0.5, color)
  g.addColorStop(1, tone(color, -0.5))
  ctx.save()
  trace(ctx, s, size)
  ctx.clip()
  ctx.fillStyle = g
  ctx.fillRect(0, 0, size, size)
  if (dressed) suit(ctx, size)
  // the volume: shade gathering underneath, light caught in the fur at the
  // edge away from the lamp, and the lamp's soft glow where it lands
  var under = ctx.createLinearGradient(0, size * 0.45, 0, size)
  under.addColorStop(0, "rgba(0, 0, 0, 0)")
  under.addColorStop(1, "rgba(0, 0, 0, 0.34)")
  var rim = ctx.createRadialGradient(size * 0.44, size * 0.42, size * 0.3, size * 0.44, size * 0.42, size * 0.52)
  rim.addColorStop(0, "rgba(255, 255, 255, 0)")
  rim.addColorStop(1, "rgba(255, 255, 255, 0.3)")
  var lamp = ctx.createRadialGradient(s.shine[0] * size, s.shine[1] * size, 0, s.shine[0] * size, s.shine[1] * size, size * 0.3)
  lamp.addColorStop(0, "rgba(255, 255, 255, 0.36)")
  lamp.addColorStop(1, "rgba(255, 255, 255, 0)")
  var lights = [under, rim, lamp]
  for (var l = 0; l < lights.length; l++) { ctx.fillStyle = lights[l]; ctx.fillRect(0, 0, size, size) }
  // strands of fur on the body; too small to read on a tiny face
  if (size >= 40) {
    var o = outline(s, 0.1)
    ctx.lineWidth = Math.max(1, size * 0.014)
    ctx.lineCap = "round"
    for (var i = 0; i < o.length; i++) {
      var k = 0.5 + 0.38 * noise(i + 40), x = (0.5 + (o[i][0] - 0.5) * k) * size, y = (0.5 + (o[i][1] - 0.5) * k) * size
      if (dressed && y > (SUIT.line - 0.1) * size) continue  // no fur showing through the jacket
      ctx.strokeStyle = tone(color, i % 2 ? 0.24 : -0.22)
      ctx.beginPath()
      ctx.moveTo(x, y)
      ctx.quadraticCurveTo(x + size * 0.014, y + size * 0.03, x - size * 0.008, y + size * 0.055)
      ctx.stroke()
    }
  }
  ctx.restore()
  return true
}
