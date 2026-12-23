import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Bluetooth
import Quickshell.Networking
import Quickshell.Services.Pipewire
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages
import "Model.js" as Model
import "Sunset.js" as Sunset
import "Agora.js" as Agora
import "Tokens.js" as T

// Now, as the sketch draws it: the day with the weather and world clocks, what
// is playing, four switches, volume and brightness, the bots, LocalSend. Each
// block opens its own page; each switch only switches. Nothing here fetches.
Page {
  id: page
  readonly property string home: Quickshell.env("HOME")
  // QString.arg, but quiet while the strings are still loading (no markers yet).
  function fmt(s) { for (var i = 1; i < arguments.length; i++) if (s.indexOf("%" + i) >= 0) s = s.arg(arguments[i]); return s }
  function go(id) { if (island) island.page = id }
  function run(argv) { Quickshell.execDetached(argv) }

  readonly property var loc: Qt.locale(String(Commons.I18n.formatLocale || "pt-BR").replace("-", "_"))
  property date today: new Date()
  Timer { interval: 60000; repeat: true; running: page.live; onTriggered: page.today = new Date() }

  // --- header: weather and clocks come from the island (the Clima page fetches)
  readonly property var weather: island && island.weather && island.weather.now ? island.weather : null
  readonly property string weatherIcon: {
    var code = weather ? Number(weather.now.openMeteoWeatherCode) : NaN
    return code <= 1 ? (weather.now.isDay ? "sun" : "moon") : "cloud"
  }
  // Two clocks fit beside the weather (as in the sketch); the Clima page lists them all.
  readonly property string clocks: (island && island.clocks ? island.clocks : []).slice(0, 2)
    .map(function(c) { return c.name + " " + c.time }).join(" · ")

  // --- what the tiles show
  readonly property string wifiName: {
    var list = Networking.devices ? Networking.devices.values : []
    for (var i = 0; i < list.length; i++) {
      if (!list[i] || list[i].type !== DeviceType.Wifi) continue
      var nets = list[i].networks ? list[i].networks.values : []
      for (var j = 0; j < nets.length; j++) if (nets[j] && nets[j].connected) return String(nets[j].name)
    }
    return ""
  }
  readonly property var adapter: Bluetooth.defaultAdapter
  readonly property var btDevice: {
    var list = Bluetooth.devices ? Bluetooth.devices.values : []
    for (var i = 0; i < list.length; i++) if (list[i] && list[i].connected) return list[i]
    return null
  }
  readonly property string btDetail: {
    if (!adapter) return t("agora.noAdapter")
    if (!adapter.enabled) return t("agora.off")
    if (!btDevice) return t("agora.notConnected")
    var name = String(btDevice.name || btDevice.deviceName || "")
    return btDevice.batteryAvailable ? fmt(t("agora.battery"), Math.round(btDevice.battery * 100), name) : name
  }
  property var night: ({ enabled: false, temperature: 6500 })
  property var sunset: null
  FileView {
    path: page.home + "/.config/hypr/hyprsunset.conf"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: page.sunset = Sunset.parse(text())
    onLoadFailed: page.sunset = null
  }
  readonly property string nightDetail: night.enabled
    ? (sunset ? fmt(t("agora.nightUntil"), sunset.end) : t("agora.nightOn"))
    : (sunset ? fmt(t("agora.nightAt"), sunset.start) : t("agora.nightOff"))
  property bool dnd: false
  readonly property int unread: island && island.railState && island.railState.unread ? island.railState.unread : 0
  Process {
    id: readNight
    command: ["omarchy-shell", "nightlight", "status"]
    stdout: StdioCollector { onStreamFinished: { try { page.night = JSON.parse(text) } catch (e) {} } }
  }
  Process {
    id: readDnd
    command: ["omarchy-shell", "notifications", "isDnd"]
    stdout: StdioCollector { onStreamFinished: page.dnd = text.trim() === "on" }
  }

  // --- volume on the physical sink, and the outputs, as the Som page does it
  readonly property var sink: Pipewire.defaultAudioSink
  property string physicalName: ""
  readonly property var nodes: Pipewire.nodes ? Pipewire.nodes.values : []
  readonly property var names: nodes.map(function(n) { return n ? String(n.name) : "" })
  readonly property var volumeSink: {
    if (!sink || String(sink.name).indexOf("alsa_output.") === 0 || !physicalName) return sink
    for (var i = 0; i < nodes.length; i++) if (nodes[i] && nodes[i].name === physicalName) return nodes[i]
    return sink
  }
  property var availability: ({})
  readonly property var sinks: nodes.filter(function(n) {
    return n && n.isSink && !n.isStream && !AudioNodes.platformHides(n.name, page.names) && page.availability[n.name] !== "0"
  })
  PwObjectTracker { objects: page.sinks.concat([page.sink, page.volumeSink].filter(Boolean)) }
  Process {
    id: physical
    command: ["omarchy-audio-output-sink"]
    stdout: StdioCollector { onStreamFinished: page.physicalName = text.trim() }
  }
  Process {
    id: readAvailability
    command: ["omarchy-audio-sink-availability"]
    stdout: StdioCollector { onStreamFinished: page.availability = Pages.parseKv(text) }
  }
  onSinkChanged: physical.running = true
  function sinkLabel(n) {
    if (!n) return ""
    var p = n.properties || {}
    return n.nickname || p["node.nick"] || p["device.profile.description"] || n.description || n.name
  }
  function useSink(id) {
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i]
      if (n && String(n.id) === id) {
        Pipewire.preferredDefaultAudioSink = n
        run(["omarchy-audio-output-set-default", String(n.id), String(n.name)])
        return
      }
    }
  }

  // --- brightness of the screen in focus; no DDC, no row
  property int light: -1
  property int wantedLight: -1
  Process {
    id: readLight
    command: ["omarchy-brightness-display"]
    stdout: StdioCollector { onStreamFinished: { var n = parseInt(text, 10); page.light = isNaN(n) ? -1 : n } }
    onExited: function(code) { if (code !== 0) page.light = -1 }
  }
  Timer {
    id: writeLight
    interval: 180
    onTriggered: page.run(["omarchy-brightness-display", "--no-osd", page.wantedLight + "%"])
  }

  // --- media: the island's player; Mpris does not push the position
  readonly property var player: island ? island.player : null
  readonly property bool timed: !!player && player.lengthSupported && player.length > 0
  Timer {
    interval: 1000
    repeat: true
    running: page.live && !!page.player && page.player.isPlaying
    onTriggered: page.player.positionChanged()
  }

  // --- bots
  readonly property var agents: island ? island.agents : null
  readonly property var team: agents && agents.team ? agents.team : []
  readonly property var request: agents && agents.queue && agents.queue.length ? agents.queue[0] : null
  readonly property var ask: request ? Agora.askView(request, team, home) : null
  function botState(id) { return agents && agents.bots && agents.bots[id] ? agents.bots[id].state : "idle" }
  readonly property var busy: team.filter(function(b) { return ["thinking", "working", "talking"].indexOf(page.botState(b.id)) >= 0 })
                                  .map(function(b) { return b.name })

  // --- LocalSend: alias and last receive from its settings file, which also
  // holds its private key; Agora.localSend keeps only those two things.
  property var ls: ({ alias: "", last: null })
  property bool lsRunning: false
  FileView {
    path: page.home + "/.local/share/org.localsend.localsend_app/shared_preferences.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: page.ls = Agora.localSend(text(), Date.now())
    onLoadFailed: page.ls = { alias: "", last: null }
  }
  Process {
    id: lsCheck
    command: ["pgrep", "-x", "localsend"]
    onExited: function(code) { page.lsRunning = code === 0 }
  }
  Timer { interval: 5000; repeat: true; running: page.live; triggeredOnStart: true; onTriggered: lsCheck.running = true }
  readonly property string lsLast: {
    var l = ls.last
    if (!l) return ""
    var what = l.kind === "image" ? (l.count === 1 ? t("localsend.image1") : fmt(t("localsend.imageN"), l.count))
             : l.kind === "video" ? (l.count === 1 ? t("localsend.video1") : fmt(t("localsend.videoN"), l.count))
             : (l.count === 1 ? t("localsend.file1") : fmt(t("localsend.fileN"), l.count))
    var m = Math.max(0, Math.floor((today.getTime() - l.at) / 60000))
    var when = m < 1 ? t("localsend.justNow") : m < 60 ? fmt(t("localsend.minAgo"), m) : fmt(t("localsend.hoursAgo"), Math.floor(m / 60))
    return fmt(t("localsend.got"), what, when, l.from)
  }

  Timer { id: rereadLater; interval: 500; onTriggered: { readNight.running = true; readDnd.running = true } }
  function refresh() {
    today = new Date()
    readNight.running = true; readDnd.running = true; readLight.running = true
    physical.running = true; readAvailability.running = true
  }
  onLiveChanged: if (live) refresh()
  Component.onCompleted: refresh()


  // --- header: the day, the weather, the world clocks
  Item {
    width: parent.width
    height: Style.space(34)
    Text {
      id: day
      anchors.left: parent.left
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: { var s = page.today.toLocaleDateString(page.loc, page.t("agora.dateFormat")); return s.charAt(0).toUpperCase() + s.slice(1) }
      color: page.ink
      font.family: page.uiFont
      font.pixelSize: Math.round(Style.font.heading * 1.25)
      font.weight: Font.DemiBold
    }
    Item {
      id: sky
      visible: !!page.weather
      anchors.left: day.right
      anchors.leftMargin: Style.space(14)
      anchors.verticalCenter: parent.verticalCenter
      width: skyRow.implicitWidth
      height: Style.space(28)
      opacity: skyHit.containsMouse ? 1 : 0.78
      Row {
        id: skyRow
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(8)
        Icon { anchors.verticalCenter: parent.verticalCenter; name: page.weatherIcon; color: page.ink; size: Style.space(16) }
        Text {
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: page.weather ? [page.weather.shown.temp + "°", page.weather.condition].filter(function(s) { return !!s }).join(" · ") : ""
          color: page.ink
          font.family: Style.font.family
          font.pixelSize: Style.font.body
          font.features: { "tnum": 1 }
        }
      }
      MouseArea { id: skyHit; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.go("clima") }
    }
    Text {
      id: clocksText
      anchors.left: sky.visible ? sky.right : day.right
      anchors.leftMargin: Style.space(14)
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      horizontalAlignment: Text.AlignRight
      elide: Text.ElideRight
      textFormat: Text.PlainText
      // Whole clocks only: two when they fit beside the weather, else the first.
      text: bothClocks.width <= width ? page.clocks : page.clocks.split(" · ")[0]
      TextMetrics { id: bothClocks; font: clocksText.font; text: page.clocks }
      color: page.ink
      opacity: T.secondary
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      font.features: { "tnum": 1 }
      MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.go("clima") }
    }
  }

  // --- media
  Box {
    visible: !!page.player
    font: page.uiFont
    Item {
      width: parent.width
      height: Style.space(80)
      MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.go("midia") }
      Cover { id: cover; player: page.player; size: Style.space(80) }
      Column {
        anchors.left: cover.right
        anchors.leftMargin: Style.space(16)
        anchors.right: controls.left
        anchors.rightMargin: Style.space(16)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(6)
        Text {
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.player ? (page.player.trackTitle || page.player.identity || "") : ""
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.heading
          font.weight: Font.DemiBold
        }
        Text {
          visible: text !== ""
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.player ? [page.player.trackArtist, page.player.identity].filter(function(s) { return !!s }).join(" · ") : ""
          color: page.ink
          opacity: T.secondary
          font.family: Style.font.family
          font.pixelSize: Style.font.bodySmall
        }
        Item {
          visible: page.timed
          width: parent.width
          height: Style.space(16)
          Text {
            id: position
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            textFormat: Text.PlainText
            text: page.timed ? Pages.clock(page.player.position) : ""
            color: page.ink
            opacity: T.secondary
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.features: { "tnum": 1 }
          }
          Meter {
            anchors.left: position.right
            anchors.leftMargin: Style.space(10)
            anchors.right: length.left
            anchors.rightMargin: Style.space(10)
            anchors.verticalCenter: parent.verticalCenter
            player: page.player
          }
          Text {
            id: length
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            textFormat: Text.PlainText
            text: page.timed ? Pages.clock(page.player.length) : ""
            color: page.ink
            opacity: T.secondary
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.features: { "tnum": 1 }
          }
        }
      }
      Row {
        id: controls
        anchors.right: output.left
        anchors.rightMargin: Style.space(16)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(8)
        GhostIcon {
          anchors.verticalCenter: parent.verticalCenter
          icon: "prev"
          tip: page.t("midia.previous")
          enabled: !!page.player && page.player.canGoPrevious
          onClicked: page.player.previous()
        }
        AccentButton {
          width: Style.space(44)
          height: width
          icon: page.player && page.player.isPlaying ? "pause" : "play"
          tooltip: page.player && page.player.isPlaying ? page.t("midia.pause") : page.t("midia.play")
          enabled: !!page.player && page.player.canTogglePlaying
          onClicked: page.player.togglePlaying()
        }
        GhostIcon {
          anchors.verticalCenter: parent.verticalCenter
          icon: "next"
          tip: page.t("midia.next")
          enabled: !!page.player && page.player.canGoNext
          onClicked: page.player.next()
        }
      }
      // The output, as a button with a headphone; the Omarchy dropdown on top of
      // it, unseen, does the choosing (its popup, its keys).
      Item {
        id: output
        property bool hot: false
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: Style.space(150)
        height: Style.space(32)
        Accessible.name: page.t("agora.output")
        Rectangle {
          anchors.fill: parent
          radius: Style.cornerRadius
          color: output.hot ? Commons.Util.alpha(page.ink, T.hover) : "transparent"
          border.width: 1
          border.color: Commons.Util.alpha(page.ink, 0.3)
          Icon { id: headIcon; anchors.left: parent.left; anchors.leftMargin: Style.space(10); anchors.verticalCenter: parent.verticalCenter; name: "head"; color: page.ink; size: Style.space(16) }
          Icon { id: downIcon; anchors.right: parent.right; anchors.rightMargin: Style.space(10); anchors.verticalCenter: parent.verticalCenter; name: "down"; color: page.ink; size: Style.space(16) }
          Text {
            anchors.left: headIcon.right
            anchors.leftMargin: Style.space(6)
            anchors.right: downIcon.left
            anchors.rightMargin: Style.space(6)
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
            text: page.sinkLabel(page.volumeSink)
            color: page.ink
            font.family: page.uiFont
            font.pixelSize: Style.font.body
            font.weight: Font.DemiBold
          }
        }
        Dropdown {
          anchors.fill: parent
          opacity: 0
          showLabel: false
          options: page.sinks.map(function(n) { return { value: String(n.id), label: page.sinkLabel(n) } })
          value: page.sink ? String(page.sink.id) : ""
          onChanged: function(value) { page.useSink(value) }
          onHovered: function(isHovered) { output.hot = isHovered }
        }
      }
    }
  }
  Box {
    visible: !page.player
    font: page.uiFont
    Row {
      spacing: Style.space(10)
      Icon { anchors.verticalCenter: parent.verticalCenter; name: "music"; color: page.ink; opacity: 0.55; size: Style.space(16) }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.t("midia.empty")
        color: page.ink
        opacity: T.secondary
        font.family: page.uiFont
        font.pixelSize: Style.font.body
      }
    }
  }

  // --- four switches: the body opens the page, the switch only switches
  component Tile: Rectangle {
    id: tile
    property string icon: ""
    property string label: ""
    property string detail: ""
    property bool on: false
    property bool can: true
    property string opens: ""
    signal flipped()
    height: Style.space(52)
    radius: Style.cornerRadius
    color: Commons.Util.alpha(page.ink, (tile.on ? T.current : 0) + (body.containsMouse ? T.hover : 0))
    border.width: 1
    border.color: Commons.Util.alpha(page.ink, T.hairline)
    Accessible.role: Accessible.Button
    Accessible.name: tile.label
    MouseArea { id: body; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.go(tile.opens) }
    activeFocusOnTab: true
    Keys.onReturnPressed: page.go(tile.opens)
    Keys.onEnterPressed: page.go(tile.opens)
    FocusRing {}
    Icon {
      id: mark
      anchors.left: parent.left
      anchors.leftMargin: Style.space(12)
      anchors.verticalCenter: parent.verticalCenter
      name: tile.icon
      color: page.ink
      size: Style.space(16)
    }
    Column {
      anchors.left: mark.right
      anchors.leftMargin: Style.space(10)
      anchors.right: flip.left
      anchors.rightMargin: Style.space(8)
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.space(1)
      Text {
        width: parent.width
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: tile.label
        color: page.ink
        font.family: page.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
      Text {
        width: parent.width
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: tile.detail
        color: page.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
    }
    Switch {
      id: flip
      anchors.right: parent.right
      anchors.rightMargin: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      enabled: tile.can
      checked: tile.on
      onToggled: tile.flipped()
    }
  }

  Grid {
    width: parent.width
    columns: 2
    columnSpacing: Style.space(10)
    rowSpacing: Style.space(10)
    Tile {
      width: (parent.width - parent.columnSpacing) / 2
      icon: "wifi"
      label: page.t("page.wifi")
      on: Networking.wifiEnabled
      detail: !Networking.wifiEnabled ? page.t("agora.off") : page.wifiName || page.t("agora.notConnected")
      opens: "wifi"
      onFlipped: Networking.wifiEnabled = !Networking.wifiEnabled
    }
    Tile {
      width: (parent.width - parent.columnSpacing) / 2
      icon: "bt"
      label: page.t("page.bluetooth")
      can: !!page.adapter
      on: !!page.adapter && page.adapter.enabled
      detail: page.btDetail
      opens: "bluetooth"
      onFlipped: page.run(["omarchy-bluetooth-power", page.adapter.enabled ? "off" : "on"])
    }
    Tile {
      width: (parent.width - parent.columnSpacing) / 2
      icon: "moon"
      label: page.t("agora.night")
      on: !!page.night.enabled
      detail: page.nightDetail
      opens: "tela"
      onFlipped: { page.night = { enabled: !page.night.enabled, temperature: page.night.temperature }; page.run(["omarchy-shell", "nightlight", "toggle"]); rereadLater.restart() }
    }
    Tile {
      width: (parent.width - parent.columnSpacing) / 2
      icon: "belloff"
      label: page.t("avisos.dnd")
      on: page.dnd
      detail: page.unread === 0 ? page.t("agora.unreadNone") : page.unread === 1 ? page.t("agora.unreadOne") : page.fmt(page.t("agora.unreadMany"), page.unread)
      opens: "avisos"
      onFlipped: { page.dnd = !page.dnd; page.run(["omarchy-shell", "notifications", "toggleDnd"]); rereadLater.restart() }
    }
  }

  // --- volume and brightness, icons for labels
  Box {
    font: page.uiFont
    spacing: 0
    Level {
      readonly property var audio: page.volumeSink && page.volumeSink.audio ? page.volumeSink.audio : null
      bar: page.island && page.island.bar ? page.island.bar : null
      enabled: !!audio
      icon: audio && audio.muted ? "mute" : "vol"
      iconName: page.t("agora.mute")
      iconActs: true
      minimum: 0
      maximum: 100
      step: 1
      value: audio ? Math.round(audio.volume * 100) : 0
      text: audio ? Math.round(audio.volume * 100) + "%" : "—"
      onMoved: function(v) { if (audio) audio.volume = v / 100 }
      onMute: audio.muted = !audio.muted
    }
    Level {
      visible: page.light >= 0
      height: visible ? Style.space(32) : 0
      bar: page.island && page.island.bar ? page.island.bar : null
      icon: "sun"
      iconName: page.t("agora.brightness")
      minimum: 1
      maximum: 100
      step: 1
      value: Math.max(1, page.light)
      text: page.light + "%"
      onMoved: function(v) { page.light = Math.round(v); page.wantedLight = page.light; writeLight.restart() }
    }
  }

  // --- the bots: faces, and who is waiting for you
  Box {
    font: page.uiFont
    Item {
      width: parent.width
      height: Math.max(Style.space(42), words.implicitHeight)
      Row {
        id: faces
        anchors.left: parent.left
        anchors.leftMargin: Style.space(4)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(8)
        Repeater {
          model: page.team
          BotFace {
            required property var modelData
            bot: modelData
            state: page.botState(modelData.id)
            size: Style.space(34)
            frozen: !page.live
          }
        }
      }
      Column {
        id: words
        anchors.left: faces.right
        anchors.leftMargin: Style.space(16)
        anchors.right: see.left
        anchors.rightMargin: Style.space(12)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(2)
        Text {
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.ask ? page.fmt(page.t("agora.waits"), page.ask.name || Model.agentLook(page.request.agent).name)
              : page.busy.length ? page.fmt(page.t("agora.working"), page.busy.join(", "))
              : page.t("agora.noAsk")
          color: page.ink
          opacity: page.ask || page.busy.length ? 1 : 0.78
          font.family: page.uiFont
          font.pixelSize: Style.font.body
          font.weight: page.ask ? Font.DemiBold : Font.Normal
        }
        Text {
          visible: !!page.ask
          width: parent.width
          // A word joiner after each "/" keeps the folder whole on its line.
          wrapMode: Text.WordWrap
          maximumLineCount: 2
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.ask ? page.fmt(page.ask.run ? page.t("agora.wantsRun") : page.t("agora.wantsUse"), page.ask.what)
                           + (page.ask.where ? " " + page.fmt(page.t("agora.inFolder"), page.ask.where.replace(/\//g, "/\u2060")) : "") : ""
          color: page.ink
          opacity: T.secondary
          font.family: Style.font.family
          font.pixelSize: Style.font.bodySmall
        }
      }
      Button {
        focusable: true
        fontFamily: page.uiFont
        id: see
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        text: page.ask ? page.t("agora.seeAsk") : page.t("agora.seeBots")
        bordered: true
        onClicked: page.go("bots")
      }
    }
  }

  // --- LocalSend: visible as what, the last receive, and sending
  Box {
    font: page.uiFont
    Item {
      width: parent.width
      height: Style.space(32)
      MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.go("localsend") }
      Icon {
        id: lsIcon
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        name: "send"
        color: page.ink
        size: Style.space(16)
      }
      Text {
        id: lsName
        anchors.left: lsIcon.right
        anchors.leftMargin: Style.space(12)
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.lsRunning ? page.t("page.localsend") : page.t("localsend.closedShort")
        color: page.ink
        font.family: page.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
      Text {
        visible: page.lsRunning && page.ls.alias !== ""
        anchors.left: lsName.right
        anchors.leftMargin: Style.space(6)
        anchors.right: lsLastText.visible ? lsLastText.left : lsAction.left
        anchors.rightMargin: Style.space(12)
        anchors.baseline: lsName.baseline
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: "· " + page.fmt(page.t("localsend.visibleAs"), page.ls.alias)
        color: page.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
      Text {
        id: lsLastText
        visible: page.lsRunning && text !== ""
        anchors.right: lsAction.left
        anchors.rightMargin: Style.space(12)
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.lsLast
        color: page.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
      Button {
        focusable: true
        fontFamily: page.uiFont
        id: lsAction
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        text: page.lsRunning ? page.t("localsend.sendFile") : page.t("localsend.openShort")
        bordered: true
        // The share menu and LocalSend open their own windows; the island steps aside.
        onClicked: {
          page.run(page.lsRunning ? ["omarchy", "share", "file"] : ["uwsm-app", "--", "localsend"])
          if (page.island) page.island.close()
        }
      }
    }
  }
}
