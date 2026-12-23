import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
// Omarchy's own weather icon table, read-only, so both show the same glyphs.
import "file:///usr/share/omarchy/shell/plugins/panels/weather/Model.js" as Weather

// Desktop widgets on the main screen: a 300 px column on the left, on the
// Bottom layer (above the wallpaper, under every window).
Item {
  id: root
  property var shell: null

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  // shell.json, on this plugin's plugins[] entry: { "id": "rice.desktop", "monitor": "DP-1" }
  property string monitor: ""
  readonly property var screen: {
    var all = Quickshell.screens
    return all[Model.pickScreen(all.map(function(s) { return s.name }), root.monitor)] || null
  }

  FileView {
    path: Quickshell.env("HOME") + "/.config/omarchy/shell.json"
    watchChanges: true
    onFileChanged: reload()
    onLoaded: {
      var wanted = Model.monitorFrom(text())
      if (wanted !== null) root.monitor = wanted
    }
  }

  readonly property real radius: Number(Commons.Color.pick("rice.radius", "10"))
  readonly property color card: Commons.Util.alpha(Commons.Color.pick("rice.card", Commons.Color.background),
                                                   Commons.Color.pickAlpha("rice.card-alpha", 0.93))
  readonly property color ink: Commons.Color.foreground
  readonly property string uiFont: Commons.Color.pick("rice.ui-font", Style.font.family)
  readonly property string signature: Commons.Color.pick("rice.signature", "")
  readonly property var locale: Qt.locale(Commons.I18n.formatLocale)

  // --- Weather: same sources as omarchy.weather -------------------------------
  property var place: null          // { name, latitude, longitude }
  property var weather: null        // open-meteo response, always in °C
  // °F where Omarchy's weather pill uses it: the place's country, then the locale.
  readonly property bool imperial: Weather.shouldUseImperial("",
    Weather.measurementLocale(Quickshell.env("LC_ALL"), Quickshell.env("LC_MEASUREMENT"), Quickshell.env("LANG") || Qt.locale().name),
    place ? place.country : "")

  FileView {
    path: Quickshell.env("HOME") + "/.local/state/omarchy/settings/weather.json"
    printErrors: false
    onLoaded: root.usePlace(Weather.parseLocationFile(text()))
    onLoadFailed: root.usePlace(null)
  }

  function usePlace(p) {
    var lat = p ? parseFloat(String(p.latitude)) : NaN
    if (!isNaN(lat)) { root.place = p; fetch.start(); return }
    if (!geo.running) geo.running = true
  }

  Process {
    id: geo
    command: ["curl", "-fsS", "--max-time", "4", "https://geo.omarchy.org/"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { root.place = JSON.parse(text) } catch (e) { return }
        fetch.start()
      }
    }
  }

  Process {
    id: fetch
    function start() {
      if (running || !root.place) return
      command = ["curl", "-fsS", "--max-time", "5", "https://api.open-meteo.com/v1/forecast"
        + "?latitude=" + encodeURIComponent(String(root.place.latitude))
        + "&longitude=" + encodeURIComponent(String(root.place.longitude))
        + "&current=temperature_2m,weather_code,is_day"
        + "&daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=auto"]
      running = true
    }
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: { try { root.weather = JSON.parse(text) } catch (e) {} }
    }
  }

  Timer {
    interval: Model.weatherRefreshMs(!!root.place)
    repeat: true
    running: true
    onTriggered: if (root.place) fetch.start(); else if (!geo.running) geo.running = true
  }

  // --- Tasks --------------------------------------------------------------------
  readonly property string todoDir: Quickshell.env("HOME") + "/.local/share/rice"
  property var todos: []
  property bool todosWritable: false
  property bool todoReadError: false

  FileView {
    id: todoFile
    path: root.todoDir + "/todo.json"
    atomicWrites: true
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: {
      var result = Model.loadTodos(text())
      if (result.backup !== null) badFile.setText(result.backup)
      root.todos = result.items
      root.todosWritable = true
      root.todoReadError = false
    }
    onLoadFailed: function(error) {
      root.todos = []
      // Missing is fine; anything else must not be overwritten by a save.
      root.todosWritable = error === FileViewError.FileNotFound
      root.todoReadError = !root.todosWritable
    }
  }
  FileView { id: badFile; path: root.todoDir + "/todo.json.bad"; atomicWrites: true; printErrors: false; blockLoading: true }

  function saveTodos(items) {
    root.todos = items
    if (root.todosWritable) todoFile.setText(Model.saveTodos(items))
  }

  Component.onCompleted: Quickshell.execDetached(["mkdir", "-p", root.todoDir])

  PanelWindow {
    id: window
    screen: root.screen
    visible: !!root.screen
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Bottom
    WlrLayershell.namespace: "rice-desktop"
    // Keys only after a click in the task field.
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
    exclusionMode: ExclusionMode.Normal
    exclusiveZone: 0
    anchors { top: true; left: true }
    margins { top: Style.gapsOut; left: Style.gapsOut }
    implicitWidth: 300
    implicitHeight: column.implicitHeight

    Column {
      id: column
      width: Style.space(300)
      spacing: Style.gapsOut

      CalendarCard { width: parent.width; desk: root; strings: strings }
      WeatherCard { width: parent.width; desk: root; strings: strings }
      TodoCard { width: parent.width; desk: root; strings: strings }
    }
  }
}
