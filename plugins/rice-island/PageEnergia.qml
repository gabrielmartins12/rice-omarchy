import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.UPower
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages

// Power: the profile, the battery if there is one, what the machine is using,
// whether it may lock when idle, and the session buttons. Reboot, shut down and
// log out ask first.
Page {
  id: page

  property var profiles: []
  property var stats: ({})
  property bool stayAwake: false
  property bool canSuspend: false
  readonly property var battery: UPower.displayDevice
  readonly property bool hasBattery: !!battery && battery.isPresent

  function run(argv) { Quickshell.execDetached(argv) }
  function ask(key, argv) {
    page.island.confirm(page.t("energia." + key + "Ask"), page.t("energia." + key), function() { Quickshell.execDetached(argv) })
  }

  Process {
    id: readProfiles
    command: ["omarchy-powerprofiles-list", "--active-state"]
    stdout: StdioCollector { onStreamFinished: { var p = Pages.parseProfiles(text); if (p.length) page.profiles = p } }
  }
  Process {
    id: readStats
    command: ["omarchy-system-stats"]
    // Around a plug or unplug the script can print nothing: keep the last good reading.
    stdout: StdioCollector { onStreamFinished: { var kv = Pages.parseKv(text); if (kv.cpu) page.stats = kv } }
  }
  Process {
    id: readIdle
    command: ["omarchy-toggle-idle", "--status"]
    stdout: StdioCollector { onStreamFinished: { try { page.stayAwake = !!JSON.parse(text).enabled } catch (e) {} } }
  }
  Process {
    id: readSuspend
    command: ["omarchy-toggle-enabled", "suspend-off"]
    onExited: function(code) { page.canSuspend = code !== 0 }
  }
  Timer {
    interval: 2000
    repeat: true
    running: page.live
    triggeredOnStart: true
    onTriggered: readStats.running = true
  }
  Timer { id: rereadLater; interval: 600; onTriggered: { readProfiles.running = true; readIdle.running = true } }
  function refresh() { readProfiles.running = true; readIdle.running = true; readSuspend.running = true }
  onLiveChanged: if (live) refresh()
  Component.onCompleted: refresh()

  PageHeader {
    title: page.t("page.energia")
    font: page.uiFont
  }

  Box {
    title: page.t("energia.profile")
    font: page.uiFont
    framed: false
    ButtonGroup {
      value: (page.profiles.filter(function(p) { return p.active })[0] || {}).name || ""
      options: page.profiles.map(function(p) {
        var known = { "power-saver": "energia.saver", balanced: "energia.balanced", performance: "energia.performance" }
        return { value: p.name, label: known[p.name] ? page.t(known[p.name]) : p.name }
      })
      onChanged: function(value) {
        page.run(["omarchy-powerprofiles-set", UPower.onBattery ? "battery" : "ac", value])
        rereadLater.restart()
      }
    }
    Note {
      visible: page.profiles.length === 0
      text: page.t("energia.noProfiles")
    }
  }

  Box {
    title: page.t("energia.usage")
    font: page.uiFont
    spacing: 0
    SettingRow {
      label: page.t("energia.cpu")
      font: page.uiFont
      Value { text: page.stats.cpu || "—" }
    }
    SettingRow {
      divider: true
      label: page.t("energia.memory")
      font: page.uiFont
      Value { text: page.stats.memory || "—" }
    }
    SettingRow {
      visible: page.hasBattery
      divider: true
      label: page.t("energia.battery")
      font: page.uiFont
      Value {
        text: page.hasBattery
              ? Math.round(page.battery.percentage * 100) + "% · "
                + (page.battery.state === UPowerDeviceState.Charging ? page.t("energia.charging")
                   : page.battery.state === UPowerDeviceState.FullyCharged ? page.t("energia.full") : page.t("energia.onBattery"))
              : ""
      }
    }
  }

  Box {
    title: page.t("energia.idle")
    font: page.uiFont
    spacing: 0
    SwitchRow {
      label: page.t("energia.stayAwake")
      hint: page.t("energia.stayAwakeHint")
      checked: page.stayAwake
      onToggled: {
        var on = !page.stayAwake
        page.stayAwake = on
        page.run(["omarchy-toggle-idle", on ? "stay-awake" : "allow-idle"])
        rereadLater.restart()
      }
    }
  }

  Box {
    title: page.t("energia.session")
    font: page.uiFont
    framed: false
    Flow {
      width: parent.width
      spacing: Style.space(8)
      IconButton { icon: "lock"; text: page.t("energia.lock"); onClicked: page.run(["omarchy-system-lock"]) }
      IconButton { visible: page.canSuspend; icon: "moon"; text: page.t("energia.suspend"); onClicked: page.run(["systemctl", "suspend"]) }
      IconButton { icon: "logout"; text: page.t("energia.logout"); onClicked: page.ask("logout", ["omarchy-system", "logout"]) }
      IconButton { icon: "rotate"; text: page.t("energia.reboot"); onClicked: page.ask("reboot", ["omarchy-system", "reboot"]) }
      IconButton { icon: "power"; text: page.t("energia.shutdown"); onClicked: page.ask("shutdown", ["omarchy-system", "shutdown"]) }
    }
  }

  // A reading at the right of a SettingRow.
  component Value: Text {
    textFormat: Text.PlainText
    color: page.ink
    font.family: Style.font.family
    font.pixelSize: Style.font.body
    font.features: { "tnum": 1 }
  }


}
