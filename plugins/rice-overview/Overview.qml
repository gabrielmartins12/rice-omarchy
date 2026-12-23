import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import "Model.js" as Model

// Mission Control: the windows of the focused screen's workspaces as live-less
// snapshots in a grid, by workspace. Click one to go to it; Esc or a click on
// the empty space closes. Toggled by `omarchy-shell rice.overview toggle`.
Item {
  id: root

  property var shell: null
  property bool open: false
  property var screenName: ""
  // Bumped once the refresh sent on open has landed, so the grid recomputes.
  property int revision: 0
  Timer { id: settle; interval: 150; onTriggered: root.revision++ }

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  IpcHandler {
    target: "rice.overview"
    function toggle(): void {
      if (!root.open) {
        Hyprland.refreshToplevels()
        settle.restart()
        root.screenName = Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : ""
      }
      root.open = !root.open
    }
  }

  function rice(key, fallback) { return Commons.Color.pick("rice." + key, fallback) }

  // Windows on this screen's regular workspaces, grouped by workspace.
  function windowsFor(name, revision) {
    var list = Hyprland.toplevels.values.filter(function(t) {
      var ipc = t.lastIpcObject || {}
      return t.wayland && t.workspace && t.workspace.id >= 1 && t.monitor && t.monitor.name === name && ipc.size && ipc.size.length === 2
    })
    list.sort(function(a, b) { return a.workspace.id - b.workspace.id })
    return list
  }

  Variants {
    model: root.open ? Quickshell.screens.filter(function(s) { return s.name === root.screenName }) : []

    PanelWindow {
      id: overlay
      required property var modelData
      screen: modelData
      anchors { top: true; bottom: true; left: true; right: true }
      exclusionMode: ExclusionMode.Ignore
      color: "transparent"
      WlrLayershell.layer: WlrLayer.Overlay
      WlrLayershell.namespace: "rice-overview"
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

      readonly property var windows: root.windowsFor(modelData.name, root.revision)
      readonly property var rects: Model.gridLayout(
        windows.map(function(t) { return { width: t.lastIpcObject.size[0], height: t.lastIpcObject.size[1] } }),
        { x: 0, y: 24, width: overlay.width, height: overlay.height - 48 })

      Rectangle {
        id: scrim
        anchors.fill: parent
        color: Commons.Util.alpha(root.rice("island", Commons.Color.background), 0.88)
        opacity: 0
        Component.onCompleted: opacity = 1
        Behavior on opacity { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
      }

      MouseArea { anchors.fill: parent; onClicked: root.open = false }

      Item {
        anchors.fill: parent
        focus: true
        Component.onCompleted: forceActiveFocus()
        Keys.onPressed: function(event) {
          if (event.key === Qt.Key_Escape) { root.open = false; event.accepted = true }
        }
      }

      Text {
        visible: overlay.windows.length === 0
        anchors.centerIn: parent
        textFormat: Text.PlainText
        text: strings.t("empty")
        color: Commons.Color.foreground
        opacity: 0.7
        font.family: Style.font.family
        font.pixelSize: Style.font.body * 1.4
      }

      Repeater {
        model: overlay.windows

        Item {
          id: tile
          required property var modelData
          required property int index
          readonly property var rect: overlay.rects[index] || { x: 0, y: 0, width: 0, height: 0 }
          x: rect.x; y: rect.y; width: rect.width; height: rect.height
          opacity: 0
          scale: 0.96
          Component.onCompleted: { opacity = 1; scale = 1 }
          Behavior on opacity { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
          Behavior on scale { NumberAnimation { duration: Style.duration(180); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }

          Rectangle {
            anchors.fill: parent
            anchors.margins: -3
            radius: Number(root.rice("radius", 10)) + 3
            color: "transparent"
            border.width: 2
            border.color: Commons.Color.accent
            visible: hover.hovered
          }

          ScreencopyView {
            anchors.fill: parent
            captureSource: tile.modelData.wayland
            live: false
          }

          Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.bottom
            anchors.topMargin: 6
            width: Math.min(label.implicitWidth + 16, parent.width)
            height: label.implicitHeight + 6
            radius: height / 2
            color: root.rice("card", Commons.Color.background)

            Text {
              id: label
              anchors.centerIn: parent
              width: Math.min(implicitWidth, tile.width - 16)
              textFormat: Text.PlainText
              elide: Text.ElideRight
              text: tile.modelData.title || ""
              color: Commons.Color.foreground
              font.family: Style.font.family
              font.pixelSize: Style.font.body
            }
          }

          HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
          TapHandler {
            onTapped: {
              var address = String(tile.modelData.address || "")
              if (address.indexOf("0x") !== 0) address = "0x" + address
              if (/^0x[0-9a-fA-F]+$/.test(address))
                Hyprland.dispatch('hl.dsp.focus({window = hl.get_window("address:' + address + '")})')
              root.open = false
            }
          }
        }
      }
    }
  }
}
