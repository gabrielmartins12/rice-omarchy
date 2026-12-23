import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Networking
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages
import "Model.js" as Model
import "WifiModel.js" as WifiModel
import "Tokens.js" as T

// Wi-Fi: the radio, the network in use, every network nearby, and the saved
// ones. Rows are plain data; the live WifiNetwork is looked up by name when
// acted on, since holding one in a model crashes Quickshell when a scan
// replaces it. The password is handed to NetworkManager in-process
// (connectWithPsk): it is never put in an argv, a log or any text the island
// shows. Everything else goes through nmcli as argv lists.
Page {
  id: page

  readonly property var device: {
    var list = Networking.devices ? Networking.devices.values : [], found = null
    for (var i = 0; i < list.length; i++) {
      if (!list[i] || list[i].type !== DeviceType.Wifi) continue
      if (!found || list[i].connected) found = list[i]
    }
    return found
  }
  readonly property string ifname: device ? device.name : ""
  readonly property bool radioOn: Networking.wifiEnabled
  readonly property var rows: {
    var nets = page.device && page.device.networks ? page.device.networks.values : []
    return Pages.wifiRows(nets.map(function(n) {
      return { ssid: n.name, signal: n.signalStrength, known: n.known, connected: n.connected,
               secure: n.security !== WifiSecurityType.Open && n.security !== WifiSecurityType.Owe }
    }))
  }
  readonly property var current: rows.length && rows[0].connected ? rows[0] : null
  readonly property var others: rows.filter(function(r) { return !r.connected })

  // Read-only nmcli state: link details, bands, the device, saved connections.
  property var detail: ({})
  property var scanInfo: ({ bands: {}, current: null })
  property var dev: ({})
  property var saved: ({ nets: [], hotspot: null })
  readonly property bool hotspotOn: !!saved.hotspot && saved.hotspot.active
  property bool showDetails: false
  property bool showSaved: false

  // The connect this page started, the row asking for a password, and why it failed.
  property string pending: ""
  property string prompt: ""
  // The password being typed: rows are rebuilt on every scan, the page is not.
  property string secret: ""
  property bool reveal: false
  onPromptChanged: { secret = ""; reveal = false }
  property string failed: ""
  property string failText: ""

  // The hotspot's name, and its password only while the eye is open.
  property string hotspotName: ""
  property string hotspotKey: ""
  property bool showKey: false
  onHotspotOnChanged: { showKey = false; hotspotKey = ""; hotspotName = ""; if (hotspotOn) hsName.running = true }

  // Changes NetworkManager refused, in its own words.
  property string error: ""
  onErrorChanged: if (error) reveal()

  function networkFor(ssid) {
    var nets = page.device && page.device.networks ? page.device.networks.values : []
    for (var i = 0; i < nets.length; i++) if (nets[i] && nets[i].name === ssid) return nets[i]
    return null
  }
  function choose(row) {
    page.failed = ""
    if (row.connected) return
    if (row.secure && !row.known) { page.prompt = row.ssid; return }
    var net = networkFor(row.ssid)
    if (!net) return
    page.pending = row.ssid
    giveUp.restart()
    net.connect()
  }
  function connectWith(ssid, secret) {
    var net = networkFor(ssid)
    if (!net || !secret) return
    page.prompt = ""
    page.pending = ssid
    giveUp.restart()
    net.connectWithPsk(secret)
  }
  function rescan() {
    if (!page.device) return
    page.device.scannerEnabled = false
    rescanLater.restart()
    spin.restart()
  }
  function refresh() {
    list.running = true
    conns.running = true
    if (page.showDetails && page.ifname) devShow.running = true
  }

  // nmcli changes run one at a time; a refusal is shown, then everything is re-read.
  property var queue: []
  function run(cmds) {
    page.error = ""
    page.queue = page.queue.concat(cmds)
    if (!act.running) next()
  }
  function next() {
    if (!page.queue.length) { refresh(); return }
    act.command = page.queue[0]
    page.queue = page.queue.slice(1)
    act.running = true
  }
  function forget(net) {
    var uuid = net.uuid
    page.island.confirm(Model.put(page.t("wifi.forgetAsk"), net.name), page.t("wifi.forget"),
                        function() { page.run([["nmcli", "connection", "delete", "uuid", uuid]]) })
  }
  function toggleHotspot() {
    if (page.hotspotOn) {
      var uuid = page.saved.hotspot.uuid
      page.island.confirm(page.t("wifi.hotspotOffAsk"), page.t("wifi.hotspotOff"),
                          function() { page.run([["nmcli", "connection", "down", "uuid", uuid]]) })
    } else if (page.ifname) {
      var ifname = page.ifname
      page.island.confirm(page.t("wifi.hotspotAsk"), page.t("wifi.hotspotOn"),
                          function() { page.run([["nmcli", "device", "wifi", "hotspot", "ifname", ifname]]) })
    }
  }
  function setAutoconnect(on) {
    page.run(page.saved.nets.map(function(n) {
      return ["nmcli", "connection", "modify", "uuid", n.uuid, "connection.autoconnect", on ? "yes" : "no"]
    }))
  }

  Timer { id: rescanLater; interval: 100; onTriggered: if (page.device && page.live) page.device.scannerEnabled = true }
  Timer { id: spin; interval: 2000 }
  // NetworkManager gives up on its own after about 25 s.
  Timer { id: giveUp; interval: 30000; onTriggered: { page.failed = page.pending; page.failText = page.t("wifi.failed"); page.pending = "" } }
  onCurrentChanged: if (current && current.ssid === page.pending) { page.pending = ""; giveUp.stop() }

  // Scanning shares the radio with Omarchy's own panel: on while here, off when gone.
  function scan(on) { if (page.device) page.device.scannerEnabled = on }
  onLiveChanged: { scan(live); if (!live) { showKey = false; hotspotKey = ""; prompt = "" } }
  onDeviceChanged: scan(live)
  onShowDetailsChanged: if (showDetails && ifname) devShow.running = true
  Component.onCompleted: scan(live)
  Component.onDestruction: scan(false)

  Timer { interval: 4000; running: page.live; repeat: true; triggeredOnStart: true; onTriggered: page.refresh() }
  Timer { interval: 3000; running: page.live && !!page.current; repeat: true; triggeredOnStart: true; onTriggered: status.running = true }

  Process {
    id: status
    command: ["omarchy-network-status", "--verbose"]
    stdout: StdioCollector {
      onStreamFinished: {
        var kv = Pages.parseKv(text)
        if (kv.ip || kv.freq) page.detail = kv
      }
    }
  }
  Process {
    id: list
    command: ["nmcli", "-t", "-f", "SSID,FREQ,SIGNAL,CHAN,SECURITY,IN-USE", "device", "wifi", "list", "--rescan", "no"]
    stdout: StdioCollector { onStreamFinished: page.scanInfo = WifiModel.parseList(text) }
  }
  Process {
    id: conns
    command: ["nmcli", "-t", "-f", "NAME,UUID,TYPE,AUTOCONNECT,ACTIVE", "connection", "show"]
    stdout: StdioCollector { onStreamFinished: page.saved = WifiModel.parseSaved(text) }
  }
  Process {
    id: devShow
    command: ["nmcli", "-t", "-f", "GENERAL.HWADDR,IP4.ADDRESS,IP4.GATEWAY,IP4.DNS", "device", "show", page.ifname]
    stdout: StdioCollector { onStreamFinished: page.dev = WifiModel.parseDevice(text) }
  }
  Process {
    id: hsName
    command: ["nmcli", "-g", "802-11-wireless.ssid", "connection", "show", "uuid", page.saved.hotspot ? page.saved.hotspot.uuid : ""]
    stdout: StdioCollector { onStreamFinished: page.hotspotName = WifiModel.fields(text.replace(/\n$/, ""))[0] }
  }
  Process {
    id: hsKey
    command: ["nmcli", "-s", "-g", "802-11-wireless-security.psk", "connection", "show", "uuid", page.saved.hotspot ? page.saved.hotspot.uuid : ""]
    stdout: StdioCollector { onStreamFinished: if (page.showKey) page.hotspotKey = WifiModel.fields(text.replace(/\n$/, ""))[0] }
  }
  Process {
    id: act
    stderr: StdioCollector { id: actErr }
    onExited: function(code) {
      if (code !== 0) page.error = Model.put(page.t("wifi.refused"), actErr.text.trim().split("\n")[0] || String(code))
      page.next()
    }
  }

  PageHeader {
    title: page.t("page.wifi")
    font: page.uiFont
    Switch {
      checked: page.radioOn
      onToggled: Networking.wifiEnabled = !page.radioOn
    }
  }

  // What went wrong, where it is seen: under the title, and the page comes back up to it.
  Note {
    visible: page.error !== ""
    error: true
    text: page.error
  }

  Note {
    visible: !page.radioOn || !page.device
    text: !page.device ? page.t("wifi.noDevice") : page.t("wifi.off")
  }

  // The network in use, and its details on demand.
  Box {
    visible: !!page.current && page.radioOn
    font: page.uiFont
    spacing: Style.space(10)
    Item {
      width: parent.width
      height: Style.space(32)
      Bars {
        id: nowBars
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        level: page.current ? page.current.bars : 0
      }
      Column {
        anchors.left: nowBars.right
        anchors.leftMargin: Style.space(14)
        anchors.right: nowActions.left
        anchors.rightMargin: Style.space(14)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(2)
        Row {
          width: parent.width
          spacing: Style.space(6)
          Text {
            id: nowName
            width: Math.min(implicitWidth, parent.width - nowState.width - parent.spacing)
            elide: Text.ElideRight
            textFormat: Text.PlainText
            text: page.current ? page.current.ssid : ""
            color: page.ink
            font.family: page.uiFont
            font.pixelSize: Style.font.body
            font.weight: Font.DemiBold
          }
          Text {
            id: nowState
            anchors.baseline: nowName.baseline
            textFormat: Text.PlainText
            text: "· " + page.t("wifi.connected")
            color: page.ink
            opacity: T.secondary
            font.family: page.uiFont
            font.pixelSize: Style.font.body
          }
        }
        Text {
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: WifiModel.summary(page.detail, page.current ? page.t("wifi.signal").replace("%1", page.current.percent) : "")
          color: page.ink
          opacity: T.secondary
          font.family: Style.font.family
          font.pixelSize: Style.font.body
          font.features: { "tnum": 1 }
        }
      }
      Row {
        id: nowActions
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(14)
        Button {
          focusable: true
          fontFamily: page.uiFont
          text: page.t("wifi.details")
          bordered: true
          selected: page.showDetails
          onClicked: page.showDetails = !page.showDetails
        }
        Button {
          focusable: true
          fontFamily: page.uiFont
          text: page.t("wifi.disconnect")
          bordered: true
          onClicked: { var net = page.current ? page.networkFor(page.current.ssid) : null; if (net) net.disconnect() }
        }
      }
    }

    // Read-only: IP, gateway, DNS, MAC, security, channel and band.
    Column {
      visible: page.showDetails
      width: parent.width
      spacing: Style.space(8)
      Hairline {}
      Grid {
        id: facts
        width: parent.width
        columns: 2
        columnSpacing: Style.space(14)
        rowSpacing: Style.space(6)
        Repeater {
          model: WifiModel.details(page.detail, page.dev, page.scanInfo.current, page.t("wifi.open"))
          Row {
            required property var modelData
            width: (facts.width - facts.columnSpacing) / 2
            spacing: Style.space(8)
            Text {
              width: Style.space(76)
              textFormat: Text.PlainText
              text: page.t(parent.modelData.key)
              color: page.ink
              opacity: T.secondary
              font.family: page.uiFont
              font.pixelSize: Style.font.body
            }
            Text {
              width: parent.width - Style.space(84)
              elide: Text.ElideRight
              textFormat: Text.PlainText
              text: parent.modelData.value
              color: page.ink
              font.family: Style.font.family
              font.pixelSize: Style.font.body
              font.features: { "tnum": 1 }
            }
          }
        }
      }
    }
  }

  Box {
    visible: page.radioOn && !!page.device && !page.hotspotOn
    title: page.t("wifi.nearby")
    font: page.uiFont
    framed: false
    spacing: 0
    actions: [
      Ghost { icon: "rotate"; label: page.t("wifi.rescan"); spinning: spin.running; onClicked: page.rescan() }
    ]
    Gap {}

    Note {
      visible: page.others.length === 0
      row: true
      text: page.t("wifi.searching")
    }

    Repeater {
      model: page.others

      Column {
        id: entry
        required property var modelData
        required property int index
        readonly property bool asking: page.prompt === modelData.ssid
        readonly property string note: page.pending === modelData.ssid ? page.t("wifi.connecting")
                                     : page.failed === modelData.ssid ? page.failText
                                     : modelData.known ? page.t("wifi.saved") : ""
        width: parent.width

        Connections {
          target: page.networkFor(entry.modelData.ssid)
          ignoreUnknownSignals: true
          // Autoconnect in the background fires this too: only the connect
          // started here may reopen the password field.
          function onConnectionFailed(reason) {
            if (page.pending !== entry.modelData.ssid) return
            giveUp.stop()
            page.pending = ""
            if (reason === ConnectionFailReason.NoSecrets || reason === ConnectionFailReason.WifiAuthTimeout) {
              page.prompt = entry.modelData.ssid
              page.failed = entry.modelData.ssid
              page.failText = page.t("wifi.wrongPassword")
            } else {
              page.failed = entry.modelData.ssid
              page.failText = page.t("wifi.failed")
            }
          }
        }

        Item {
          width: parent.width
          height: Style.space(38)
          Rectangle {
            anchors.fill: parent
            radius: Style.cornerRadius
            color: Commons.Util.alpha(page.ink, T.surface)
            visible: rowArea.containsMouse
          }
          Hairline { visible: entry.index > 0 }
          Bars {
            id: bars
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            level: entry.modelData.bars
          }
          Text {
            anchors.left: bars.right
            anchors.leftMargin: Style.space(12)
            anchors.right: side.left
            anchors.rightMargin: Style.space(12)
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
            text: entry.modelData.ssid
            color: page.ink
            font.family: page.uiFont
            font.pixelSize: Style.font.body
            font.weight: entry.asking ? Font.DemiBold : Font.Normal
          }
          Row {
            id: side
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: Style.space(12)
            Text {
              visible: entry.note !== ""
              anchors.verticalCenter: parent.verticalCenter
              textFormat: Text.PlainText
              text: entry.note
              color: page.failed === entry.modelData.ssid ? Commons.Color.urgent : page.ink
              opacity: page.failed === entry.modelData.ssid ? 1 : 0.78
              font.family: page.uiFont
              font.pixelSize: Style.font.body
            }
            Item {
              width: Style.space(44)
              height: Style.space(20)
              anchors.verticalCenter: parent.verticalCenter
              Icon {
                visible: entry.modelData.secure
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                name: "lock"
                size: Style.space(16)
                color: page.ink
                opacity: T.secondary
                Accessible.role: Accessible.Graphic
                Accessible.name: page.t("wifi.secured")
              }
              Text {
                visible: !entry.modelData.secure
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                textFormat: Text.PlainText
                text: page.t("wifi.open")
                color: page.ink
                opacity: T.secondary
                font.family: page.uiFont
                font.pixelSize: Style.font.body
              }
            }
            Text {
              width: Style.space(60)
              anchors.verticalCenter: parent.verticalCenter
              horizontalAlignment: Text.AlignRight
              textFormat: Text.PlainText
              text: page.scanInfo.bands[entry.modelData.ssid] || ""
              color: page.ink
              opacity: T.secondary
              font.family: Style.font.family
              font.pixelSize: Style.font.body
              font.features: { "tnum": 1 }
            }
          }
          MouseArea {
            id: rowArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: page.choose(entry.modelData)
          }
        }

        // The password field opens under the row; the user types it.
        Item {
          visible: entry.asking
          width: parent.width
          height: Style.space(50)
          Hairline {}
          Row {
            x: Style.space(26)
            y: Style.space(2)
            width: parent.width - x
            spacing: Style.space(10)
            TextField {
              id: passField
              width: parent.width - cancel.width - join.width - parent.spacing * 2
              height: Style.space(34)
              anchors.verticalCenter: parent.verticalCenter
              password: !page.reveal
              rightPadding: Style.space(36)
              placeholderText: page.t("wifi.password")
              text: entry.asking ? page.secret : ""
              onTextChanged: if (entry.asking) page.secret = text
              onAccepted: page.connectWith(entry.modelData.ssid, page.secret)
              Keys.onEscapePressed: page.prompt = ""
              onVisibleChanged: if (visible) Qt.callLater(forceActiveFocus); else text = ""
              Component.onCompleted: if (visible) Qt.callLater(forceActiveFocus)
              Ghost {
                anchors.right: parent.right
                anchors.rightMargin: Style.space(2)
                anchors.verticalCenter: parent.verticalCenter
                icon: page.reveal ? "eyeoff" : "eye"
                tooltipText: page.reveal ? page.t("wifi.hidePassword") : page.t("wifi.showPassword")
                onClicked: page.reveal = !page.reveal
              }
            }
            Button {
              focusable: true
              fontFamily: page.uiFont
              id: cancel
              anchors.verticalCenter: parent.verticalCenter
              text: page.t("common.cancel")
              bordered: true
              onClicked: page.prompt = ""
            }
            AccentButton {
              id: join
              anchors.verticalCenter: parent.verticalCenter
              text: page.t("wifi.connect")
              font: page.uiFont
              enabled: page.secret !== ""
              onClicked: page.connectWith(entry.modelData.ssid, page.secret)
            }
          }
        }
      }
    }
  }

  // Saved networks, the hotspot, and connecting on its own.
  Rectangle {
    visible: page.radioOn && !!page.device
    width: parent.width
    height: group.implicitHeight
    color: "transparent"
    radius: Style.cornerRadius
    border.width: 1
    border.color: Commons.Util.alpha(page.ink, T.hairline)
    Column {
      id: group
      x: Style.space(14)
      width: parent.width - Style.space(28)

      Line {
        Text {
          anchors.left: parent.left
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: page.t("wifi.savedNets")
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
          Text {
            anchors.left: parent.right
            anchors.leftMargin: Style.space(6)
            anchors.baseline: parent.baseline
            textFormat: Text.PlainText
            text: "· " + page.saved.nets.length
            color: page.ink
            opacity: T.secondary
            font.family: Style.font.family
            font.pixelSize: Style.font.body
            font.features: { "tnum": 1 }
          }
        }
        Ghost {
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          label: page.t("wifi.manage")
          icon: "chev"
          trailing: true
          turn: page.showSaved ? 90 : 0
          onClicked: page.showSaved = !page.showSaved
        }
      }

      Line {
        visible: page.showSaved && page.saved.nets.length === 0
        divider: true
        Text {
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          wrapMode: Text.Wrap
          textFormat: Text.PlainText
          text: page.t("wifi.noSaved")
          color: page.ink
          opacity: T.secondary
          font.family: page.uiFont
          font.pixelSize: Style.font.body
        }
      }
      Repeater {
        model: page.showSaved ? page.saved.nets : []
        ListRow {
          id: savedLine
          required property var modelData
          divider: true
          title: modelData.name
          note: modelData.active ? page.t("wifi.connected") : ""
          Button {
            focusable: true
            fontFamily: page.uiFont
            anchors.verticalCenter: parent.verticalCenter
            text: page.t("wifi.forget")
            bordered: true
            onClicked: page.forget(savedLine.modelData)
          }
        }
      }

      Line {
        divider: true
        Text {
          anchors.left: parent.left
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: page.t("wifi.hotspot")
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
          Text {
            anchors.left: parent.right
            anchors.leftMargin: Style.space(6)
            anchors.baseline: parent.baseline
            textFormat: Text.PlainText
            text: "· " + page.t("wifi.hotspotHint")
            color: page.ink
            opacity: T.secondary
            font.family: page.uiFont
            font.pixelSize: Style.font.body
          }
        }
        Switch {
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          checked: page.hotspotOn
          busy: act.running
          onToggled: page.toggleHotspot()
        }
      }
      Line {
        visible: page.hotspotOn
        divider: true
        Row {
          anchors.left: parent.left
          anchors.leftMargin: Style.space(14)
          anchors.verticalCenter: parent.verticalCenter
          spacing: Style.space(8)
          Fact { text: page.t("wifi.hotspotName"); dim: true }
          Fact { text: page.hotspotName; mono: true }
          Item { width: Style.space(16); height: 1 }
          Fact { text: page.t("wifi.hotspotKey"); dim: true }
          Fact { text: page.showKey && page.hotspotKey ? page.hotspotKey : "••••••••"; mono: true }
          Ghost {
            anchors.verticalCenter: parent.verticalCenter
            icon: page.showKey ? "eyeoff" : "eye"
            tooltipText: page.showKey ? page.t("wifi.hidePassword") : page.t("wifi.showPassword")
            onClicked: {
              page.showKey = !page.showKey
              page.hotspotKey = ""
              if (page.showKey) hsKey.running = true
            }
          }
        }
      }

      Line {
        divider: true
        Text {
          anchors.left: parent.left
          anchors.verticalCenter: parent.verticalCenter
          textFormat: Text.PlainText
          text: page.t("wifi.autoconnect")
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
        }
        Switch {
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          enabled: page.saved.nets.length > 0
          checked: WifiModel.allAuto(page.saved.nets)
          busy: act.running
          onToggled: page.setAutoconnect(!checked)
        }
      }
    }
  }

  // Four signal bars, 3 px wide, as in the sketch.
  component Bars: Row {
    property int level: 0
    spacing: Style.space(2)
    height: Style.space(14)
    Repeater {
      model: 4
      Rectangle {
        required property int index
        anchors.bottom: parent.bottom
        width: 3
        height: Style.space(5 + index * 3)
        radius: 1
        color: page.ink
        opacity: index < parent.level ? 0.95 : 0.25
      }
    }
  }

  // The sketch keeps the page's 14 px gap under a bare list's title; Box gives 8.
  component Gap: Item { width: 1; height: Style.space(6) }


  // One 38 px row of the saved/hotspot group, with a hairline above when it follows another.
  component Line: Item {
    property bool divider: false
    width: parent ? parent.width : 0
    height: Style.space(38)
    Hairline { visible: parent.divider }
  }

  component Fact: Text {
    property bool dim: false
    property bool mono: false
    anchors.verticalCenter: parent ? parent.verticalCenter : undefined
    textFormat: Text.PlainText
    color: page.ink
    opacity: dim ? 0.78 : 1
    font.family: mono ? Style.font.family : page.uiFont
    font.pixelSize: Style.font.body
  }

}
