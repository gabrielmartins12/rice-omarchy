.pragma library

// The night-light schedule in ~/.config/hypr/hyprsunset.conf: a day profile
// (identity) and, when scheduled, a night profile with a temperature.

function _profiles(text) {
  var out = [], re = /profile\s*\{([^}]*)\}/g, m
  while ((m = re.exec(String(text || "")))) {
    var p = {}
    m[1].split("\n").forEach(function(line) {
      var kv = line.replace(/#.*/, "").split("=")
      if (kv.length === 2) p[kv[0].trim()] = kv[1].trim()
    })
    out.push(p)
  }
  return out
}

// { start: "20:00", end: "07:00", temperature: 4000 }, or null with no night profile.
function parse(text) {
  var ps = _profiles(text), night = null, day = null
  ps.forEach(function(p) {
    if (p.temperature && p.time) night = p
    else if (p.identity === "true" && p.time) day = p
  })
  if (!night) return null
  return { start: night.time, end: day ? day.time : "07:00", temperature: Number(night.temperature) }
}

function render(sched) {
  var day = sched ? sched.end : "07:00"
  var text = "# Written by the rice island (Tela page). Day: no tint.\nprofile {\n    time = " + day + "\n    identity = true\n}\n"
  if (sched) text += "\n# Night light\nprofile {\n    time = " + sched.start + "\n    temperature = " + Math.round(sched.temperature) + "\n}\n"
  return text
}
