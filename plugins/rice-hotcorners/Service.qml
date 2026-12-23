import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import Quickshell.Wayland
import "Model.js" as Model

// Hot corners: a 2px trigger in each real screen corner that has an action.
// Resting there 250ms runs it; fullscreen workspaces are left alone.
// The map lives in shell.json, on this plugin's plugins[] entry:
//   { "id": "rice.hotcorners", "corners": { "top-left": "overview", "DP-3:top-right": "settings" } }
// A key without an output means the main screen: rice.desktop's "monitor", else the first one.
Item {
  id: root

  property var shell: null
  readonly property string home: Quickshell.env("HOME")
  property var map: Model.DEFAULT_MAP
  property string monitor: ""
  readonly property string mainScreen: Model.mainScreen(Quickshell.screens.map(function(s) { return s.name }), monitor)

  FileView {
    path: root.home + "/.config/omarchy/shell.json"
    watchChanges: true
    onFileChanged: reload()
    onLoaded: {
      var settings = Model.readSettings(text())
      if (!settings) return
      root.monitor = settings.monitor
      root.map = settings.map
    }
  }

  readonly property var corners: {
    var screens = Quickshell.screens.map(function(s) { return { name: s.name, x: s.x, y: s.y, width: s.width, height: s.height } })
    return Model.realCorners(screens).filter(function(c) { return Model.actionFor(root.map, c.output, c.corner, root.mainScreen) !== "" })
  }

  function run(action) {
    if (action === "overview") Quickshell.execDetached(["omarchy-shell", "rice.overview", "toggle"])
    else if (action === "desktop") Quickshell.execDetached([root.home + "/.config/omarchy/rice/bin/rice-show-desktop"])
    else if (action === "settings") Quickshell.execDetached(["omarchy-shell", "rice.island", "settings"])
  }

  Variants {
    model: root.corners

    PanelWindow {
      id: corner
      required property var modelData
      readonly property string action: Model.actionFor(root.map, modelData.output, modelData.corner, root.mainScreen)
      readonly property var monitor: screen ? Hyprland.monitorFor(screen) : null

      screen: Quickshell.screens.find(function(s) { return s.name === corner.modelData.output }) || null
      anchors.top: modelData.corner.indexOf("top") === 0
      anchors.bottom: modelData.corner.indexOf("bottom") === 0
      anchors.left: modelData.corner.indexOf("left") !== -1
      anchors.right: modelData.corner.indexOf("right") !== -1
      implicitWidth: 2
      implicitHeight: 2
      color: "transparent"
      exclusionMode: ExclusionMode.Ignore
      WlrLayershell.layer: WlrLayer.Overlay
      WlrLayershell.namespace: "rice-hotcorner"
      property var gate: ({ armed: true, firedAt: 0 })

      Timer {
        id: dwell
        interval: 250
        onTriggered: {
          var ws = corner.monitor ? corner.monitor.activeWorkspace : null
          if (ws && ws.hasFullscreen) return
          root.run(corner.action)
          corner.gate = Model.gateFire(corner.gate, Date.now())
        }
      }

      MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onEntered: if (Model.gateEnter(corner.gate)) dwell.restart()
        onExited: { dwell.stop(); corner.gate = Model.gateExit(corner.gate, Date.now()) }
      }
    }
  }
}
