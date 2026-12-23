.pragma library
// The cute eyes, drawn on a canvas centred on (cx, cy) in units of e (the
// eye size): one look per style, in the eye's colour and its accent (a
// gradient, an iris ring or a glow) on a big white eyeball. The shines are what make them cute.

var STYLES = ["sparkle", "cat", "button", "led", "glow"]

function oval(ctx, cx, cy, w, h) { ctx.beginPath(); ctx.ellipse(cx - w / 2, cy - h / 2, w, h); ctx.fill() }
function dot(ctx, cx, cy, r) { oval(ctx, cx, cy, r * 2, r * 2) }
function box(ctx, cx, cy, w, h, r) { ctx.beginPath(); ctx.roundedRect(cx - w / 2, cy - h / 2, w, h, r, r); ctx.fill() }
function white(ctx, alpha) { ctx.fillStyle = alpha === undefined ? "#FFFFFF" : "rgba(255, 255, 255, " + alpha + ")" }
function glowing(ctx, color, e) { ctx.shadowColor = color; ctx.shadowBlur = e * 0.9 }
function flat(ctx) { ctx.shadowBlur = 0; ctx.shadowColor = "transparent" }

// A soft four-point star, the sparkle in Claudio's eyes.
function star(ctx, cx, cy, r) {
  var k = r * 0.28
  ctx.beginPath()
  ctx.moveTo(cx, cy - r)
  ctx.quadraticCurveTo(cx + k, cy - k, cx + r, cy)
  ctx.quadraticCurveTo(cx + k, cy + k, cx, cy + r)
  ctx.quadraticCurveTo(cx - k, cy + k, cx - r, cy)
  ctx.quadraticCurveTo(cx - k, cy - k, cx, cy - r)
  ctx.closePath()
  ctx.fill()
}

function paint(ctx, eyes, e, cx, cy) {
  ctx.reset()
  var c = eyes.color, a = eyes.accent || eyes.color, w, h, r
  if (STYLES.indexOf(eyes.style) < 0) return false
  // the big white eyeball every look sits on, with a soft shadow under it
  ctx.fillStyle = "rgba(0, 0, 0, 0.26)"; dot(ctx, cx, cy + e * 0.05, e * 1.16)
  // a ball, not a disc: lit from the top left, greying toward the far edge,
  // with the shadow the brow casts across its top
  var ball = ctx.createRadialGradient(cx - e * 0.35, cy - e * 0.4, 0, cx - e * 0.35, cy - e * 0.4, e * 1.7)
  ball.addColorStop(0, "#FFFFFF")
  ball.addColorStop(0.55, "#FFFFFF")
  ball.addColorStop(1, "#B9C0D2")
  ctx.fillStyle = ball; dot(ctx, cx, cy, e * 1.14)
  var brow = ctx.createLinearGradient(0, cy - e * 1.14, 0, cy - e * 0.3)
  brow.addColorStop(0, "rgba(30, 24, 48, 0.4)")
  brow.addColorStop(1, "rgba(30, 24, 48, 0)")
  ctx.fillStyle = brow; dot(ctx, cx, cy, e * 1.14)
  switch (eyes.style) {
  case "sparkle": // dark oval warming to the accent at the bottom, a star shine
    w = 1.3 * e; h = 1.6 * e
    var g = ctx.createLinearGradient(0, cy - h / 2, 0, cy + h / 2)
    g.addColorStop(0.45, c)
    g.addColorStop(1, a)
    ctx.fillStyle = g
    oval(ctx, cx, cy, w, h)
    white(ctx); star(ctx, cx - w * 0.16, cy - h * 0.2, e * 0.36)
    white(ctx, 0.85); dot(ctx, cx + w * 0.2, cy + h * 0.24, e * 0.11)
    return true
  case "cat": // round iris with a darker ring, a tall soft pupil
    r = 0.75 * e
    ctx.fillStyle = a; dot(ctx, cx, cy, r)
    ctx.fillStyle = c; dot(ctx, cx, cy, r * 0.86)
    ctx.fillStyle = "#15110F"; oval(ctx, cx, cy + e * 0.04, e * 0.48, e * 1.04)
    white(ctx); dot(ctx, cx - r * 0.38, cy - r * 0.4, e * 0.24)
    white(ctx, 0.8); dot(ctx, cx + r * 0.36, cy + r * 0.42, e * 0.1)
    return true
  case "button": // a small button with a rim and one big shine
    r = 0.55 * e
    ctx.fillStyle = a; dot(ctx, cx, cy, r + e * 0.14)
    ctx.fillStyle = c; dot(ctx, cx, cy, r)
    white(ctx); dot(ctx, cx - r * 0.32, cy - r * 0.34, e * 0.2)
    return true
  case "led": // a rounded LED square glowing in the accent
    w = 1.35 * e; h = 1.25 * e
    ctx.fillStyle = c; glowing(ctx, a, e); box(ctx, cx, cy, w, h, e * 0.42); flat(ctx)
    white(ctx, 0.9); box(ctx, cx - w * 0.17, cy - h * 0.25, w * 0.3, h * 0.22, h * 0.11)
    white(ctx, 0.7); dot(ctx, cx + w * 0.22, cy + h * 0.22, e * 0.08)
    return true
  case "glow": // an oval of light with a halo and two shines
    w = 1.15 * e; h = 1.55 * e
    ctx.fillStyle = c; glowing(ctx, a, e); oval(ctx, cx, cy, w, h); flat(ctx)
    white(ctx); dot(ctx, cx - w * 0.17, cy - h * 0.2, e * 0.2)
    white(ctx, 0.8); dot(ctx, cx + w * 0.18, cy + h * 0.22, e * 0.09)
    return true
  }
  return false
}
