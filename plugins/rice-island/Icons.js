.pragma library

// Line icons from the approved island sketch (24 × 24, stroke 1.8, round).
// Some paths come from Lucide (ISC), see THIRD_PARTY.md
// `currentColor` is replaced by the colour asked for.
var PATHS = {
  "home": "<path d=\"M3 10.5 12 3l9 7.5V21H3z\"/><path d=\"M9 21v-6h6v6\"/>",
  "bot": "<rect x=\"4\" y=\"8\" width=\"16\" height=\"12\" rx=\"4\"/><path d=\"M12 4v4\"/><circle cx=\"9\" cy=\"14\" r=\"1.2\" fill=\"currentColor\"/><circle cx=\"15\" cy=\"14\" r=\"1.2\" fill=\"currentColor\"/>",
  "agent": "<rect x=\"3\" y=\"4\" width=\"18\" height=\"16\" rx=\"2\"/><path d=\"m7 9 3 3-3 3M13 15h4\"/>",
  "music": "<path d=\"M9 18V5l11-2v13\"/><circle cx=\"6\" cy=\"18\" r=\"3\"/><circle cx=\"17\" cy=\"16\" r=\"3\"/>",
  "wifi": "<path d=\"M2 8.8a15 15 0 0 1 20 0M5 12.4a10 10 0 0 1 14 0M8.5 15.9a5 5 0 0 1 7 0\"/><circle cx=\"12\" cy=\"19.5\" r=\"1\" fill=\"currentColor\"/>",
  "bt": "<path d=\"m7 7 10 10-5 5V2l5 5L7 17\"/>",
  "vol": "<path d=\"M4 9h4l5-4v14l-5-4H4z\"/><path d=\"M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12\"/>",
  "mute": "<path d=\"M4 9h4l5-4v14l-5-4H4z\"/><path d=\"m17 9 5 6M22 9l-5 6\"/>",
  "mon": "<rect x=\"2\" y=\"4\" width=\"20\" height=\"13\" rx=\"2\"/><path d=\"M8 21h8M12 17v4\"/>",
  "zap": "<path d=\"M13 2 4 14h7l-1 8 9-12h-7z\"/>",
  "bell": "<path d=\"M6 16V11a6 6 0 0 1 12 0v5l2 2H4z\"/><path d=\"M10 21h4\"/>",
  "belloff": "<path d=\"M6 16V11a6 6 0 0 1 9.3-5M18 11v5l2 2H8M10 21h4M3 3l18 18\"/>",
  "cloud": "<path d=\"M7 18a4 4 0 0 1-.6-8 6 6 0 0 1 11.4 1.5A3.5 3.5 0 0 1 17.5 18z\"/>",
  "send": "<path d=\"M22 2 11 13M22 2l-7 20-4-9-9-4z\"/>",
  "cpu": "<rect x=\"6\" y=\"6\" width=\"12\" height=\"12\" rx=\"2\"/><path d=\"M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4\"/>",
  "lock": "<rect x=\"5\" y=\"11\" width=\"14\" height=\"10\" rx=\"2\"/><path d=\"M8 11V7a4 4 0 0 1 8 0v4\"/>",
  "moon": "<path d=\"M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z\"/>",
  "mic": "<rect x=\"9\" y=\"3\" width=\"6\" height=\"11\" rx=\"3\"/><path d=\"M5 11a7 7 0 0 0 14 0M12 18v3\"/>",
  "sun": "<circle cx=\"12\" cy=\"12\" r=\"4\"/><path d=\"M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4\"/>",
  "chev": "<path d=\"m9 6 6 6-6 6\"/>",
  "down": "<path d=\"m6 9 6 6 6-6\"/>",
  "plus": "<path d=\"M12 5v14M5 12h14\"/>",
  "clip": "<path d=\"m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48\"/>",
  "head": "<path d=\"M4 15v-3a8 8 0 0 1 16 0v3\"/><rect x=\"3\" y=\"14\" width=\"5\" height=\"7\" rx=\"2\"/><rect x=\"16\" y=\"14\" width=\"5\" height=\"7\" rx=\"2\"/>",
  "speaker": "<rect x=\"5\" y=\"3\" width=\"14\" height=\"18\" rx=\"2\"/><circle cx=\"12\" cy=\"14\" r=\"3\"/><circle cx=\"12\" cy=\"7.5\" r=\"1\" fill=\"currentColor\"/>",
  "rotate": "<path d=\"M20 12a8 8 0 1 1-3-6.2M20 4v5h-5\"/>",
  "prev": "<path d=\"M6 5h2v14H6zM20 5v14L9 12z\" fill=\"currentColor\" stroke=\"none\"/>",
  "next": "<path d=\"M16 5h2v14h-2zM4 5v14l11-7z\" fill=\"currentColor\" stroke=\"none\"/>",
  "pause": "<path d=\"M7 4h3.5v16H7zM13.5 4H17v16h-3.5z\" fill=\"currentColor\" stroke=\"none\"/>",
  "eye": "<path d=\"M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/>",
  "undo": "<path d=\"M9 14 4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3\"/>",
  "arrow": "<path d=\"M5 12h14M13 6l6 6-6 6\"/>",
  "down2": "<path d=\"M12 4v12M7 11l5 5 5-5M5 20h14\"/>",
  "rec": "<circle cx=\"12\" cy=\"12\" r=\"5\" fill=\"currentColor\" stroke=\"none\"/>",
  "play": "<path d=\"M7 4v16l13-8z\" fill=\"currentColor\" stroke=\"none\"/>",
  "x": "<path d=\"M6 6l12 12M18 6 6 18\"/>",
  "archive": "<path d=\"M3 5h18v4H3zM5 9v10h14V9M10 13h4\"/>",
  "edit": "<path d=\"M4 20h4L19 9l-4-4L4 16zM13 7l4 4\"/>",
  "trash": "<path d=\"M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13\"/>",
  "check": "<path d=\"m5 12 5 5 9-10\"/>",
  "eyeoff": "<path d=\"M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.1M6.6 6.6A17 17 0 0 0 2 12s3.5 7 10 7a9.6 9.6 0 0 0 4.4-1.1\"/><path d=\"M9.9 9.9a3 3 0 0 0 4.2 4.2\"/>",
  "power": "<path d=\"M12 3v9M6.3 6.3a8 8 0 1 0 11.4 0\"/>",
  "battery": "<rect x=\"2\" y=\"7\" width=\"17\" height=\"10\" rx=\"2\"/><path d=\"M22 11v2\"/>",
  "download": "<path d=\"M12 4v12M7 11l5 5 5-5M5 20h14\"/>",
  "share": "<circle cx=\"6\" cy=\"12\" r=\"2.5\"/><circle cx=\"18\" cy=\"6\" r=\"2.5\"/><circle cx=\"18\" cy=\"18\" r=\"2.5\"/><path d=\"m8.2 10.8 7.6-3.6M8.2 13.2l7.6 3.6\"/>",
  "phone": "<rect x=\"7\" y=\"2\" width=\"10\" height=\"20\" rx=\"2\"/><path d=\"M11 18h2\"/>",
  "hotspot": "<circle cx=\"12\" cy=\"12\" r=\"2\"/><path d=\"M7.8 16.2a6 6 0 0 1 0-8.4M16.2 7.8a6 6 0 0 1 0 8.4M5 19a10 10 0 0 1 0-14M19 5a10 10 0 0 1 0 14\"/>",
  "folder": "<path d=\"M3 6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z\"/>",
  "file": "<path d=\"M6 2h8l4 4v16H6z\"/><path d=\"M14 2v4h4\"/>",
  "clipboard": "<rect x=\"6\" y=\"4\" width=\"12\" height=\"17\" rx=\"2\"/><path d=\"M9 4V2h6v2\"/>",
  "shuffle": "<path d=\"M3 6h4l10 12h4M3 18h4l3-3.6M14 9.6 17 6h4M18 3l3 3-3 3M18 15l3 3-3 3\"/>",
  "repeat": "<path d=\"M4 11V9a3 3 0 0 1 3-3h13M17 3l3 3-3 3M20 13v2a3 3 0 0 1-3 3H4M7 21l-3-3 3-3\"/>",
  "keyboard": "<rect x=\"2\" y=\"6\" width=\"20\" height=\"12\" rx=\"2\"/><path d=\"M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10\"/>",
  "mouse": "<rect x=\"6\" y=\"3\" width=\"12\" height=\"18\" rx=\"6\"/><path d=\"M12 7v4\"/>",
  "gamepad": "<rect x=\"2\" y=\"6\" width=\"20\" height=\"12\" rx=\"6\"/><path d=\"M6 12h4M8 10v4M15 13h.01M18 11h.01\"/>",
  "logout": "<path d=\"M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9\"/>",
  "stop": "<rect x=\"6\" y=\"6\" width=\"12\" height=\"12\" rx=\"2\"/>",
  "repeat1": "<path d=\"M4 11V9a3 3 0 0 1 3-3h13M17 3l3 3-3 3M20 13v2a3 3 0 0 1-3 3H4M7 21l-3-3 3-3\"/><path d=\"M11 10.5l1.5-1V15\"/>"
}

function url(name, color) {
  var body = PATHS[name]
  if (!body) return ""
  var c = String(color || "#ffffff")
  var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + body + "</svg>"
  return "data:image/svg+xml;utf8," + encodeURIComponent(svg.split("currentColor").join(c))
}
