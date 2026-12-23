import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Bluetooth
import Quickshell.Services.Pipewire
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages
import "AudioKind.js" as AudioKind
import "Tokens.js" as T

// Sound: which output and input are in use, their levels, and each app's volume.
// Rows are plain data; the live Pipewire node is looked up by id when acted on,
// because a node can vanish while the page is open.
Page {
  id: page
  // The world's green (its traffic-light zoom), for the microphone meter.
  readonly property color green: island ? island.rice("zoom", "#8BBF7A") : "#8BBF7A"

  readonly property var nodes: Pipewire.nodes ? Pipewire.nodes.values : []
  readonly property var names: nodes.map(function(n) { return n ? String(n.name) : "" })
  readonly property var sink: Pipewire.defaultAudioSink
  readonly property var source: Pipewire.defaultAudioSource
  property var availability: ({})
  property string physicalName: ""

  readonly property var sinks: nodes.filter(function(n) {
    return n && n.isSink && !n.isStream && !AudioNodes.platformHides(n.name, page.names) && page.availability[n.name] !== "0"
  })
  readonly property var sources: nodes.filter(function(n) {
    return n && !n.isSink && !n.isStream && n.audio && n.name !== "quickshell"
  })
  readonly property var streams: nodes.filter(function(n) {
    return n && n.isStream && n.isSink && n.audio && String(n.name).indexOf("omarchy_speaker_tuning") !== 0
  })
  // Volume goes to the physical output when the default is a DSP in front of it.
  readonly property var volumeSink: {
    if (!sink || String(sink.name).indexOf("alsa_output.") === 0 || !physicalName) return sink
    for (var i = 0; i < nodes.length; i++) if (nodes[i] && nodes[i].name === physicalName) return nodes[i]
    return sink
  }
  readonly property bool allMuted: !!(sink && sink.audio && sink.audio.muted && (!source || !source.audio || source.audio.muted))
  readonly property var screens: Quickshell.screens.map(function(s) { return { name: s.name, model: s.model } })
  readonly property var btDevices: Bluetooth.devices ? Bluetooth.devices.values : []

  PwObjectTracker { objects: page.sinks.concat(page.sources, page.streams, [page.sink, page.source, page.volumeSink].filter(Boolean)) }
  PwNodePeakMonitor { id: meter; node: page.source; enabled: page.live && !!page.source }

  function nodeById(id) {
    for (var i = 0; i < nodes.length; i++) if (nodes[i] && nodes[i].id === id) return nodes[i]
    return null
  }
  function label(n) {
    var p = n.properties || {}
    return n.nickname || p["node.nick"] || p["device.profile.description"] || n.description || n.name
  }
  // What follows an output's name: its Bluetooth battery, or the screen it plays on.
  function detail(n, kind) {
    var p = n.properties || {}
    if (kind === "speaker") return AudioKind.screenFor(p, page.screens)
    var address = kind === "head" ? AudioKind.btAddress(p, n.name) : ""
    for (var i = 0; address && i < btDevices.length; i++) {
      var d = btDevices[i]
      if (d && String(d.address).toUpperCase() === address && d.batteryAvailable)
        return page.t("som.battery").replace("%1", Math.round(d.battery * 100))
    }
    return ""
  }
  function rows(list, current, input) {
    return list.map(function(n) {
      var kind = input ? "mic" : AudioKind.kind(n.properties, n.name)
      return { id: n.id, label: page.label(n), on: !!current && n.id === current.id, icon: kind, detail: input ? "" : page.detail(n, kind) }
    })
  }
  function useSink(id) {
    var n = nodeById(id)
    if (!n) return
    Pipewire.preferredDefaultAudioSink = n
    Quickshell.execDetached(["omarchy-audio-output-set-default", String(n.id), String(n.name)])
  }
  function useSource(id) {
    var n = nodeById(id)
    if (!n || !n.audio) return
    Pipewire.preferredDefaultAudioSource = n
    Quickshell.execDetached(["omarchy-audio-input-set-default", String(n.id), String(n.name)])
  }
  function setVolume(n, v) { if (n && n.audio) n.audio.volume = Math.max(0, Math.min(1, v)) }
  function muteAll() {
    var mute = !page.allMuted
    if (sink && sink.audio) sink.audio.muted = mute
    if (source && source.audio) source.audio.muted = mute
  }

  Process {
    running: true
    command: ["omarchy-audio-sink-availability"]
    stdout: StdioCollector { onStreamFinished: page.availability = Pages.parseKv(text) }
  }
  Process {
    id: physical
    command: ["omarchy-audio-output-sink"]
    stdout: StdioCollector { onStreamFinished: page.physicalName = text.trim() }
  }
  onSinkChanged: physical.running = true
  Component.onCompleted: physical.running = true

  PageHeader {
    title: page.t("page.som")
    font: page.uiFont
    IconButton {
      icon: page.allMuted ? "vol" : "mute"
      text: page.allMuted ? page.t("som.unmuteAll") : page.t("som.muteAll")
      onClicked: page.muteAll()
    }
  }

  Box {
    title: page.t("som.output")
    font: page.uiFont
    spacing: 0
    Repeater {
      model: page.rows(page.sinks, page.sink, false)
      Choice {
        required property var modelData
        required property int index
        divider: index > 0
        label: modelData.label
        detail: modelData.detail
        icon: modelData.icon
        on: modelData.on
        onChosen: page.useSink(modelData.id)
        Note {
          visible: parent.parent.on
          text: page.t("som.inUse")
        }
      }
    }
    SettingRow {
      divider: page.sinks.length > 0
      label: page.t("som.volume")
      font: page.uiFont
      Volume {
        node: page.volumeSink
        onMoved: function(v) { page.setVolume(page.volumeSink, v) }
      }
    }
  }

  Box {
    title: page.t("som.input")
    font: page.uiFont
    spacing: 0
    Repeater {
      model: page.rows(page.sources, page.source, true)
      Choice {
        required property var modelData
        required property int index
        divider: index > 0
        label: modelData.label
        icon: modelData.icon
        on: modelData.on
        onChosen: page.useSource(modelData.id)
        // The level meter, on the input in use only.
        Row {
          visible: parent.parent.on
          spacing: Style.space(2)
          Repeater {
            model: 10
            Rectangle {
              required property int index
              width: Style.space(6)
              height: Style.space(10)
              radius: 1
              color: meter.peak * 10 > index ? page.green : Commons.Util.alpha(page.ink, T.hairline)
            }
          }
        }
      }
    }
    SettingRow {
      divider: page.sources.length > 0
      label: page.t("som.gain")
      font: page.uiFont
      Volume {
        node: page.source
        onMoved: function(v) { page.setVolume(page.source, v) }
      }
    }
  }

  Box {
    title: page.t("som.apps")
    font: page.uiFont
    framed: false
    spacing: 0
    Note {
      visible: page.streams.length === 0
      text: page.t("som.noApps")
    }
    Repeater {
      model: page.streams.map(function(n) { return { id: n.id, label: Pages.streamLabel(n.properties, n.description, n.name) } })
      Item {
        id: app
        required property var modelData
        required property int index
        width: parent ? parent.width : 0
        height: Style.space(38)
        Hairline { visible: app.index > 0 }
        Text {
          id: appName
          anchors.left: parent.left
          anchors.verticalCenter: parent.verticalCenter
          width: Style.space(110)
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: app.modelData.label
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
          font.weight: Font.DemiBold
        }
        Volume {
          anchors.left: appName.right
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          node: page.nodeById(app.modelData.id)
          muteName: app.modelData.label
          onMoved: function(v) { page.setVolume(node, v) }
          onMute: if (node && node.audio) node.audio.muted = !node.audio.muted
        }
      }
    }
  }

  // One output or input to pick: the round mark, its icon, its name and a
  // detail, and what it is doing at the right (the default children).
  component Choice: Item {
    id: choice
    property string label: ""
    property string detail: ""
    property string icon: ""
    property bool on: false
    property bool divider: false
    default property alias trailing: rightSlot.data
    signal chosen()
    width: parent ? parent.width : 0
    height: Style.space(38)
    Accessible.role: Accessible.RadioButton
    activeFocusOnTab: true
    Keys.onReturnPressed: chosen()
    Keys.onEnterPressed: chosen()
    Keys.onSpacePressed: chosen()
    FocusRing {}
    Accessible.name: label
    Accessible.checked: on

    Hairline { visible: choice.divider }
    Radio {
      id: mark
      anchors.left: parent.left
      anchors.verticalCenter: parent.verticalCenter
      checked: choice.on
    }
    Icon {
      id: glyph
      anchors.left: mark.right
      anchors.leftMargin: Style.space(12)
      anchors.verticalCenter: parent.verticalCenter
      name: choice.icon
      color: page.ink
    }
    Text {
      id: name
      anchors.left: glyph.right
      anchors.leftMargin: Style.space(12)
      anchors.verticalCenter: parent.verticalCenter
      width: Math.min(implicitWidth, rightSlot.x - x - Style.space(12))
      elide: Text.ElideRight
      textFormat: Text.PlainText
      text: choice.label
      color: page.ink
      font.family: page.uiFont
      font.pixelSize: Style.font.body
      font.weight: choice.on ? Font.DemiBold : Font.Normal
    }
    Text {
      visible: choice.detail !== ""
      anchors.left: name.right
      anchors.leftMargin: Style.space(6)
      anchors.right: rightSlot.left
      anchors.rightMargin: Style.space(12)
      anchors.baseline: name.baseline
      elide: Text.ElideRight
      textFormat: Text.PlainText
      text: "· " + choice.detail
      color: page.ink
      opacity: T.secondary
      font.family: page.uiFont
      font.pixelSize: Style.font.bodySmall
    }
    Row {
      id: rightSlot
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
    }
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: choice.chosen()
    }
  }

  // A volume slider and its number; with `muteName`, a mute button at the end.
  component Volume: Level {
    property var node: null
    property string muteName: ""
    bar: page.island && page.island.bar ? page.island.bar : null
    value: node && node.audio ? node.audio.volume : 0
    text: Math.round(value * 100) + "%"
    muted: !!(node && node.audio && node.audio.muted)
    dim: muted
    muteTip: muteName !== "" ? (muted ? page.t("som.unmute") : page.t("som.mute")) + " " + muteName : ""
  }

}
