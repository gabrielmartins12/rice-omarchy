import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model

// Traffic lights for the focused window, at the bar's right: zoom, minimize, close (close at the edge).
BarWidget {
  id: root
  moduleName: "rice.windowcontrols"

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  readonly property var focused: Hyprland.activeToplevel
  readonly property string address: focused ? Model.windowAddress(focused.address) : ""
  property bool hovered: false

  // Hyprland's toplevel list starts empty until a refresh, and a refresh sent
  // while the shell is still connecting is lost: retry once settled, and on
  // every Wayland focus change so the address never lags the focused window.
  Timer { interval: 1500; running: true; onTriggered: Hyprland.refreshToplevels() }
  Connections {
    target: ToplevelManager
    function onActiveToplevelChanged() { if (!root.focused) Hyprland.refreshToplevels() }
  }

  function rice(key, fallback) { return Commons.Color.pick("rice." + key, fallback) }
  function dispatchOn(action) { Hyprland.dispatch(action + '({ window = "address:' + address + '" })') }

  visible: address !== "" && !vertical
  implicitWidth: visible ? row.implicitWidth + Style.space(16) : 0
  implicitHeight: barSize

  Row {
    id: row
    anchors.verticalCenter: parent.verticalCenter
    x: Style.space(8)
    spacing: Style.space(8)

    Repeater {
      model: [
        { key: "zoom", glyph: "+", fallback: Commons.Color.accent },
        { key: "minimize", glyph: "−", fallback: Commons.Color.muted },
        { key: "close", glyph: "×", fallback: Commons.Color.urgent }
      ]

      Rectangle {
        required property var modelData
        anchors.verticalCenter: parent.verticalCenter
        width: 12; height: 12; radius: 6
        color: root.rice(modelData.key, modelData.fallback)

        Text {
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: modelData.glyph
          color: Qt.rgba(0, 0, 0, 0.6)
          font.pixelSize: 11
          font.bold: true
          opacity: root.hovered ? 1 : 0
        }

        MouseArea {
          anchors.fill: parent
          anchors.margins: -3
          hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onEntered: { root.hovered = true; if (root.bar) root.bar.showTooltip(parent, strings.t(modelData.key)) }
          onExited: { root.hovered = false; if (root.bar) root.bar.hideTooltip(parent) }
          onClicked: {
            if (!root.address) return
            if (modelData.key === "close") root.dispatchOn("hl.dsp.window.close")
            else if (modelData.key === "zoom") Hyprland.dispatch('hl.dsp.window.fullscreen({ mode = "maximized", window = "address:' + root.address + '" })')
            else Quickshell.execDetached(["omarchy-hyprland-window-minimize", root.address])
          }
        }
      }
    }

  }
}
