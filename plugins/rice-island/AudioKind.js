.pragma library

// What an audio output is, from its PipeWire node properties: "head" for
// headphones, headsets and Bluetooth audio, "speaker" for a monitor's speakers
// over HDMI or DisplayPort, "vol" for anything else. The name is the icon's.
function kind(props, name) {
  var p = props || {}, n = String(name || p["node.name"] || "")
  if (/^(headphone|headset|hands-?free|handset|earbuds?)$/i.test(String(p["device.form-factor"] || ""))
      || /headset|headphone/i.test(String(p["device.icon-name"] || ""))
      || p["device.api"] === "bluez5" || p["api.bluez5.address"] || /^bluez_/.test(n))
    return "head"
  // NVIDIA and Intel name DisplayPort audio "hdmi" too.
  if (/hdmi|displayport/i.test([p["device.profile.name"], p["api.alsa.path"], n].join(" "))) return "speaker"
  return "vol"
}

// The connector (DP-1) of the screen whose speakers these are: the monitor's
// EDID name is the node's nick, and the screen's model. "" when none matches.
function screenFor(props, screens) {
  var p = props || {}
  var nick = String(p["node.nick"] || p["alsa.name"] || "").trim().toLowerCase()
  if (!nick) return ""
  var list = screens || []
  for (var i = 0; i < list.length; i++)
    if (list[i] && String(list[i].model || "").trim().toLowerCase() === nick) return String(list[i].name || "")
  return ""
}

// A Bluetooth node's device address (AA:BB:…), to find its battery, or "".
function btAddress(props, name) {
  var p = props || {}
  if (p["api.bluez5.address"]) return String(p["api.bluez5.address"]).toUpperCase()
  var m = /^bluez_(?:output|input)\.([0-9A-F]{2}(?:_[0-9A-F]{2}){5})/i.exec(String(name || ""))
  return m ? m[1].replace(/_/g, ":").toUpperCase() : ""
}
