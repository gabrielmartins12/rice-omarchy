.pragma library

// Pure row logic for the Bluetooth page: plain device rows in, labels out.

// BlueZ's freedesktop icon name ("audio-headset", "input-mouse", …) as a line icon.
function icon(name) {
  var s = String(name || "")
  if (/head|ear/.test(s)) return "head"
  if (/audio|speaker/.test(s)) return "speaker"
  if (/phone/.test(s)) return "phone"
  if (/keyboard/.test(s)) return "keyboard"
  if (/mouse|tablet/.test(s)) return "mouse"
  if (/gaming|joystick/.test(s)) return "gamepad"
  if (/computer/.test(s)) return "mon"
  return "bt"
}

// What the row's button does, as an omarchy-bluetooth-device action.
function action(row) {
  if (row.connected) return "disconnect"
  return row.paired || row.bonded || row.trusted ? "connect" : "pair"
}

function batteryText(row) {
  return row.battery >= 0 ? Math.round(row.battery * 100) + "%" : ""
}
