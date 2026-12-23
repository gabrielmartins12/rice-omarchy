import QtQuick
import Quickshell
import Quickshell.Io
import "file:///usr/share/omarchy/shell/plugins/panels/elsewhen/Model.js" as Elsewhen
import "Live.js" as Live

// World clocks: the cities on the island's shell.json entry (else on the
// omarchy.elsewhen widget), read only. QML has no Intl, so a `date` probe gives
// each zone's offset (again every hour, for daylight saving) and the clocks
// tick with `nowMs`, which the island moves each minute. The city in the local zone is left out.
Item {
  id: clocks
  property var strings: null
  property var cities: []
  property var offsets: ({})
  property string localZone: ""
  property real nowMs: Date.now()
  readonly property var list: Live.clockRows(cities, offsets, localZone, nowMs,
                                             function(key) { return clocks.strings ? clocks.strings.t(key) : "" })

  FileView {
    path: Quickshell.env("HOME") + "/.config/omarchy/shell.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: {
      var next = []
      try { next = Live.citiesFrom(JSON.parse(text())) } catch (e) {}
      if (JSON.stringify(next) !== JSON.stringify(clocks.cities)) clocks.cities = next
    }
  }
  onCitiesChanged: probe()

  property bool probeQueued: false
  function probe() {
    if (probeProc.running) { probeQueued = true; return }
    probeProc.command = Elsewhen.probeCommand(cities.map(function(c) { return c.zone }), true)
    probeProc.running = true
  }
  Process {
    id: probeProc
    stdout: StdioCollector {
      onStreamFinished: {
        clocks.offsets = Elsewhen.parseProbe(text)
        var zone = Elsewhen.localZoneFromProbe(text)
        if (zone) clocks.localZone = zone
      }
    }
    onExited: if (clocks.probeQueued) { clocks.probeQueued = false; Qt.callLater(clocks.probe) }
  }
  Timer { interval: 60 * 60 * 1000; repeat: true; running: true; onTriggered: clocks.probe() }
}
