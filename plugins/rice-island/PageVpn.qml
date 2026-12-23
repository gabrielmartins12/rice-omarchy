import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
import "VpnModel.js" as VpnModel
import "Tokens.js" as T

// VPN: WireGuard and OpenVPN kept by NetworkManager, and Tailscale. Everything goes through
// `rice-vpn` (argv lists, JSON back). Secrets are typed here and handed over on stdin; the page
// only ever learns whether one is kept. What shows is what `rice-vpn lista` says, not what was asked.
Page {
  id: page

  readonly property string vpnBin: Quickshell.env("HOME") + "/.config/omarchy/rice/bin/rice-vpn"
  property var info: ({ vpns: [], tailscale: null })
  readonly property var rows: VpnModel.rows(page.info)
  readonly property var ts: page.info.tailscale
  readonly property string tsStep: VpnModel.tailscaleStep(page.ts)
  // The VPN whose fields are open, and those fields.
  property string opened: ""
  readonly property var openedRow: page.rows.filter(function(r) { return r.name === page.opened })[0] || null
  // A string, so a list refresh does not rebuild the fields under the owner's fingers.
  readonly property string openedKind: page.openedRow ? page.openedRow.kind : ""
  readonly property string openedLabel: page.openedRow ? page.openedRow.label : ""
  property var campos: ({})
  property string error: ""
  property string result: ""

  onLiveChanged: if (live) page.refresh(); else page.opened = ""
  onOpenedChanged: { page.campos = ({}); page.readFields() }
  Timer { interval: 10000; repeat: true; running: page.live; onTriggered: page.refresh() }
  // The island hears NetworkManager (nmcli monitor): a VPN switched anywhere shows here at once.
  Connections {
    target: page.island
    function onVpnOnChanged() { if (page.live) page.refresh() }
  }

  // The list only: the fields are read when a VPN opens and after each action (a timer would wipe typing).
  function refresh() { if (!lista.running) lista.running = true }
  function readFields() {
    if (!page.opened) return
    if (camposRun.running) { camposRun.again = true; return }  // read again once this one ends
    camposRun.forName = page.opened
    camposRun.running = true
  }
  function show(text) { page.error = ""; page.result = text; resultTimer.restart() }
  function fail(text) { page.error = text; page.reveal() }
  Timer { id: resultTimer; interval: 4000; onTriggered: page.result = "" }

  // One action at a time, in order; each answers {ok, erro}.
  property var queue: []
  function run(args, done) {
    page.queue = page.queue.concat([{ args: args, done: done || "" }])
    if (!act.running) page.next()
  }
  function next() {
    if (!page.queue.length) { page.refresh(); page.readFields(); return }
    act.job = page.queue[0]
    page.queue = page.queue.slice(1)
    act.command = [page.vpnBin].concat(act.job.args)
    act.running = true
  }
  function change(key, value) { page.run(["mudar", page.opened, key, value]) }
  function forget() {
    var name = page.opened
    page.island.confirm(Model.put(page.t("vpn.forgetAsk"), name), page.t("vpn.forget"), function() {
      page.opened = ""
      page.run(["esquecer", name], page.t("vpn.forgotten"))
    })
  }
  function giveSecret(key, value) {
    if (!value || secret.running) return
    secret.value = value
    secret.command = [page.vpnBin, "segredo", page.opened, key]
    secret.running = true
  }
  function pick() {
    page.island.close()  // the system file picker is a window: the island steps aside and comes back
    picker.running = true
  }

  Process {
    id: lista
    command: [page.vpnBin, "lista"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: { try { page.info = JSON.parse(text) } catch (e) {} }
    }
  }
  Process {
    id: camposRun
    property string forName: ""
    property bool again: false
    command: [page.vpnBin, "campos", camposRun.forName]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        if (camposRun.again || camposRun.forName !== page.opened) { camposRun.again = false; Qt.callLater(page.readFields); return }
        try { page.campos = JSON.parse(text) } catch (e) { page.campos = ({}) }
      }
    }
  }
  Process {
    id: act
    property var job: ({})
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var r = {}
        try { r = JSON.parse(text) } catch (e) { r = { ok: false, erro: text.trim() } }
        if (!r.ok) page.fail(r.erro || page.t("vpn.failed"))
        else if (r.igual) page.show(page.t("vpn.textSame"))
        else if (r.nome) page.show(Model.put(page.t("vpn.added"), r.nome))
        else if (act.job.done) page.show(act.job.done)
        else page.error = ""
      }
    }
    onExited: page.next()
  }
  // A secret goes on stdin, never in the command line.
  Process {
    id: secret
    property string value: ""
    stdinEnabled: true
    onStarted: { secret.write(secret.value + "\n"); secret.value = ""; secret.stdinEnabled = false }
    onExited: { secret.stdinEnabled = true; page.readFields() }
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var r = {}
        try { r = JSON.parse(text) } catch (e) {}
        if (r.ok) page.show(page.t("vpn.secretSaved")); else page.fail(r.erro || page.t("vpn.failed"))
      }
    }
  }
  Process {
    id: picker
    command: [Quickshell.env("HOME") + "/.config/omarchy/rice/bin/rice-anexo", "escolher"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        page.island.show("vpn")
        text.split("\n").filter(function(p) { return p }).forEach(function(p) { page.run(["importar", p]) })
      }
    }
  }
  Process {
    id: paste
    command: ["wl-paste", "--no-newline"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var kind = VpnModel.detectKind(text)
        if (!kind) { page.fail(page.t("vpn.unknownConf")); return }
        pasted.conf = text
        pasted.command = [page.vpnBin, "importar", "--texto", kind]
        pasted.running = true
      }
    }
  }
  Process {
    id: pasted
    property string conf: ""
    stdinEnabled: true
    onStarted: { pasted.write(pasted.conf); pasted.conf = ""; pasted.stdinEnabled = false }
    onExited: { pasted.stdinEnabled = true; page.refresh() }
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var r = {}
        try { r = JSON.parse(text) } catch (e) {}
        if (r.ok) page.show(Model.put(page.t("vpn.added"), r.nome)); else page.fail(r.erro || page.t("vpn.failed"))
      }
    }
  }

  PageHeader {
    title: page.t("page.vpn")
    font: page.uiFont
    Ghost { icon: "file"; label: page.t("vpn.pick"); onClicked: page.pick() }
    Ghost { icon: "plus"; label: page.t("vpn.paste"); onClicked: paste.running = true }
  }

  Note { visible: page.error !== ""; error: true; text: page.error }
  Note { visible: page.result !== "" && page.error === ""; text: page.result }

  // The list: each VPN with its switch; "Ajustar" opens its fields.
  Box {
    visible: !page.opened
    font: page.uiFont
    title: page.t("vpn.yours")
    Note { visible: !page.rows.length; text: page.t("vpn.empty") }
    Repeater {
      model: page.rows
      ListRow {
        id: vpnLine
        required property var modelData
        required property int index
        divider: index > 0
        icon: "lock"
        title: modelData.name
        strong: modelData.active
        note: modelData.active ? modelData.label + " · " + page.t("vpn.on") : modelData.label
        Button {
          anchors.verticalCenter: parent.verticalCenter
          focusable: true
          fontFamily: page.uiFont
          text: page.t("vpn.adjust")
          bordered: true
          onClicked: page.opened = vpnLine.modelData.name
        }
        Switch {
          anchors.verticalCenter: parent.verticalCenter
          checked: vpnLine.modelData.active
          busy: act.running
          onToggled: page.run([vpnLine.modelData.active ? "desligar" : "ligar", vpnLine.modelData.name])
        }
      }
    }
  }

  // One VPN's fields. Enter saves a field; a secret field never shows what is kept.
  Box {
    visible: !!page.opened
    font: page.uiFont
    title: page.opened
    detail: page.openedLabel
    actions: Ghost { icon: "chev"; turn: 180; label: page.t("vpn.back"); onClicked: page.opened = "" }
    Repeater {
      model: page.openedKind ? VpnModel.fieldRows(page.openedKind, page.campos, page.t) : []
      SettingRow {
        id: fieldRow
        required property var modelData
        required property int index
        divider: index > 0
        label: modelData.label
        font: page.uiFont
        TextField {
          width: parent.width
          height: Style.space(34)
          password: fieldRow.modelData.secret
          placeholderText: fieldRow.modelData.secret ? fieldRow.modelData.value + " · " + page.t("vpn.typeToChange") : ""
          text: fieldRow.modelData.secret ? "" : fieldRow.modelData.value
          onAccepted: {
            if (fieldRow.modelData.secret) { page.giveSecret(fieldRow.modelData.key, text); text = "" }
            else if (text !== fieldRow.modelData.value) page.change(fieldRow.modelData.key, text)
          }
          Keys.onEscapePressed: page.opened = ""
        }
      }
    }
    SwitchRow {
      divider: true
      label: page.t("vpn.autoconnect")
      hint: page.t("vpn.autoconnectHint")
      checked: !!page.campos.ligar_sozinha
      onToggled: page.change("ligar_sozinha", page.campos.ligar_sozinha ? "no" : "yes")
    }
    Row {
      spacing: Style.space(8)
      Ghost { icon: "edit"; label: page.t("vpn.editText"); onClicked: page.run(["editar", page.opened], page.t("vpn.done")) }
      Ghost { icon: "trash"; label: page.t("vpn.forget"); onClicked: page.forget() }
    }
  }

  // Tailscale: the step that is missing, or the network.
  Box {
    visible: !page.opened && !!page.ts
    font: page.uiFont
    title: "Tailscale"
    Note { visible: page.tsStep !== "" && page.tsStep !== "vpn.ts.entrar"; text: page.tsStep ? page.t(page.tsStep) : "" }
    // Login: the reason at the left, the one action at the right, like a Wi-Fi row.
    ListRow {
      visible: page.tsStep === "vpn.ts.entrar"
      icon: "cloud"
      title: page.t("vpn.ts.entrar")
      AccentButton {
        anchors.verticalCenter: parent.verticalCenter
        text: page.t("vpn.ts.login")
        font: page.uiFont
        onClicked: page.run(["tailscale", "entrar"], page.t("vpn.ts.browser"))
      }
    }
    TextEdit {
      visible: !!page.ts && (page.ts.falta === "servico" || page.ts.falta === "operador")
      width: parent.width
      readOnly: true
      selectByMouse: true
      textFormat: TextEdit.PlainText
      text: !page.ts ? "" : page.ts.falta === "servico" ? "sudo systemctl enable --now tailscaled"
                                                         : "sudo tailscale set --operator=$USER"
      color: page.ink
      selectionColor: Commons.Color.accent
      font.family: page.uiFont
      font.pixelSize: Style.font.body
    }
    SwitchRow {
      visible: page.tsStep === ""
      label: page.t("vpn.ts.on")
      checked: !!page.ts && page.ts.ligado
      onToggled: page.run(["tailscale", page.ts.ligado ? "desligar" : "ligar"])
    }
    SettingRow {
      visible: page.tsStep === "" && !!page.ts && page.ts.saidas.length > 0
      divider: true
      label: page.t("vpn.ts.exit")
      font: page.uiFont
      Picker {
        value: page.ts ? page.ts.saida : ""
        tip: page.t("vpn.ts.exit")
        options: [{ value: "", label: page.t("vpn.ts.exitNone") }].concat(
          (page.ts ? page.ts.saidas : []).map(function(n) { return { value: n, label: n } }))
        onChanged: function(v) { page.run(["tailscale", "saida", v || "-"]) }
      }
    }
    Repeater {
      model: page.tsStep === "" && page.ts ? page.ts.aparelhos : []
      ListRow {
        required property var modelData
        divider: true
        title: modelData.nome
        value: modelData.ip
        note: modelData.online ? page.t("vpn.ts.online") : page.t("vpn.ts.offline")
      }
    }
  }
}
