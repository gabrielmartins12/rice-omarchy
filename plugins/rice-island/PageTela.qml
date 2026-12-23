import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages
import "TelaModel.js" as Tela
import "Sunset.js" as Sunset
import "Tokens.js" as T

// Screens: where they sit (drag them on the map), and for the one picked its
// mode, scale, rotation and brightness; then night light. Screen changes are
// staged and sent in one rice-screen call by "Aplicar"; rice-screen writes
// live, saves in Omarchy's own monitor record, and undoes itself if Hyprland refuses.
// A change can leave a screen dark, so it reverts by itself unless kept.
Page {
  id: page
  readonly property string screenTool: Quickshell.env("HOME") + "/.config/omarchy/rice/bin/rice-screen"
  readonly property string sunsetPath: Quickshell.env("RICE_SUNSET_FILE") || Quickshell.env("HOME") + "/.config/hypr/hyprsunset.conf"

  property var screens: []
  property string picked: ""
  readonly property var screen: {
    for (var i = 0; i < screens.length; i++) if (screens[i].name === picked) return screens[i]
    return screens.length ? screens[0] : null
  }
  // What the picked screen will become on "Aplicar": { name, mode?, scale?, rotation?, x?, y? }.
  property var staged: ({})
  readonly property var view: screen ? Tela.effective(screen, staged) : null
  readonly property var pending: Tela.changeArgs(screen, staged)
  readonly property var rects: Tela.arrange(screens, staged)
  property int brightness: -1
  property bool busy: false
  property string error: ""
  onErrorChanged: if (error) reveal()
  // After "Aplicar": { name, undo, left } until "Manter"; undone when left runs out.
  property var keep: null
  // An undo asked for while the change itself still runs; it runs right after.
  property var queued: null
  property bool reverting: false
  Component.onDestruction: {
    var undo = keep ? keep.undo : queued
    if (undo) Quickshell.execDetached([screenTool].concat(undo))
  }
  property var night: ({ enabled: false, temperature: 6500 })
  property var schedule: null
  readonly property int warmth: night.enabled && night.temperature ? night.temperature : (schedule ? schedule.temperature : 4000)

  function reload() { monitors.running = true }
  function run(args, back) {
    reverting = back
    busy = true
    error = ""
    apply.command = [screenTool].concat(args)
    apply.running = true
  }
  function pick(name) {
    if (name === picked) return
    picked = name
    staged = ({})
  }
  function stage(change) {
    if (!screen || keep) return
    var next = { name: screen.name }
    if (staged.name === screen.name) for (var k in staged) next[k] = staged[k]
    for (var c in change) next[c] = change[c]
    staged = next
  }
  function applyStaged() {
    var args = pending
    if (!args || busy || keep) return
    keep = { name: screen.name, undo: args.undo, left: 15 }
    staged = ({})
    run(args.apply, false)
  }
  function undoChange() {
    var k = keep
    keep = null
    if (!k) return
    picked = k.name
    if (apply.running) queued = k.undo
    else run(k.undo, true)
  }

  Process {
    id: monitors
    command: ["hyprctl", "monitors", "-j"]
    stdout: StdioCollector {
      onStreamFinished: {
        try { page.screens = Pages.monitorsView(JSON.parse(text)) } catch (e) { return }
        if (!page.picked) {
          var focused = page.screens.filter(function(s) { return s.focused })[0]
          page.picked = focused ? focused.name : (page.screens.length ? page.screens[0].name : "")
        }
      }
    }
  }
  Process {
    id: apply
    onExited: function(code) {
      if (page.queued) {
        var undo = page.queued
        page.queued = null
        Qt.callLater(function() { page.run(undo, true) })
        return
      }
      page.busy = false
      if (code !== 0) { page.error = page.t(page.reverting ? "tela.revertFailed" : "tela.failed"); page.keep = null }
      page.reverting = false
      page.reload()
    }
  }
  Process {
    id: readLight
    command: ["omarchy-brightness-display", "--monitor", page.picked]
    stdout: StdioCollector { onStreamFinished: { var n = parseInt(text); page.brightness = isNaN(n) ? -1 : n } }
  }
  Process {
    id: readNight
    command: ["omarchy-shell", "nightlight", "status"]
    stdout: StdioCollector { onStreamFinished: { try { page.night = JSON.parse(text) } catch (e) {} } }
  }
  // Omarchy's night-light service caches the temperature; after a change made
  // outside it (hyprctl, a hyprsunset restart) it has to look again first.
  Process {
    id: refreshNight
    command: ["omarchy-shell", "-q", "nightlight", "refresh"]
    onExited: readNight.running = true
  }
  Timer { id: readNightLater; interval: 1500; onTriggered: refreshNight.running = true }
  onPickedChanged: if (picked) readLight.running = true
  onLiveChanged: if (live) { reload(); readNight.running = true }
  Component.onCompleted: { reload(); readNight.running = true }

  // The night-light schedule lives in hyprsunset.conf, which hyprsunset reads
  // only when it starts; a restart applies it, with the tint it wants right now.
  property bool restartSunset: false
  property bool sunsetFailed: false
  FileView {
    id: sunsetFile
    path: page.sunsetPath
    watchChanges: true
    printErrors: false
    onFileChanged: sunsetFile.reload()
    onLoaded: page.schedule = Sunset.parse(text())
    onLoadFailed: page.schedule = null
    onSaved: {
      page.sunsetFailed = false
      if (!page.restartSunset) return
      page.restartSunset = false
      Quickshell.execDetached(["omarchy-restart-hyprsunset"])
      readNightLater.restart()
    }
    onSaveFailed: page.sunsetFailed = true
  }
  function saveSchedule(sched, restart) {
    schedule = sched
    restartSunset = restart
    sunsetFile.setText(Sunset.render(sched))
  }
  function setTimes(start, end) {
    saveSchedule(start ? { start: start, end: end, temperature: warmth } : null, true)
  }
  // Only from the slider: tints the screen now and keeps the schedule's warmth.
  function setWarmth(k) {
    night = { enabled: true, temperature: k }
    Quickshell.execDetached(["hyprctl", "hyprsunset", "temperature", String(k)])
    readNightLater.restart()
    if (!schedule) return
    var now = new Date()
    // shortcut: outside the night window a restart would drop the tint just set, so the running hyprsunset keeps its old night warmth until it next starts (a schedule change or login).
    saveSchedule({ start: schedule.start, end: schedule.end, temperature: k },
                 Tela.inWindow(now.getHours() * 60 + now.getMinutes(), schedule.start, schedule.end))
  }

  // DDC is slow: send the last value once the slider rests.
  property int wantedLight: -1
  Timer {
    id: lightLater
    interval: 180
    onTriggered: Quickshell.execDetached(["omarchy-brightness-display", "--no-osd", "--monitor", page.picked, page.wantedLight + "%"])
  }
  Timer {
    interval: 1000
    repeat: true
    running: !!page.keep && !page.busy
    onTriggered: {
      if (!page.keep) return
      if (page.keep.left <= 1) { page.undoChange(); return }
      page.keep = { name: page.keep.name, undo: page.keep.undo, left: page.keep.left - 1 }
    }
  }

  // "Desfazer" drops what is staged and "Aplicar" sends it; once applied the
  // same two places ask whether to keep it.
  PageHeader {
    title: page.t("page.tela")
    font: page.uiFont
    Text {
      visible: !!page.keep
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: page.keep ? page.t("tela.keepAsk").replace("%1", page.keep.left) : ""
      color: page.ink
      font.family: page.uiFont
      font.pixelSize: Style.font.body
      font.features: { "tnum": 1 }
    }
    Button {
      focusable: true
      fontFamily: page.uiFont
      anchors.verticalCenter: parent.verticalCenter
      text: page.t("tela.undo")
      bordered: true
      enabled: !!page.keep || (!!page.pending && !page.busy)
      opacity: enabled ? 1 : T.disabled
      onClicked: if (page.keep) page.undoChange(); else page.staged = ({})
    }
    AccentButton {
      anchors.verticalCenter: parent.verticalCenter
      text: page.t(page.keep ? "tela.keep" : "tela.apply")
      font: page.uiFont
      enabled: !!page.keep || (!!page.pending && !page.busy)
      onClicked: if (page.keep) page.keep = null; else page.applyStaged()
    }
  }

  // What went wrong, where it is seen: under the title, and the page comes back up to it.
  Note {
    visible: page.error !== ""
    error: true
    text: page.error
  }

  // The screens as they will sit, to scale. Click one to pick it; drag it and
  // it lands against the nearest side of another.
  Box {
    font: page.uiFont
    Item {
      id: map
      width: parent.width
      height: Style.space(150)
      clip: true
      readonly property real headroom: Style.space(22)
      // Where the dragged screen will land, drawn as an outline: { name, x, y, w, h } or null.
      // While it is set the map makes room for it, so the outline is always seen whole.
      property var aim: null
      readonly property var box: Tela.fit(aim ? page.rects.filter(function(r) { return r.name !== map.aim.name }).concat([aim]) : page.rects,
                                          map.width, map.height - Style.space(4), map.headroom)
      Text {
        textFormat: Text.PlainText
        text: page.t("tela.drag")
        color: page.ink
        opacity: T.secondary
        font.family: page.uiFont
        font.pixelSize: Style.font.body
      }
      Rectangle {
        visible: !!map.aim
        x: map.aim ? map.box.ox + (map.aim.x - map.box.x) * map.box.f : 0
        y: map.aim ? map.box.oy + (map.aim.y - map.box.y) * map.box.f : 0
        width: map.aim ? map.aim.w * map.box.f : 0
        height: map.aim ? map.aim.h * map.box.f : 0
        radius: Style.cornerRadius
        color: Commons.Util.alpha(page.ink, T.surface)
        border.width: 1
        border.color: Commons.Util.alpha(page.ink, 0.5)
      }
      Repeater {
        model: page.rects
        Rectangle {
          id: shot
          z: drag ? 2 : 1
          required property var modelData
          readonly property bool here: !!page.screen && page.screen.name === modelData.name
          readonly property var row: page.screens.filter(function(s) { return s.name === shot.modelData.name })[0] || {}
          // While dragged: the pointer on the map and where it holds the screen (0 to 1 across).
          property var drag: null
          x: drag ? Math.max(0, Math.min(map.width - width, drag.x - drag.gx * width)) : map.box.ox + (modelData.x - map.box.x) * map.box.f
          y: drag ? Math.max(map.headroom, Math.min(map.height - height, drag.y - drag.gy * height)) : map.box.oy + (modelData.y - map.box.y) * map.box.f
          width: modelData.w * map.box.f
          height: modelData.h * map.box.f
          radius: Style.cornerRadius
          color: here ? Commons.Util.alpha(page.ink, T.current) : "transparent"
          border.width: here ? 2 : 1
          border.color: here ? page.ink : Commons.Util.alpha(page.ink, hand.containsMouse ? 0.7 : 0.4)
          Column {
            id: label
            anchors.centerIn: parent
            rotation: shot.height > shot.width ? 90 : 0
            spacing: Style.space(2)
            // The name only where it fits.
            readonly property real room: Math.max(shot.width, shot.height) - Style.space(6)
            visible: nameText.implicitWidth <= room
            Text {
              id: nameText
              anchors.horizontalCenter: parent.horizontalCenter
              textFormat: Text.PlainText
              text: shot.modelData.name
              color: page.ink
              font.family: page.uiFont
              font.pixelSize: Style.font.body
              font.weight: Font.DemiBold
            }
            Text {
              anchors.horizontalCenter: parent.horizontalCenter
              visible: !!shot.row.focused
              textFormat: Text.PlainText
              text: page.t("tela.focused")
              color: page.ink
              opacity: T.secondary
              font.family: page.uiFont
              font.pixelSize: Style.font.bodySmall
            }
          }
          MouseArea {
            id: hand
            anchors.fill: parent
            hoverEnabled: true
            readonly property bool movable: page.screens.length > 1 && !page.keep && !page.busy
            property point from
            property bool moved: false
            cursorShape: !movable ? Qt.PointingHandCursor : pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            // Against the others where they are now: a position keeps them there.
            function others() {
              var name = shot.modelData.name
              return page.screens.filter(function(s) { return s.name !== name })
                .map(function(s) { return { name: s.name, x: s.x, y: s.y, w: s.lw, h: s.lh } })
            }
            onPressed: function(mouse) { from = mapToItem(map, mouse.x, mouse.y); moved = false }
            // The map's fit when the drag began. The pointer is read in it throughout,
            // so the map making room never changes where the screen would land.
            property var start: null
            onPositionChanged: function(mouse) {
              var p = mapToItem(map, mouse.x, mouse.y), m = shot.modelData
              // Hover is on for the highlight: only a pressed pointer drags.
              if (!pressed || !movable || (!moved && Math.abs(p.x - from.x) + Math.abs(p.y - from.y) < Style.space(4))) return
              var b = moved ? start : map.box, w = m.w * b.f, h = m.h * b.f
              if (!moved) {
                start = b
                shot.drag = { x: from.x, y: from.y, gx: (from.x - (b.ox + (m.x - b.x) * b.f)) / w, gy: (from.y - (b.oy + (m.y - b.y) * b.f)) / h }
                moved = true
              }
              // It follows the pointer, kept inside the map; the outline shows where it lands.
              var g = shot.drag
              var px = Math.max(0, Math.min(map.width - w, p.x - g.gx * w))
              var py = Math.max(map.headroom, Math.min(map.height - h, p.y - g.gy * h))
              var land = Tela.snap({ x: b.x + (px - b.ox) / b.f, y: b.y + (py - b.oy) / b.f, w: m.w, h: m.h }, others(), Style.space(10) / b.f)
              shot.drag = { x: p.x, y: p.y, gx: g.gx, gy: g.gy }
              map.aim = land ? { name: m.name, x: land.x, y: land.y, w: m.w, h: m.h } : null
            }
            onReleased: {
              var a = map.aim
              shot.drag = null
              map.aim = null
              page.pick(shot.modelData.name)
              if (moved && a) page.stage({ x: a.x, y: a.y })
            }
            onCanceled: { shot.drag = null; map.aim = null }
          }
        }
      }
    }
  }

  // The picked screen.
  Box {
    visible: !!page.screen
    title: page.screen ? page.screen.name : ""
    // monitorsView keeps the maker's first word, which for ASUS is "ASUSTek".
    detail: page.screen ? page.screen.title.replace(/^ASUSTek\b/, "ASUS") : ""
    framed: false
    spacing: 0
    font: page.uiFont

    SettingRow {
      label: page.t("tela.mode")
      font: page.uiFont
      enabled: !page.keep
      opacity: enabled ? 1 : T.disabled
      Row {
        spacing: Style.space(12)
        Dropdown {
          id: res
          width: Style.space(132)
          showLabel: false
          fontFamily: page.uiFont
          value: page.view ? page.view.mode.split("@")[0] : ""
          options: page.screen ? Tela.resolutions(page.screen.modes) : []
          onChanged: function(value) {
            page.stage({ mode: Tela.modeFor(page.screen.modes, value, parseFloat(page.view.mode.split("@")[1])) })
            res.value = Qt.binding(function() { return page.view ? page.view.mode.split("@")[0] : "" })
          }
        }
        Text {
          anchors.verticalCenter: parent.verticalCenter
          leftPadding: Style.space(12)
          width: Style.space(72)
          textFormat: Text.PlainText
          text: page.t("tela.rate")
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
        }
        Dropdown {
          id: rate
          width: Style.space(104)
          showLabel: false
          fontFamily: page.uiFont
          value: page.view ? page.view.mode : ""
          options: page.screen && page.view ? Tela.rates(page.screen.modes, page.view.mode.split("@")[0]) : []
          onChanged: function(value) {
            page.stage({ mode: value })
            rate.value = Qt.binding(function() { return page.view ? page.view.mode : "" })
          }
        }
      }
    }
    SettingRow {
      divider: true
      label: page.t("tela.scale")
      font: page.uiFont
      enabled: !page.keep
      opacity: enabled ? 1 : T.disabled
      ButtonGroup {
        fontFamily: page.uiFont
        value: page.view ? String(page.view.scale) : "1"
        options: [{ value: "1", label: "1×" }, { value: "1.25", label: "1,25×" }, { value: "1.5", label: "1,5×" }, { value: "2", label: "2×" }]
        onChanged: function(value) { page.stage({ scale: value }) }
      }
    }
    SettingRow {
      divider: true
      label: page.t("tela.rotation")
      font: page.uiFont
      enabled: !page.keep
      opacity: enabled ? 1 : T.disabled
      ButtonGroup {
        fontFamily: page.uiFont
        value: page.view ? String(page.view.rotation) : "0"
        options: [{ value: "0", label: "0°" }, { value: "90", label: "90°" }, { value: "180", label: "180°" }, { value: "270", label: "270°" }]
        onChanged: function(value) { page.stage({ rotation: Number(value) }) }
      }
    }
    SettingRow {
      divider: true
      label: page.t("tela.brightness")
      font: page.uiFont
      Item {
        width: parent.width
        height: Style.space(32)
        Text {
          visible: page.brightness < 0
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: page.t("tela.noBrightness")
          color: page.ink
          opacity: T.secondary
          font.family: page.uiFont
          font.pixelSize: Style.font.bodySmall
        }
        Level {
          visible: page.brightness >= 0
          bar: page.island && page.island.bar ? page.island.bar : null
          value: Math.max(0, page.brightness) / 100
          text: page.brightness + "%"
          onMoved: function(v) { page.brightness = Math.round(v * 100); page.wantedLight = page.brightness; lightLater.restart() }
        }
      }
    }
  }

  Box {
    title: page.t("tela.night")
    framed: false
    spacing: 0
    font: page.uiFont
    actions: [
      Switch {
        checked: !!page.night.enabled
        onToggled: {
          var on = !page.night.enabled
          page.night = { enabled: on, temperature: page.night.temperature }
          Quickshell.execDetached(["omarchy-shell", "nightlight", on ? "enable" : "disable"])
          readNightLater.restart()
        }
      }
    ]
    Note {
      visible: page.sunsetFailed
      error: true
      bottomPadding: Style.space(6)
      text: page.t("tela.scheduleFailed")
    }
    SettingRow {
      label: page.t("tela.schedule")
      font: page.uiFont
      Row {
        spacing: Style.space(12)
        Dropdown {
          id: startTime
          width: page.schedule ? Style.space(84) : Style.space(140)
          showLabel: false
          fontFamily: page.uiFont
          value: page.schedule ? page.schedule.start : ""
          options: [{ value: "", label: page.t("tela.noSchedule") }].concat(Tela.times())
          onChanged: function(value) {
            page.setTimes(value, page.schedule ? page.schedule.end : "06:00")
            startTime.value = Qt.binding(function() { return page.schedule ? page.schedule.start : "" })
          }
        }
        Text {
          visible: !!page.schedule
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: page.t("tela.until")
          color: page.ink
          opacity: T.secondary
          font.family: page.uiFont
          font.pixelSize: Style.font.body
        }
        Dropdown {
          id: endTime
          visible: !!page.schedule
          width: Style.space(84)
          showLabel: false
          fontFamily: page.uiFont
          value: page.schedule ? page.schedule.end : ""
          options: Tela.times()
          onChanged: function(value) {
            page.setTimes(page.schedule.start, value)
            endTime.value = Qt.binding(function() { return page.schedule ? page.schedule.end : "" })
          }
        }
      }
    }
    SettingRow {
      divider: true
      label: page.t("tela.warmth")
      font: page.uiFont
      Level {
        bar: page.island && page.island.bar ? page.island.bar : null
        minimum: 2500
        maximum: 6000
        step: 100
        // Warmer to the right: the slider runs 6000 → 2500 K.
        value: 8500 - Math.max(2500, Math.min(6000, page.warmth))
        text: page.warmth + " K"
        onReleased: function(v) { page.setWarmth(Math.round((8500 - v) / 100) * 100) }
      }
    }
  }
}
