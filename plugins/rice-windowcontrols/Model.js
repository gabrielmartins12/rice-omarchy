.pragma library

// Quickshell gives Hyprland addresses without the 0x that dispatchers need.
// Only a hex address comes back; anything else is "" and never reaches a dispatch.
function windowAddress(raw) {
  var s = String(raw === null || raw === undefined ? "" : raw)
  if (s.indexOf("0x") !== 0) s = "0x" + s
  return /^0x[0-9a-fA-F]+$/.test(s) ? s : ""
}
