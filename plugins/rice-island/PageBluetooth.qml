import QtQuick
import Quickshell
import Quickshell.Bluetooth
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages
import "Model.js" as Model
import "BluetoothModel.js" as BluetoothModel
import "Tokens.js" as T

// Bluetooth, in the Wi-Fi page's language: the adapter switch, then the
// connected devices in a box, the paired and the nearby ones as lists. Rows
// are plain data; the live device is looked up by address when acted on.
Page {
  id: page

  readonly property var adapter: Bluetooth.defaultAdapter
  readonly property bool on: !!adapter && adapter.enabled
  readonly property var devices: Bluetooth.devices ? Bluetooth.devices.values : []
  readonly property var groups: Pages.btGroups(devices.map(function(d) {
    return { address: d.address, label: d.deviceName || d.name, icon: d.icon || "", connected: d.connected,
             paired: d.paired, bonded: d.bonded, trusted: d.trusted, busy: d.pairing || d.state === 2 || d.state === 3,
             battery: d.batteryAvailable ? d.battery : -1 }
  }))

  // Discovery shares the radio with audio: a session left running makes
  // Bluetooth audio stutter, so it only runs while asked for and shown here.
  property bool searching: false
  property bool weStarted: false
  property int stopTries: 0

  function deviceFor(address) {
    for (var i = 0; i < devices.length; i++) if (devices[i] && devices[i].address === address) return devices[i]
    return null
  }
  function run(action, address) { Quickshell.execDetached(["omarchy-bluetooth-device", action, address]) }
  function press(row) {
    var action = BluetoothModel.action(row)
    if (action === "disconnect") { var d = deviceFor(row.address); if (d) d.disconnect() }
    run(action, row.address)
  }
  function forget(row) {
    var address = row.address
    page.island.confirm(Model.put(page.t("bt.forgetAsk"), row.label), page.t("bt.forget"),
                        function() { page.run("forget", address) })
  }

  // BlueZ refuses discovery while powering up and times it out, so keep asking.
  Timer {
    interval: 1000
    repeat: true
    running: page.live && page.searching && page.on
    triggeredOnStart: true
    onTriggered: if (page.adapter && !page.adapter.discovering) { page.adapter.discovering = true; page.weStarted = true; page.stopTries = 0 }
  }
  // A write equal to the last reported state is dropped, so stop while it still says true.
  Timer {
    interval: 400
    repeat: true
    running: page.weStarted && (!page.live || !page.searching) && page.stopTries < 3
    onTriggered: {
      if (!page.adapter || !page.adapter.discovering) { page.weStarted = false; page.stopTries = 0; return }
      page.stopTries++
      page.adapter.discovering = false
    }
  }
  onLiveChanged: if (!live) searching = false
  Component.onDestruction: if (weStarted && adapter && adapter.discovering) adapter.discovering = false

  PageHeader {
    title: page.t("page.bluetooth")
    font: page.uiFont
    Switch {
      enabled: !!page.adapter
      checked: page.on
      // rfkill through Omarchy, with an explicit direction so double clicks don't race.
      onToggled: Quickshell.execDetached(["omarchy-bluetooth-power", page.on ? "off" : "on"])
    }
  }

  // No adapter, or the radio off: say so, and say what to do.
  Row {
    visible: !page.on
    width: parent.width
    spacing: Style.space(14)
    Icon {
      name: "bt"
      size: Style.space(22)
      color: page.ink
      opacity: T.secondary
    }
    Column {
      width: parent.width - Style.space(36)
      spacing: Style.space(4)
      Text {
        width: parent.width
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        text: page.adapter ? page.t("bt.off") : page.t("bt.noAdapter")
        color: page.ink
        font.family: page.uiFont
        font.pixelSize: Style.font.subtitle
        font.weight: Font.DemiBold
      }
      Text {
        width: parent.width
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        text: page.adapter ? page.t("bt.offHint") : page.t("bt.noAdapterHint")
        color: page.ink
        opacity: T.secondary
        font.family: page.uiFont
        font.pixelSize: Style.font.body
      }
    }
  }

  Box {
    visible: page.on && page.groups.connected.length > 0
    title: page.t("bt.connected")
    font: page.uiFont
    spacing: 0
    Repeater { model: page.groups.connected; DeviceRow {} }
  }

  Box {
    visible: page.on && page.groups.known.length > 0
    title: page.t("bt.paired")
    font: page.uiFont
    framed: false
    spacing: 0
    Gap {}
    Repeater { model: page.groups.known; DeviceRow {} }
  }

  Box {
    visible: page.on
    title: page.t("bt.found")
    font: page.uiFont
    framed: false
    spacing: 0
    actions: [
      AccentButton {
        visible: !page.searching
        text: page.t("bt.searchDevices")
        font: page.uiFont
        onClicked: page.searching = true
      },
      Ghost {
        visible: page.searching
        icon: "rotate"
        label: page.t("bt.stop")
        spinning: true
        onClicked: page.searching = false
      }
    ]
    Gap {}
    Note {
      visible: page.groups.found.length === 0
      row: true
      text: page.searching ? page.t("bt.searching") : page.t("bt.searchHint")
    }
    Repeater { model: page.groups.found; DeviceRow {} }
  }

  // The sketch keeps the page's 14 px gap under a bare list's title; Box gives 8.
  component Gap: Item { width: 1; height: Style.space(6) }

  // One device: its kind, name, battery, the connect button and forget.
  component DeviceRow: ListRow {
    id: line
    required property var modelData
    required property int index
    readonly property bool known: !!(modelData.paired || modelData.bonded || modelData.trusted)
    divider: index > 0
    icon: BluetoothModel.icon(modelData.icon)
    title: modelData.label
    strong: !!modelData.connected
    Text {
      visible: line.modelData.busy
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: page.t("bt.working")
      color: page.ink
      opacity: T.secondary
      font.family: page.uiFont
      font.pixelSize: Style.font.body
    }
    Row {
      visible: !line.modelData.busy && BluetoothModel.batteryText(line.modelData) !== ""
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.space(6)
      Icon { anchors.verticalCenter: parent.verticalCenter; name: "battery"; size: Style.space(16); color: page.ink; opacity: 0.78 }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: BluetoothModel.batteryText(line.modelData)
        color: page.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.body
        font.features: { "tnum": 1 }
      }
    }
    Button {
      focusable: true
      fontFamily: page.uiFont
      anchors.verticalCenter: parent.verticalCenter
      text: line.modelData.connected ? page.t("bt.disconnect") : page.t("bt.connect")
      bordered: true
      onClicked: page.press(line.modelData)
    }
    // Kept in place when there is nothing to forget, so the buttons line up.
    Ghost {
      opacity: line.known ? 1 : 0
      enabled: line.known
      anchors.verticalCenter: parent.verticalCenter
      icon: "trash"
      tooltipText: page.t("bt.forget")
      onClicked: page.forget(line.modelData)
    }
  }

}
