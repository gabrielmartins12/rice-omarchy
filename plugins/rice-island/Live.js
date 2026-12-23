.pragma library

// What the island watches on its own: weather words, world clocks, and the
// pill's moments (a request, a recording, LocalSend, volume, a download).

// WMO weather code (open-meteo) -> i18n key of a short condition, "" if unknown.
var CONDITIONS = {
  0: "clear", 1: "mostlyClear", 2: "partlyCloudy", 3: "cloudy", 45: "fog", 48: "fog",
  51: "drizzleLight", 53: "drizzle", 55: "drizzleHeavy", 56: "freezingDrizzle", 57: "freezingDrizzle",
  61: "rainLight", 63: "rain", 65: "rainHeavy", 66: "freezingRain", 67: "freezingRain",
  71: "snowLight", 73: "snow", 75: "snowHeavy", 77: "snow",
  80: "showersLight", 81: "showers", 82: "showersHeavy", 85: "snowShowers", 86: "snowShowers",
  95: "storm", 96: "stormHail", 99: "stormHail"
}

function conditionKey(code) {
  if (code === null || code === undefined || code === "") return ""
  var name = CONDITIONS[parseInt(String(code), 10)]
  return name ? "clima.cond." + name : ""
}

// The current numbers in the units the place uses (Omarchy's condition carries both).
function inUnits(now, imperial) {
  now = now || {}
  return {
    temp: (imperial ? now.temp_F : now.temp_C) || "",
    feels: (imperial ? now.FeelsLikeF : now.FeelsLikeC) || "",
    wind: (imperial ? now.windspeedMiles : now.windspeedKmph) || "",
    windKey: imperial ? "clima.windMph" : "clima.wind"
  }
}

// English city names (as the elsewhen widget writes them) that read differently in pt-BR.
var CITY_KEYS = {
  "london": "clima.city.london", "tokyo": "clima.city.tokyo", "sao paulo": "clima.city.saoPaulo",
  "new york": "clima.city.newYork", "berlin": "clima.city.berlin", "lisbon": "clima.city.lisbon",
  "rome": "clima.city.rome", "moscow": "clima.city.moscow", "beijing": "clima.city.beijing",
  "shanghai": "clima.city.shanghai", "singapore": "clima.city.singapore", "mexico city": "clima.city.mexicoCity",
  "istanbul": "clima.city.istanbul", "seoul": "clima.city.seoul", "amsterdam": "clima.city.amsterdam",
  "munich": "clima.city.munich", "zurich": "clima.city.zurich", "geneva": "clima.city.geneva",
  "vienna": "clima.city.vienna", "warsaw": "clima.city.warsaw", "prague": "clima.city.prague",
  "athens": "clima.city.athens", "stockholm": "clima.city.stockholm", "copenhagen": "clima.city.copenhagen",
  "brussels": "clima.city.brussels", "cape town": "clima.city.capeTown", "new delhi": "clima.city.newDelhi",
  "bangkok": "clima.city.bangkok", "brasilia": "clima.city.brasilia", "bogota": "clima.city.bogota",
  "edinburgh": "clima.city.edinburgh", "jerusalem": "clima.city.jerusalem", "tehran": "clima.city.tehran"
}

function cityKey(name) {
  return CITY_KEYS[String(name || "").trim().toLowerCase().replace(/\s+/g, " ")] || ""
}

var ZONE_ID = /^[A-Za-z0-9_+\-\/]+$/

function _cities(list) {
  return (Array.isArray(list) ? list : []).filter(function(c) {
    return c && typeof c === "object" && ZONE_ID.test(String(c.zone || ""))
  }).map(function(c) { return { name: String(c.name || "").trim(), zone: String(c.zone) } })
}

// shell.json -> the cities for the world clocks: the island's own entry first,
// else an omarchy.elsewhen entry, wherever it sits in the bar.
function citiesFrom(config) {
  var layout = config && config.bar && config.bar.layout ? config.bar.layout : {}
  var entries = []
  Object.keys(layout).forEach(function(k) { if (Array.isArray(layout[k])) entries = entries.concat(layout[k]) })
  function find(id) {
    for (var i = 0; i < entries.length; i++) if (entries[i] && entries[i].id === id && Array.isArray(entries[i].cities)) return entries[i].cities
    return null
  }
  return _cities(find("rice.island") || find("omarchy.elsewhen"))
}

function _two(n) { return (n < 10 ? "0" : "") + n }

// One row per city outside the local zone whose offset is known.
// `offsets` is the elsewhen date probe: { zone: { offsetMinutes } }.
function clockRows(cities, offsets, localZone, nowMs, t) {
  return (cities || []).filter(function(c) {
    return c.zone !== localZone && offsets && offsets[c.zone] && typeof offsets[c.zone].offsetMinutes === "number"
  }).map(function(c) {
    var d = new Date(Number(nowMs) + offsets[c.zone].offsetMinutes * 60000), key = cityKey(c.name)
    var name = (key && t(key)) || c.name || c.zone.split("/").pop().replace(/_/g, " ")
    return { name: name, zone: c.zone, time: _two(d.getUTCHours()) + ":" + _two(d.getUTCMinutes()) }
  })
}

// The pill shows one moment at a time, the most urgent first.
var MOMENTS = ["request", "recording", "localsend", "volume", "download"]

function pickMoment(s) {
  s = s || {}
  for (var i = 0; i < MOMENTS.length; i++) if (s[MOMENTS[i]]) return MOMENTS[i]
  return "quiet"
}

// One line of `inotifywait --format '%e|%f'` -> { kind: from|to|write, name }, or null.
function downloadEvent(line) {
  var text = String(line || ""), bar = text.indexOf("|")
  if (bar < 0) return null
  var events = text.slice(0, bar).split(","), name = text.slice(bar + 1)
  if (!name || events.indexOf("ISDIR") >= 0) return null
  if (events.indexOf("MOVED_FROM") >= 0) return { kind: "from", name: name }
  if (events.indexOf("MOVED_TO") >= 0) return { kind: "to", name: name }
  if (events.indexOf("CLOSE_WRITE") >= 0) return { kind: "write", name: name }
  return null
}

// Files a browser or editor writes before the real one exists.
function isPartial(name) {
  var n = String(name || "")
  return /\.(part|crdownload|tmp|download|partial|opdownload)$/i.test(n) || /^[.~]/.test(n)
}

// Seconds -> "00:42", or "1:02:03" past an hour.
function elapsed(seconds) {
  var t = Math.floor(Number(seconds))
  if (!(t > 0)) t = 0
  var h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60
  return (h ? h + ":" : "") + _two(m) + ":" + _two(s)
}

// A request to run a command reads "quer rodar ..."; any other tool "pede: ...".
function askKey(tool) {
  return /bash|shell|exec|command/i.test(String(tool || "")) ? "pill.run" : "pill.asks"
}
