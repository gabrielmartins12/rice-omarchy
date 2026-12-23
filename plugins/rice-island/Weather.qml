import QtQuick
import Quickshell
import Quickshell.Io
import "file:///usr/share/omarchy/shell/plugins/panels/weather/Model.js" as Model
import "Live.js" as Live

// The island's weather, from the same sources as Omarchy's: the saved place
// (~/.local/state/omarchy/settings/weather.json) first, geo.omarchy.org only
// when there is none, then open-meteo. At start and every 30 min; every
// minute while offline, so a network that comes up late is picked up.
Item {
  id: weather
  property var strings: null

  property var place: null
  // The saved place is read first, so the IP lookup only runs when there is none.
  property bool placeRead: false
  property var report: null
  property bool offline: false
  readonly property var now: Model.openMeteoCurrentCondition(report)
  // °F and mph where Omarchy's weather pill uses them: the place's country, then the locale.
  readonly property bool imperial: Model.shouldUseImperial("",
    Model.measurementLocale(Quickshell.env("LC_ALL"), Quickshell.env("LC_MEASUREMENT"), Quickshell.env("LANG") || Qt.locale().name),
    place ? place.country : "")
  readonly property var shown: Live.inUnits(now, imperial)
  readonly property var days: Model.openMeteoForecastDays(report, Qt.formatDate(new Date(), "yyyy-MM-dd"))
  readonly property string condition: now && strings && Live.conditionKey(now.openMeteoWeatherCode)
                                      ? strings.t(Live.conditionKey(now.openMeteoWeatherCode)) : ""
  readonly property string icon: now ? Model.iconForOpenMeteoCode(now.openMeteoWeatherCode, Number(now.isDay) === 0) : ""

  function hasCoords(p) { return !!p && p.latitude !== null && p.longitude !== null }

  FileView {
    path: Quickshell.env("HOME") + "/.local/state/omarchy/settings/weather.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: {
      var p = Model.parseLocationFile(text())
      // A saved place always wins, also over one the IP lookup found.
      if (weather.hasCoords(p)) { weather.place = p; weather.report = null }
      weather.placeRead = true
      Qt.callLater(weather.fetch)
    }
    onLoadFailed: { weather.placeRead = true; Qt.callLater(weather.fetch) }
  }
  Process {
    id: geo
    command: ["curl", "-fsS", "--max-time", "4", "https://geo.omarchy.org/"]
    stdout: StdioCollector {
      onStreamFinished: {
        var p = Model.parseLocationFile(text)
        if (weather.hasCoords(p) && !weather.place) { weather.place = p; Qt.callLater(weather.fetch) }
      }
    }
    onExited: function(code) { if (code !== 0) weather.offline = true }
  }
  Process {
    id: forecast
    stdout: StdioCollector { onStreamFinished: { try { weather.report = JSON.parse(text); weather.offline = false } catch (e) {} } }
    onExited: function(code) { if (code !== 0 && !weather.report) weather.offline = true }
  }
  function fetch() {
    if (!placeRead || geo.running || forecast.running) return
    if (!place) { geo.running = true; return }
    forecast.command = ["curl", "-fsS", "--max-time", "5", "https://api.open-meteo.com/v1/forecast?latitude=" + place.latitude
      + "&longitude=" + place.longitude
      + "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,is_day"
      // No forecast_days: with it this exact query gets a 403 from open-meteo (seen 2026-12-20).
      + "&daily=weather_code,temperature_2m_max,temperature_2m_min&timezone=auto"]
    forecast.running = true
  }
  Timer { interval: weather.offline ? 60 * 1000 : 30 * 60 * 1000; repeat: true; running: true; onTriggered: weather.fetch() }
}
