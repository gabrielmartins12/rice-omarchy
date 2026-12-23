import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
import "Pages.js" as Pages
import "Tokens.js" as T

// System: the rice world, the font, the text size, animations, and the Omarchy
// version. The island already knows whether an update is out (island.update);
// looking again uses the network, so it runs only on a click.
Page {
  id: page

  property var themes: []
  property string theme: ""
  property var fonts: []
  property string font: ""
  property int textSize: 0
  property bool animations: true
  property string version: ""
  // "" not asked yet, "checking", "none", "available", "failed"
  property string update: ""
  property string newVersion: ""
  // Until a check of its own, the page trusts the island's.
  readonly property var known: island && island.update ? island.update : ({})
  readonly property bool hasUpdate: update === "available" || (update === "" && !!known.available)
  readonly property string updateVersion: update === "available" ? newVersion : String(known.version || "")

  function run(argv) { Quickshell.execDetached(argv) }

  Process {
    id: read
    command: ["bash", "-c", "omarchy theme current; echo '--'; omarchy theme list; echo '--'; omarchy font current; echo '--'; omarchy font list; echo '--'; omarchy version"]
    stdout: StdioCollector {
      onStreamFinished: {
        var parts = text.split("--\n")
        page.theme = Model.themeSlug(parts[0])
        page.themes = Model.themeOptions(parts[1] || "")
        page.font = String(parts[2] || "").trim()
        page.fonts = String(parts[3] || "").split("\n").filter(function(l) { return l.trim() }).map(function(l) { return { value: l.trim(), label: l.trim() } })
        page.version = String(parts[4] || "").trim()
      }
    }
  }
  Process {
    id: readSize
    command: ["omarchy-display-text-size"]
    stdout: StdioCollector { onStreamFinished: { var m = text.match(/text size:\s*(\d+)/); if (m) page.textSize = Number(m[1]) } }
  }
  Process {
    id: readAnimations
    command: ["omarchy-hyprland-toggle-enabled", "no-animations"]
    onExited: function(code) { page.animations = code !== 0 }
  }
  Process {
    id: check
    command: ["omarchy", "update", "available"]
    stdout: StdioCollector { id: checkOut }
    onExited: function(code) {
      if (code !== 0 && code !== 1) { page.update = "failed"; return }
      var u = Pages.parseUpdate(checkOut.text, code)
      page.newVersion = u.version
      page.update = u.available ? "available" : "none"
    }
  }
  Timer { id: rereadLater; interval: 800; onTriggered: { readSize.running = true; readAnimations.running = true } }
  function refresh() { read.running = true; readSize.running = true; readAnimations.running = true }
  onLiveChanged: if (live) refresh()
  Component.onCompleted: refresh()

  PageHeader {
    title: page.t("page.sistema")
    font: page.uiFont
  }

  Box {
    visible: page.themes.length > 0
    title: page.t("sistema.style")
    font: page.uiFont
    framed: false
    ButtonGroup {
      width: parent.width
      options: page.themes
      value: page.theme
      onChanged: function(value) { page.theme = value; page.run(["omarchy", "theme", "set", value]) }
    }
  }

  Box {
    title: page.t("sistema.look")
    font: page.uiFont
    spacing: 0
    SettingRow {
      label: page.t("sistema.font")
      font: page.uiFont
      Dropdown {
        width: parent.width
        showLabel: false
        options: page.fonts
        value: page.font
        onChanged: function(value) { page.font = value; page.run(["omarchy", "font", "set", value]) }
      }
    }
    SettingRow {
      divider: true
      label: page.t("sistema.textSize")
      font: page.uiFont
      ButtonGroup {
        options: [9, 10, 11, 12, 14, 16, 20].map(function(n) { return { value: String(n), label: String(n) } })
        value: String(page.textSize)
        onChanged: function(value) { page.textSize = Number(value); page.run(["omarchy-display-text-size", value]); rereadLater.restart() }
      }
    }
    SwitchRow {
      divider: true
      label: page.t("sistema.animations")
      hint: page.t("sistema.animationsHint")
      checked: page.animations
      onToggled: {
        page.animations = !page.animations
        page.run(["omarchy", "toggle", "animations", page.animations ? "on" : "off"])
        rereadLater.restart()
      }
    }
  }

  Box {
    title: page.t("sistema.omarchy")
    font: page.uiFont
    spacing: 0
    Item {
      width: parent.width
      height: Math.max(Style.space(38), status.implicitHeight + Style.space(12))
      Column {
        id: status
        anchors.left: parent.left
        anchors.right: buttons.left
        anchors.rightMargin: Style.space(12)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(2)
        Text {
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.t("sistema.version").replace("%1", page.version)
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
          font.features: { "tnum": 1 }
        }
        Text {
          visible: text !== ""
          width: parent.width
          wrapMode: Text.Wrap
          textFormat: Text.PlainText
          text: page.update === "checking" ? page.t("sistema.checking")
                : page.update === "none" ? page.t("sistema.upToDate")
                : page.update === "failed" ? page.t("sistema.checkFailed")
                : !page.hasUpdate ? ""
                : page.updateVersion ? page.t("sistema.newVersion").replace("%1", page.updateVersion) : page.t("sistema.newAvailable")
          color: page.ink
          opacity: T.secondary
          font.family: page.uiFont
          font.pixelSize: Style.font.bodySmall
        }
      }
      Row {
        id: buttons
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(8)
        IconButton {
          icon: "rotate"
          text: page.t("sistema.check")
          enabled: page.update !== "checking"
          onClicked: { page.update = "checking"; check.running = true }
        }
        AccentButton {
          visible: page.hasUpdate
          icon: "download"
          text: page.t("sistema.update")
          font: page.uiFont
          onClicked: { page.run(["omarchy-launch-floating-terminal-with-presentation", "omarchy-update"]); if (page.island) page.island.close() }
        }
      }
    }
  }


}
