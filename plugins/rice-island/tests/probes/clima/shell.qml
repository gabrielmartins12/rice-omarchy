import QtQuick
import Quickshell
import qs.Commons as Commons
// Probe for the island's shared services, with the throwaway HOME of run.sh:
// a saved weather place must win over the IP location (review finding 4), and
// the world clocks read the island's cities, in pt-BR, without the local zone.
ShellRoot {
  Commons.Translations { id: strings; directory: "file://" + Quickshell.env("PLUGIN") + "/i18n" }
  Loader {
    id: weather
    source: "file://" + Quickshell.env("PLUGIN") + "/Weather.qml"
    onLoaded: item.strings = strings
  }
  Loader {
    id: clocks
    source: "file://" + Quickshell.env("PLUGIN") + "/Clocks.qml"
    onLoaded: item.strings = strings
  }
  Timer {
    interval: 7000; running: true
    onTriggered: {
      console.log("PROBE place:", weather.item && weather.item.place ? weather.item.place.name : "none")
      console.log("PROBE clocks:", clocks.item ? clocks.item.list.map(function(c) { return c.name }).join(",") : "none")
      Qt.quit()
    }
  }
}
