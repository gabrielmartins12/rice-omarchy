import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Bluetooth
import Quickshell.Networking
import Quickshell.Services.Mpris
import Quickshell.Services.Pipewire
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
import "Pages.js" as Pages
import "Live.js" as Live
import "Tokens.js" as T

// The dynamic island: a dark pill in the middle of the bar with the time and
// what is playing; a click opens the panel: a rail on the left and one full
// page per function on the right. The pill also has moments (a request, a
// recording, LocalSend, volume, a download), one at a time, and the island
// owns what the pages share: weather, world clocks and the update check.
Panel {
  id: root
  moduleName: "rice.island"
  ipcTarget: "rice.island"
  manageIpc: false

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  property string page: Pages.pages()[0]
  // The "+" form on the Bots page; any other page closes it.
  property bool botForm: false
  // The bot the form is changing; null for a new one.
  property var botEdit: null
  onPageChanged: {
    if (page !== "bots") botForm = false
    // The Agentes page lends the keyboard to Omarchy's panel; take it back.
    keys.forceActiveFocus()
    confirmBox.opened = false
    confirmAction = null
    if (opened) readRail()
  }
  // When the Avisos page was last looked at: the rail counts what came after.
  property real avisosSeen: Date.now()
  // Shared with every page: island.weather, island.clocks, island.update.
  Weather { id: weatherService; strings: strings }
  Clocks { id: clockService; strings: strings; nowMs: root.now.getTime() }
  readonly property var weather: weatherService
  readonly property var clocks: clockService.list
  property var update: ({ available: false, version: "" })
  Process {
    id: updateCheck
    // One island per screen: flock keeps two checks from fighting over checkupdates' database.
    command: ["flock", "-w", "300", (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/rice-island-update.lock", "omarchy-update-available"]
    stdout: StdioCollector { id: updateOut }
    onExited: function(code) { if (code === 0 || code === 1) root.update = Pages.parseUpdate(updateOut.text, code) }
  }
  // At start and every 6 h, as Omarchy's own bar widget did.
  Timer { interval: 6 * 3600 * 1000; repeat: true; running: true; triggeredOnStart: true; onTriggered: if (!updateCheck.running) updateCheck.running = true }

  // Read when the panel opens (and on each page), for the rail.
  property string profile: ""
  property bool localsendOn: false
  // VPNs on, for the rail: asked again on every NetworkManager change (nmcli monitor) and every
  // 30 s, since Tailscale is not NetworkManager's.
  property var vpnOn: []
  Process {
    running: true
    command: ["nmcli", "monitor"]
    stdout: SplitParser { onRead: vpnSoon.restart() }
  }
  Timer { id: vpnSoon; interval: 400; onTriggered: vpnState.running = true }
  Timer { interval: 30000; repeat: true; running: true; triggeredOnStart: true; onTriggered: vpnState.running = true }
  Process {
    id: vpnState
    command: [Quickshell.env("HOME") + "/.config/omarchy/rice/bin/rice-vpn", "estado"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: { try { root.vpnOn = JSON.parse(text).ligadas || [] } catch (e) {} }
    }
  }
  function readRail() {
    if (!profileRead.running) profileRead.running = true
    if (!localsendCheck.running) localsendCheck.running = true
  }
  Process {
    id: profileRead
    command: ["omarchy-powerprofiles-list", "--active-state"]
    stdout: StdioCollector { onStreamFinished: root.profile = (Pages.parseProfiles(text).filter(function(p) { return p.active })[0] || {}).name || "" }
  }
  Process {
    id: localsendCheck
    command: ["pgrep", "-x", "localsend"]
    onExited: function(code) { root.localsendOn = code === 0 }
  }
  // What the rail shows at the right of each item, from what the shell already
  // knows; only the power profile and LocalSend (above) are read, when the panel opens.
  property var notices: []
  FileView {
    path: Quickshell.env("HOME") + "/.local/state/omarchy/notifications/history.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: { try { var l = JSON.parse(text()); root.notices = Array.isArray(l) ? l : [] } catch (e) { root.notices = [] } }
    onLoadFailed: root.notices = []
  }
  PwObjectTracker { objects: [Pipewire.defaultAudioSink].filter(Boolean) }
  readonly property var railState: {
    var a = agents, bots = a && a.bots ? a.bots : {}, waiting = 0, working = 0
    Object.keys(bots).forEach(function(id) {
      var st = bots[id].state
      if (st === "waiting" || st === "blocked") waiting++
      else if (st === "thinking" || st === "working" || st === "talking") working++
    })
    var ssid = "", devs = Networking.devices ? Networking.devices.values : []
    for (var i = 0; i < devs.length && !ssid; i++) {
      if (!devs[i] || devs[i].type !== DeviceType.Wifi) continue
      var nets = devs[i].networks ? devs[i].networks.values : []
      for (var j = 0; j < nets.length; j++) if (nets[j] && nets[j].connected) { ssid = String(nets[j].name); break }
    }
    var ad = Bluetooth.defaultAdapter, btName = "", bt = Bluetooth.devices ? Bluetooth.devices.values : []
    for (var k = 0; k < bt.length; k++) if (bt[k] && bt[k].connected) { btName = String(bt[k].name || bt[k].deviceName || ""); break }
    var sink = Pipewire.defaultAudioSink
    return {
      botsWaiting: Math.max(waiting, a && a.queue ? a.queue.length : 0), botsWorking: working,
      usagePeak: a && a.usage ? Model.usagePeak(Model.usageView(a.usage, a.team || [], 0)) : null,
      playing: !!player && player.isPlaying,
      wifiOn: Networking.wifiEnabled, ssid: ssid,
      btOn: !!ad && ad.enabled, btName: btName,
      volume: sink && sink.audio ? sink.audio.volume : 0, muted: !!(sink && sink.audio && sink.audio.muted),
      screens: Hyprland.monitors ? Hyprland.monitors.values.length : 1,
      unread: Pages.historyView(notices, 0, avisosSeen).unread,
      agentsActive: sessions.filter(function(s) { return s.status !== "idle" && s.status !== "done" }).length,
      profile: profile, temp: weatherService.shown.temp,
      localsend: localsendOn, update: update, vpnOn: vpnOn
    }
  }
  property date now: new Date()
  readonly property var agents: bar && bar.shell ? bar.shell.serviceFor("rice.island") : null
  readonly property var sessions: agents ? agents.sessions : []
  readonly property var request: agents && agents.queue.length ? agents.queue[0] : null
  // The card shows on the island of the screen in focus, never on two at once.
  readonly property bool cardHere: !!request && root.target() === root
  onCardHereChanged: if (cardHere) { root.close(); dim.measure(); cardBody.shownSince = Date.now() }
  readonly property var player: Model.pickPlayer(Mpris.players ? Mpris.players.values : [])
  readonly property int barSize: bar ? bar.barSize : 30
  readonly property color islandColor: rice("island", Commons.Color.background)
  readonly property color ink: Commons.Color.foreground
  readonly property string uiFont: rice("ui-font", Style.font.family)

  function rice(key, fallback) { return Commons.Color.pick("rice." + key, fallback) }
  function show(which) { root.page = Pages.ipcPage(which); root.open() }
  // The file picker is a window: this island stepped aside for it and comes back when it answers.
  property bool backAfterPick: false
  Connections {
    target: root.agents
    function onPicked() { if (root.backAfterPick) { root.backAfterPick = false; root.show("bots") } }
  }
  // One confirmation for every page: "Esquecer", "Reiniciar", "Desligar"...
  property var confirmAction: null
  function confirm(message, confirmText, action) {
    confirmBox.message = message
    confirmBox.confirmText = confirmText
    confirmBox.selectedIndex = 0
    root.confirmAction = action
    confirmBox.opened = true
  }
  onOpenedChanged: {
    if (opened) readRail()
    else { confirmBox.opened = false; root.confirmAction = null }
  }

  Timer {
    interval: 1000 * (60 - new Date().getSeconds())
    running: true
    repeat: true
    onTriggered: { root.now = new Date(); interval = 1000 * (60 - root.now.getSeconds()) }  // re-aimed each minute: a suspend shifts it
  }

  readonly property string screenName: pill.QsWindow.window && pill.QsWindow.window.screen ? pill.QsWindow.window.screen.name : ""
  onScreenNameChanged: if (screenName) Model.register(screenName, root)
  Component.onDestruction: Model.unregister(screenName, root)

  function target() {
    var island = Model.islandFor(Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : "")
    return island || root
  }

  // ---- The pill's moments: one at a time, the most urgent first. Each ends on its own.
  readonly property string moment: Live.pickMoment({
    request: !!request, recording: recording, localsend: !!localsendWindow && !localsendDismissed,
    volume: volumeShown && !!sinkAudio, download: !!download
  })
  readonly property string runtimeDir: Quickshell.env("XDG_RUNTIME_DIR") || ""

  // A screen recording by Omarchy: its pid file comes and goes; --status says if it really runs.
  property bool recording: false
  property real recordingSince: 0
  property real recordingNow: Date.now()
  property bool recordingQueued: false
  function checkRecording() {
    if (recordingCheck.running) recordingQueued = true
    else recordingCheck.running = true
  }
  Process {
    running: root.runtimeDir !== ""
    command: ["inotifywait", "-m", "-q", "-e", "create", "-e", "delete", "-e", "moved_to", "--format", "%f",
              "--include", "omarchy-screenrecord-pid$", root.runtimeDir]
    stdout: SplitParser { onRead: root.checkRecording() }
  }
  Process {
    id: recordingCheck
    running: root.runtimeDir !== ""
    command: ["sh", "-c", "omarchy-capture-screenrecording --status && stat -c %Y \"$1\"", "sh", root.runtimeDir + "/omarchy-screenrecord-pid"]
    stdout: StdioCollector { id: recordingOut }
    onExited: function(code) {
      var since = parseInt(recordingOut.text, 10)
      root.recording = code === 0
      root.recordingSince = since > 0 ? since * 1000 : Date.now()
      root.recordingNow = Date.now()
      if (root.recordingQueued) { root.recordingQueued = false; Qt.callLater(root.checkRecording) }
    }
  }
  Timer { interval: 1000; repeat: true; running: root.recording; onTriggered: root.recordingNow = Date.now() }

  // LocalSend has no API for an incoming transfer; when it asks for attention its
  // window turns urgent, and that is what the pill shows. Gone when it is focused, or after a minute.
  readonly property var localsendWindow: {
    var list = Hyprland.toplevels ? Hyprland.toplevels.values : []
    for (var i = 0; i < list.length; i++) {
      var w = list[i], id = w && w.wayland ? w.wayland.appId : (w && w.lastIpcObject ? w.lastIpcObject["class"] : "")
      if (w && w.urgent && /localsend/i.test(String(id || ""))) return w
    }
    return null
  }
  property bool localsendDismissed: false
  onLocalsendWindowChanged: { localsendDismissed = false; if (localsendWindow) localsendTimer.restart() }
  Timer { id: localsendTimer; interval: 60 * 1000; onTriggered: root.localsendDismissed = true }
  function openLocalSend() {
    var w = root.localsendWindow
    root.localsendDismissed = true
    if (w && w.wayland) w.wayland.activate()
    else Quickshell.execDetached(["uwsm-app", "--", "localsend"])
  }

  // Volume: while it moves, the pill is the bar. A new sink settling is not a move.
  readonly property var sinkAudio: Pipewire.defaultAudioSink && Pipewire.defaultAudioSink.ready ? Pipewire.defaultAudioSink.audio : null
  property real sinkSince: 0
  onSinkAudioChanged: sinkSince = Date.now()
  property bool volumeShown: false
  function volumeMoved() {
    if (Date.now() - sinkSince < 1500) return
    volumeShown = true
    volumeTimer.restart()
  }
  Connections {
    target: root.sinkAudio
    function onVolumesChanged() { root.volumeMoved() }
    function onMutedChanged() { root.volumeMoved() }
  }
  Timer { id: volumeTimer; interval: 1500; onTriggered: root.volumeShown = false }

  // A finished download in ~/Downloads, for 4 s. Browsers write a partial file and
  // rename it; other apps write the file itself (a 0-byte placeholder is not a download).
  readonly property string downloadsDir: Quickshell.env("HOME") + "/Downloads"
  property var download: null
  property string movedFrom: ""
  property real movedFromAt: 0
  Process {
    running: true
    command: ["inotifywait", "-m", "-q", "-e", "moved_to", "-e", "moved_from", "-e", "close_write", "--format", "%e|%f", root.downloadsDir]
    stdout: SplitParser { onRead: function(line) { root.downloadEvent(line) } }
  }
  function downloadEvent(line) {
    var e = Live.downloadEvent(line)
    if (!e) return
    if (e.kind === "from") { movedFrom = e.name; movedFromAt = Date.now(); return }
    if (Live.isPartial(e.name)) return
    if (e.kind === "write") { sizeCheck.createObject(root, { name: e.name }); return }
    showDownload(e.name, Live.isPartial(movedFrom) && Date.now() - movedFromAt < 2000)
  }
  function showDownload(name, fromBrowser) {
    if (download && download.name === name) return
    // The browser it came from, when that browser is the app in focus.
    var top = ToplevelManager.activeToplevel, entry = fromBrowser && top ? DesktopEntries.heuristicLookup(top.appId) : null
    var app = entry && entry.categories && Array.prototype.indexOf.call(entry.categories, "WebBrowser") >= 0 ? String(entry.name) : ""
    download = { name: name, app: app }
    downloadTimer.restart()
  }
  Timer { id: downloadTimer; interval: 4000; onTriggered: root.download = null }
  Component {
    id: sizeCheck
    Process {
      id: stat
      property string name: ""
      running: true
      command: ["stat", "-c", "%s", "--", root.downloadsDir + "/" + name]
      stdout: StdioCollector { onStreamFinished: if (parseInt(text, 10) > 0) root.showDownload(stat.name, false) }
      onExited: stat.destroy()
    }
  }

  // The waiting request's face and words: "Otavio quer rodar npm test".
  readonly property var requestBot: request && request.bot && agents
    ? agents.team.filter(function(b) { return b.id === request.bot })[0] || null : null
  readonly property string requestName: requestBot ? requestBot.name : request ? Model.agentLook(request.agent).name : ""
  readonly property string requestText: request
    ? Model.put(strings.t(Live.askKey(request.tool)), Model.brief(request.summary) || request.tool || "") : ""

  // Left click acts on the moment; right click always reaches the panel, so no moment traps it.
  function pillClicked(mouse) {
    if (mouse.button === Qt.MiddleButton) { if (root.player) root.player.togglePlaying(); return }
    if (mouse.button === Qt.LeftButton) switch (root.moment) {
    case "request": root.show("bots"); return
    case "recording": Quickshell.execDetached(["omarchy-capture-screenrecording", "--stop-recording"]); return
    case "localsend": root.openLocalSend(); return
    case "volume": root.show("som"); return
    case "download": root.download = null; Quickshell.execDetached(["xdg-open", root.downloadsDir]); return
    }
    if (root.opened) root.close()
    else root.show("agora")
  }

  IpcHandler {
    target: "rice.island"
    function toggle(): void { root.target().toggle() }
    function bots(): void { root.target().show("bots") }
    function newBot(): void { root.target().botEdit = null; root.target().botForm = true; root.target().show("bots") }
    function agents(): void { root.target().show("agents") }
    function media(): void { root.target().show("media") }
    function settings(): void { root.target().show("settings") }
    function page(name: string): void { root.target().show(name) }
    function talk(): void { var t = root.target(); t.agents.talkArmed = true; t.show("bots") }
    function talkSend(): void { root.target().agents.talkSend() }
  }

  implicitWidth: pill.width + Style.space(8)
  implicitHeight: barSize

  Rectangle {
    id: pill
    anchors.centerIn: parent
    height: root.barSize - Style.space(6)
    width: content.width + Style.space(24)
    radius: height / 2
    color: root.islandColor
    border.width: 1
    border.color: Commons.Util.alpha(root.ink, 0.25)
    Behavior on width { NumberAnimation { duration: Style.duration(180); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }

    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
      onClicked: function(mouse) { root.pillClicked(mouse) }
    }
    HoverHandler { id: pillHover }

    Loader {
      id: content
      anchors.centerIn: parent
      sourceComponent: ({ request: requestMoment, recording: recordingMoment, localsend: localsendMoment,
                          volume: volumeMoment, download: downloadMoment })[root.moment] || quietMoment
      onLoaded: fadeIn.restart()
      NumberAnimation { id: fadeIn; target: content.item; property: "opacity"; from: 0; to: 1; duration: Style.duration(160) }
    }
  }

  // Quiet: the time, a sign when media plays, and who is at work.
  Component {
    id: quietMoment
    Row {
      spacing: Style.space(8)

      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: root.now.toLocaleString(Qt.locale(Commons.I18n.formatLocale), "HH:mm")
        color: root.ink
        font.family: root.bar ? root.bar.fontFamily : Style.font.family
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
        font.features: { "tnum": 1 }
      }

      // Media without opening the island: a record with the cover turns and
      // the bars dance while it plays; a new track shows its title for a moment.
      Row {
        id: media
        readonly property bool playing: !!root.player && root.player.isPlaying
        visible: !!root.player && (playing || root.mediaOpen)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(8)

        Vinyl {
          anchors.verticalCenter: parent.verticalCenter
          size: Math.round(pill.height * 0.8)
          art: root.player && root.player.trackArtUrl ? root.player.trackArtUrl : ""
          spinning: media.playing
        }

        Text {
          visible: root.trackShown
          anchors.verticalCenter: parent.verticalCenter
          width: Math.min(implicitWidth, Style.space(160))
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: root.player ? (root.player.trackTitle || root.player.identity || "") : ""
          color: root.ink
          opacity: T.secondary
          font.family: root.uiFont
          font.pixelSize: Style.font.body
          font.weight: Font.DemiBold
        }

        // only while it plays: four still dots would read as "loading"
        Row {
          visible: media.playing
          anchors.verticalCenter: parent.verticalCenter
          height: 12
          spacing: 2
          Repeater {
            model: [520, 380, 640, 450]
            Rectangle {
              id: beat
              required property int modelData
              anchors.verticalCenter: parent.verticalCenter
              width: 2
              height: 3
              radius: 1
              color: root.ink
              SequentialAnimation on height {
                running: media.playing && Style.duration(100) !== 0
                loops: Animation.Infinite
                onStopped: beat.height = 3
                NumberAnimation { to: 12; duration: beat.modelData; easing.type: Easing.InOutSine }
                NumberAnimation { to: 3; duration: beat.modelData * 0.8; easing.type: Easing.InOutSine }
              }
            }
          }
        }
      }

      // Only created bots appear in the pill (no raw CLI agent session blobs).
      Repeater {
        // Keyed by id: a list of objects would rebuild every head on each event.
        readonly property string ids: root.agents ? root.agents.team.filter(function(b) {
          var st = root.agents.bots[b.id]
          return st && st.state !== "idle"
        }).map(function(b) { return b.id }).join(",") : ""
        model: ids ? ids.split(",") : []

        BotFace {
          required property string modelData
          readonly property var found: root.agents.team.filter(function(b) { return b.id === modelData })[0]
          onFoundChanged: if (found) bot = found
          Component.onCompleted: if (found) bot = found
          anchors.verticalCenter: parent.verticalCenter
          state: root.agents.bots[modelData] ? root.agents.bots[modelData].state : "idle"
          size: Math.round(pill.height * 0.72)
        }
      }
    }
  }

  // Waiting: the face with the accent ring, then "Otavio quer rodar npm test".
  Component {
    id: requestMoment
    Row {
      spacing: Style.space(8)
      Item {
        anchors.verticalCenter: parent.verticalCenter
        width: Math.round(pill.height * 0.8)
        height: width
        BotFace {
          visible: !!root.requestBot
          anchors.centerIn: parent
          bot: root.requestBot || ({})
          state: "waiting"
          size: Math.round(pill.height * 0.62)
        }
        Avatar {
          visible: !root.requestBot
          anchors.centerIn: parent
          session: ({ agent: root.request ? root.request.agent : "", status: "waiting" })
          size: Math.round(pill.height * 0.58)
          ink: root.islandColor
        }
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: root.requestName
        color: root.ink
        font.family: root.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(implicitWidth, Style.space(300))
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: root.requestText
        color: root.ink
        opacity: T.secondary
        font.family: root.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
    }
  }

  // Recording: "● 00:42 gravando a tela"; a click stops it.
  Component {
    id: recordingMoment
    Row {
      spacing: Style.space(8)
      Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: Style.space(8)
        height: width
        radius: width / 2
        color: Commons.Color.urgent
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: Live.elapsed((root.recordingNow - root.recordingSince) / 1000)
        color: root.ink
        font.family: Style.font.family
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
        font.features: { "tnum": 1 }
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: strings.t("pill.recording")
        color: root.ink
        opacity: T.secondary
        font.family: root.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
    }
  }

  // LocalSend asks for attention; a click brings its window, where the request is answered.
  Component {
    id: localsendMoment
    Row {
      spacing: Style.space(8)
      Icon {
        anchors.verticalCenter: parent.verticalCenter
        name: "send"
        size: 14
        color: root.ink
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: strings.t("pill.localsend")
        color: root.ink
        font.family: root.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
      Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: openLabel.implicitWidth + Style.space(16)
        height: pill.height - Style.space(6)
        radius: Math.min(Style.cornerRadius, height / 2)
        color: Commons.Color.accent
        Text {
          id: openLabel
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: strings.t("pill.open")
          color: root.islandColor
          font.family: root.uiFont
          font.pixelSize: Style.font.bodySmall
          font.weight: Font.DemiBold
        }
      }
    }
  }

  // Volume: the pill becomes the bar while it moves.
  Component {
    id: volumeMoment
    Row {
      spacing: Style.space(8)
      readonly property real level: root.sinkAudio ? root.sinkAudio.volume : 0
      readonly property bool muted: !!root.sinkAudio && root.sinkAudio.muted
      Icon {
        anchors.verticalCenter: parent.verticalCenter
        name: parent.muted ? "mute" : "vol"
        size: 14
        color: root.ink
      }
      Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: Style.space(110)
        height: Style.space(6)
        radius: height / 2
        color: Commons.Util.alpha(root.ink, T.track)
        Rectangle {
          width: parent.width * Math.max(0, Math.min(1, parent.parent.level))
          height: parent.height
          radius: height / 2
          color: parent.parent.muted ? Commons.Util.alpha(root.ink, 0.4) : root.ink
          Behavior on width { NumberAnimation { duration: Style.duration(120); easing.type: Easing.OutCubic } }
        }
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: Math.round(parent.level * 100)
        color: root.ink
        font.family: Style.font.family
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
        font.features: { "tnum": 1 }
      }
    }
  }

  // A download finished: "Firefox relatorio.pdf baixado", for 4 s.
  Component {
    id: downloadMoment
    Row {
      spacing: Style.space(8)
      Icon {
        anchors.verticalCenter: parent.verticalCenter
        name: "down2"
        size: 14
        color: root.ink
      }
      Text {
        visible: text !== ""
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: root.download ? root.download.app : ""
        color: root.ink
        font.family: root.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(implicitWidth, Style.space(280))
        elide: Text.ElideMiddle
        textFormat: Text.PlainText
        text: root.download ? Model.put(strings.t("pill.downloaded"), root.download.name) : ""
        color: root.ink
        opacity: T.secondary
        font.family: root.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
    }
  }

  // While an agent waits for an answer, the rest of the bar steps back.
  Item {
    id: dim
    parent: pill.QsWindow.window ? pill.QsWindow.window.contentItem : root
    anchors.fill: parent
    z: 1000
    opacity: root.cardHere ? 1 : 0
    visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: Style.duration(160); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }
    property real edgeLeft: 0
    property real edgeRight: 0
    property real edgeTop: 0
    function measure() {
      dim.edgeTop = root.mapToItem(dim.parent, 0, 0).y
      var p = pill.mapToItem(dim.parent, 0, 0)
      dim.edgeLeft = p.x - Style.space(4)
      dim.edgeRight = p.x + pill.width + Style.space(4)
    }
    Rectangle { x: 0; y: dim.edgeTop; width: Math.max(0, dim.edgeLeft); height: root.height; color: Commons.Util.alpha(root.islandColor, 0.62) }
    Rectangle { x: dim.edgeRight; y: dim.edgeTop; width: Math.max(0, parent.width - dim.edgeRight); height: root.height; color: Commons.Util.alpha(root.islandColor, 0.62) }
  }

  // No keyboard grab: a card that opens on its own must not take the keys of
  // whatever the user is typing into. It is answered with the pointer.
  QtObject { id: cardOwner; function close() {} }
  PopupCard {
    id: card
    anchorItem: pill
    bar: root.bar
    owner: cardOwner
    triggerMode: "hover"
    centerOnBar: true
    open: root.cardHere
    contentWidth: card.fittedContentWidth(Style.space(420))
    contentHeight: card.fittedContentHeight(cardBody.implicitHeight)

    PermissionCard {
      id: cardBody
      width: parent.width
      request: root.request || ({})
      count: root.agents ? root.agents.queue.length : 0
      strings: strings
      ink: root.islandColor
      onAnswered: function(requestId, decision) { root.agents.answer(requestId, decision) }
    }
  }

  // Media under the pointer: a card drops from the pill with the controls.
  // A short wait both ways, so crossing the bar opens nothing and the pointer
  // can travel from the pill to the card.
  // A new track says its name on the pill for three seconds, then steps back.
  readonly property string trackTitle: root.player ? (root.player.trackTitle || "") : ""
  property bool trackShown: false
  onTrackTitleChanged: if (trackTitle && root.player.isPlaying) { trackShown = true; trackWait.restart() }
  Timer { id: trackWait; interval: 3000; onTriggered: root.trackShown = false }
  property bool mediaOpen: false
  readonly property bool mediaWanted: (pillHover.hovered || mediaCard.containsMouse) && !!root.player
    && !root.opened && !root.cardHere && root.moment === "quiet"
  onMediaWantedChanged: mediaWait.restart()
  Timer { id: mediaWait; interval: 280; onTriggered: root.mediaOpen = root.mediaWanted }
  QtObject { id: mediaOwner; function close() { root.mediaOpen = false } }
  PopupCard {
    id: mediaCard
    anchorItem: pill
    bar: root.bar
    owner: mediaOwner
    triggerMode: "hover"
    centerOnBar: true
    open: root.mediaOpen
    contentWidth: mediaCard.fittedContentWidth(Style.space(340))
    contentHeight: mediaCard.fittedContentHeight(mediaBody.implicitHeight)

    MediaCard {
      id: mediaBody
      width: parent.width
      player: root.player
      active: root.mediaOpen
      strings: strings
      ink: root.ink
      uiFont: root.uiFont
      onOpenPage: { root.mediaOpen = false; root.show("media") }
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: pill
    owner: root
    bar: root.bar
    open: root.opened
    centerOnBar: true
    focusTarget: keys
    contentWidth: panel.fittedContentWidth(Style.space(900))
    contentHeight: panel.fittedContentHeight(Style.space(600), Style.space(600))

    PanelKeyCatcher {
      id: keys
      anchors.fill: parent
      function swap() { confirmBox.selectedIndex = confirmBox.selectedIndex === 0 ? 1 : 0 }
      // Up and Down walk the controls of the page; Esc gives the keys back to the panel, then closes it.
      function inPage(item) { for (var p = item; p; p = p.parent) if (p === pageArea) return true; return false }
      function walk(dy) {
        var from = keys.Window.activeFocusItem
        var next = (inPage(from) ? from : pageLoader.item).nextItemInFocusChain(dy > 0)
        if (!next || !inPage(next)) return
        next.forceActiveFocus()
        var y = next.mapToItem(pageArea.contentItem, 0, 0).y
        if (y < pageArea.contentY) pageArea.contentY = Math.max(0, y - Style.space(12))
        else if (y + next.height > pageArea.contentY + pageArea.height)
          pageArea.contentY = Math.min(Math.max(0, pageArea.contentHeight - pageArea.height), y + next.height + Style.space(12) - pageArea.height)
      }
      onCloseRequested: confirmBox.opened ? confirmBox.canceled() : inPage(keys.Window.activeFocusItem) ? keys.forceActiveFocus() : root.close()
      onTabRequested: function(direction) { if (confirmBox.opened) swap(); else root.page = Pages.nextPage(root.page, direction) }
      onMoveRequested: function(dx, dy) { if (confirmBox.opened) { if (dx) swap() } else if (dy && pageLoader.item) walk(dy) }
      onReturnRequested: if (confirmBox.opened) { if (confirmBox.selectedIndex === 0) confirmBox.canceled(); else confirmBox.confirmed() }

      Rail {
        id: rail
        width: Style.space(210)
        height: parent.height
        island: root
        strings: strings
        current: root.page
        values: root.railState
        onPicked: function(id) { root.page = id }
      }

      Flickable {
        id: pageArea
        anchors.left: rail.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.leftMargin: Style.space(22)
        clip: true
        contentHeight: pageLoader.height + Style.space(8)
        boundsBehavior: Flickable.StopAtBounds

        Loader {
          id: pageLoader
          width: pageArea.width
          source: Pages.FILES[root.page] || ""
          onLoaded: { item.island = root; item.strings = strings; pageArea.contentY = 0; keys.forceActiveFocus() }
        }
      }

      // Where the page is, when it is longer than the panel.
      Rectangle {
        visible: pageArea.contentHeight > pageArea.height
        anchors.right: parent.right
        anchors.rightMargin: -Style.space(8)
        width: 3
        radius: 1.5
        y: pageArea.visibleArea.yPosition * pageArea.height
        height: pageArea.visibleArea.heightRatio * pageArea.height
        color: Commons.Util.alpha(root.ink, 0.35)
      }

      ConfirmDialog {
        id: confirmBox
        anchors.fill: parent
        z: 10
        background: root.islandColor
        fontFamily: root.uiFont
        cancelText: strings.t("common.cancel")
        onCanceled: { opened = false; root.confirmAction = null }
        onConfirmed: {
          opened = false
          var action = root.confirmAction
          root.confirmAction = null
          if (action) action()
        }
      }
    }
  }
}
