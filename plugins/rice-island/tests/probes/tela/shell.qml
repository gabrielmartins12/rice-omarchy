import QtQuick
import Quickshell
import QtTest
// Probe for the Tela page. A change applied with "Aplicar" must be undone when
// the page goes away before "Manter", when undone while it still runs, and say
// so when the undo fails; a drag follows the pointer. PROBE=destroy|undo-busy|undo-fail|one-call|sunset|drag
ShellRoot {
  QtObject { id: fake; property bool opened: true; property string uiFont: "monospace"; property var bar: null
             function confirm(m, c, a) {} function close() {} }
  QtObject { id: strings; function t(k) { return k } }
  FloatingWindow {
    visible: true; implicitWidth: 700; implicitHeight: 600
    Loader {
      id: loader; anchors.fill: parent
      source: "file://" + Quickshell.env("PLUGIN") + "/PageTela.qml"
      onLoaded: { item.island = fake; item.strings = strings }
    }
  }
  readonly property string mode: Quickshell.env("PROBE")
  TestEvent { id: ev }
  Timer {
    interval: 2500; running: true
    onTriggered: {
      var p = loader.item, s = p.screen
      if (mode === "drag") {
        // A real press, move and release on DP-1: 200 px straight right.
        var find = function(it, name) {
          if (it && it.modelData && it.modelData.name === (name || "DP-1") && it.drag !== undefined) return it
          var kids = it ? it.children : []
          for (var i = 0; i < kids.length; i++) { var r = find(kids[i], name); if (r) return r }
          return null
        }
        // In the page's coordinates: the dragged screen itself moves while dragged.
        // PROBE_TO=right: 200 px straight right; up: onto the top of HDMI-A-1.
        var dp = find(p), c = dp.mapToItem(p, dp.width / 2, dp.height / 2), to = Qt.point(c.x + 200, c.y)
        if (Quickshell.env("PROBE_TO") === "up") {
          var hd = find(p, "HDMI-A-1"); to = hd.mapToItem(p, hd.width / 2, hd.height * 0.12)
        }
        if (Quickshell.env("PROBE_TO") === "hover") {
          // The pointer only passes over the other screen: no button, so nothing may move.
          var h0 = find(p, "HDMI-A-1"), hc = h0.mapToItem(p, h0.width / 2, h0.height / 2), x0 = h0.x
          for (var j = 0; j <= 10; j++) ev.mouseMove(p, hc.x - 20 + 4 * j, hc.y - 20 + 4 * j, -1, Qt.NoButton, Qt.NoModifier)
          console.log("PROBE hover:", find(p, "HDMI-A-1").x === x0 && !find(p, "HDMI-A-1").drag && !dp.parent.aim ? "still" : "moved")
          Qt.quit()
          return
        }
        ev.mousePress(p, c.x, c.y, Qt.LeftButton, Qt.NoModifier, -1)
        for (var k = 1; k <= 10; k++) ev.mouseMove(p, c.x + (to.x - c.x) * k / 10, c.y + (to.y - c.y) * k / 10, -1, Qt.LeftButton, Qt.NoModifier)
        console.log("PROBE under pointer:", !!find(p).contains(find(p).mapFromItem(p, to.x, to.y)))
        ev.mouseRelease(p, to.x, to.y, Qt.LeftButton, Qt.NoModifier, -1)
        // The release re-lays the map, so the dragged item is a new one now.
        console.log("PROBE staged:", p.staged.x + "x" + p.staged.y)
        Qt.quit()
        return
      }
      if (mode === "sunset") {
        // Writes only to RICE_SUNSET_FILE, and restarts through the fake on PATH.
        if (!Quickshell.env("RICE_SUNSET_FILE") || Quickshell.env("PATH").indexOf(Quickshell.env("PROBE_BIN") + ":") !== 0) {
          console.log("PROBE refused: no temp file or fake bin"); Qt.quit(); return
        }
        p.setTimes("21:30", "06:30")
        quit.start()
        return
      }
      var other = s.modes.filter(function(m) { return m.value !== s.mode })[0]
      console.log("PROBE screen", s.name, "from", s.mode, "to", other.value)
      p.stage({ mode: other.value })
      // one-call: a drag staged on top goes in the same rice-screen call.
      if (mode === "one-call") p.stage({ x: s.x + 1, y: s.y })
      p.applyStaged()
      if (mode !== "one-call") later.start()
      quit.start()
    }
  }
  // undo-busy: undo while the change is still running; destroy: leave the page mid-countdown.
  Timer { id: later; interval: Quickshell.env("PROBE") === "undo-busy" ? 250 : 1200
          onTriggered: { var m = Quickshell.env("PROBE"); if (m === "destroy") loader.source = ""; else { loader.item.undoChange(); if (m === "undo-fail") report.start() } } }
  Timer { id: report; interval: 1500; onTriggered: console.log("PROBE error:", loader.item.error) }
  Timer { id: quit; interval: 3000; onTriggered: Qt.quit() }
}
