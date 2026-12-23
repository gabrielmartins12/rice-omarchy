.pragma library

var GAP = 32

// Mission-Control grid: every window scaled to fit its cell with its aspect
// kept, centered in the cell; the column count is the one that lets the
// smallest window be largest. Rects come back in the windows' order.
function gridLayout(windows, area) {
  var n = windows ? windows.length : 0
  if (n === 0) return []
  var best = null
  for (var cols = 1; cols <= n; cols++) {
    var rows = Math.ceil(n / cols)
    var cw = (area.width - GAP * (cols + 1)) / cols
    var ch = (area.height - GAP * (rows + 1)) / rows
    if (cw <= 0 || ch <= 0) continue
    var worst = Infinity
    for (var i = 0; i < n; i++)
      worst = Math.min(worst, Math.min(cw / windows[i].width, ch / windows[i].height, 1))
    if (!best || worst > best.scale) best = { cols: cols, rows: rows, cw: cw, ch: ch, scale: worst }
  }
  if (!best) return []
  var out = []
  for (var k = 0; k < n; k++) {
    var col = k % best.cols, row = Math.floor(k / best.cols)
    // The last row is centered when it is short.
    var inRow = row === best.rows - 1 ? n - row * best.cols : best.cols
    var offset = (best.cols - inRow) * (best.cw + GAP) / 2
    var s = Math.min(best.cw / windows[k].width, best.ch / windows[k].height, 1)
    var w = windows[k].width * s, h = windows[k].height * s
    out.push({
      x: area.x + GAP + offset + col * (best.cw + GAP) + (best.cw - w) / 2,
      y: area.y + GAP + row * (best.ch + GAP) + (best.ch - h) / 2,
      width: w,
      height: h
    })
  }
  return out
}
