import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
import "Shapes.js" as Shapes

// A new bot, or one of the team being changed (`editing`): name, colour, a furry shape, eyes you drag
// into place, the agent and its model, the most it may do, and the agent's
// login in a terminal. Save writes it through `rice-bot add`, all or nothing.
Column {
  id: form
  property var island: null
  property var strings: null
  signal done()

  readonly property string riceBin: Quickshell.env("HOME") + "/.config/omarchy/rice/bin/"
  readonly property string uiFont: island ? island.uiFont : Style.font.family
  readonly property var palette: ["#D97757", "#7DA7F5", "#5FC49A", "#8B7BE0", "#B08860", "#E0A040", "#E06C8C", "#4FB3BF"]
  property string name: ""
  property string color: palette[3]
  property string agent: "claude"
  property string model: ""
  property string permissions: "ler"
  property string shape: "circle"
  property var eyes: Object.assign({ style: "sparkle", color: "#2B1E19" }, Shapes.eyes("circle"))
  property var models: []
  property string message: ""
  // Set to a bot of the team to change it instead of adding one.
  property var editing: null
  property string lookBefore: ""
  function look() { return JSON.stringify([form.color, form.shape, form.eyes.style, form.eyes.left, form.eyes.right]) }
  onEditingChanged: if (editing) {
    nameField.text = editing.name
    form.color = editing.color
    form.agent = editing.agent
    form.permissions = editing.permissions
    if (editing.shape) form.shape = editing.shape
    if (editing.eyes) form.eyes = Object.assign({}, editing.eyes)
    form.model = editing.model || ""
    modelField.text = form.model
    if (form.agent === "opencode") modelList.running = true
    form.lookBefore = look()
  }
  spacing: Style.space(16)

  function t(key) { return strings ? strings.t(key) : "" }
  // The eyes sit on a white eyeball, so they take a dark tone of the bot's
  // colour; the cat's iris keeps the colour itself around its dark pupil.
  function eyesFor() {
    return Object.assign({}, form.eyes, form.eyes.style === "cat"
      ? { color: form.color, accent: Shapes.tone(form.color, -0.45) }
      : { color: Shapes.tone(form.color, -0.6), accent: Shapes.tone(form.color, -0.15) })
  }
  function setEye(side, x, y) {
    var next = Object.assign({}, form.eyes)
    next[side] = [Math.max(0, Math.min(1, x)), Math.max(0, Math.min(1, y))]
    form.eyes = next
  }
  function save() {
    if (!form.name.trim() || saver.running) { form.message = form.t("form.missing"); return }
    var bot = { name: form.name.trim(), agent: form.agent, model: form.model, permissions: form.permissions }
    // A bot being changed keeps its hand-picked look unless the look was touched here.
    if (!form.editing || form.look() !== form.lookBefore)
      Object.assign(bot, { color: form.color, shape: form.shape, eyes: form.eyesFor() })
    saver.command = form.editing ? [form.riceBin + "rice-bot", "edit", form.editing.id] : [form.riceBin + "rice-bot", "add"]
    saver.payload = JSON.stringify(bot)
    saver.running = true
  }

  // The small bold caption every field carries, the same one the Dropdown draws over itself.
  component FieldLabel: Text {
    textFormat: Text.PlainText
    color: Qt.darker(Commons.Color.foreground, 1.4)
    font.family: form.uiFont
    font.pixelSize: Style.font.caption
    font.bold: true
  }

  Row {
    width: parent.width
    spacing: Style.space(24)

    // The face, big, with the two eyes as handles; the line under it says they move.
    Column {
      id: faceColumn
      width: Style.space(176)
      spacing: Style.space(6)
      Item {
        id: stage
        width: parent.width
        height: width
        BotFace {
          id: preview
          anchors.fill: parent
          size: parent.width
          frozen: true
          state: "working"
          bot: ({ shape: form.shape, color: form.color, eyes: form.eyesFor() })
        }
        Repeater {
          model: ["left", "right"]
          Rectangle {
            required property string modelData
            readonly property var spot: form.eyes[modelData]
            width: Style.space(22)
            height: width
            radius: width / 2
            x: spot[0] * stage.width - width / 2
            y: spot[1] * stage.height - height / 2
            color: "transparent"
            border.width: 1
            border.color: Commons.Util.alpha(Commons.Color.foreground, drag.containsMouse || drag.pressed ? 0.9 : 0.35)
            MouseArea {
              id: drag
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.SizeAllCursor
              onPositionChanged: function(mouse) {
                if (!pressed) return
                var p = mapToItem(stage, mouse.x, mouse.y)
                form.setEye(parent.modelData, p.x / stage.width, p.y / stage.height)
              }
            }
          }
        }
      }
      Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        textFormat: Text.PlainText
        text: form.t("form.dragEyes")
        color: Qt.darker(Commons.Color.foreground, 1.4)
        font.family: form.uiFont
        font.pixelSize: Style.font.caption
      }
    }

    // Two groups: who the bot is and how it looks, then what runs it and how far it may go.
    Column {
      width: parent.width - faceColumn.width - Style.space(24)
      spacing: Style.space(20)

      Column {
        width: parent.width
        spacing: Style.space(12)

        Column {
          width: parent.width
          spacing: Style.spacing.labelGap
          FieldLabel { text: form.t("form.name") }
          TextField {
            id: nameField
            width: parent.width
            height: agentPick.rowHeight  // same height as the dropdowns
            placeholderText: form.t("form.namePlaceholder")
            font.family: form.uiFont
            onTextChanged: form.name = text
          }
        }

        Column {
          spacing: Style.spacing.labelGap
          FieldLabel { text: form.t("form.color") }
          Row {
            spacing: Style.space(4)
            Repeater {
              model: form.palette
              // A ring with a gap around the picked colour; a faint one under the pointer.
              Rectangle {
                id: swatch
                required property string modelData
                readonly property bool picked: form.color === modelData
                width: Style.space(30)
                height: width
                radius: width / 2
                color: "transparent"
                border.width: picked || swatchHover.containsMouse ? 2 : 0
                border.color: Commons.Util.alpha(Commons.Color.foreground, picked ? 0.9 : 0.3)
                Rectangle {
                  anchors.centerIn: parent
                  width: Style.space(22)
                  height: width
                  radius: width / 2
                  color: swatch.modelData
                }
                MouseArea {
                  id: swatchHover
                  anchors.fill: parent
                  hoverEnabled: true
                  cursorShape: Qt.PointingHandCursor
                  onClicked: form.color = swatch.modelData
                }
              }
            }
          }
        }

        // The body: one furry shape; picking one puts the eyes where its face is.
        Column {
          spacing: Style.spacing.labelGap
          FieldLabel { text: form.t("form.body") }
          Row {
            spacing: Style.space(4)
            Repeater {
              model: Shapes.SHAPES
              Rectangle {
                id: option
                required property string modelData
                readonly property bool picked: form.shape === modelData
                width: Style.space(36)
                height: width
                radius: Style.cornerRadius
                color: picked ? Commons.Util.alpha(Commons.Color.foreground, 0.1)
                     : pick.containsMouse ? Commons.Util.alpha(Commons.Color.foreground, 0.05) : "transparent"
                Canvas {
                  anchors.centerIn: parent
                  width: Style.space(28)
                  height: width
                  opacity: option.picked || pick.containsMouse ? 1 : 0.55
                  property string tint: form.color
                  onPaint: Shapes.paint(getContext("2d"), option.modelData, tint, width)
                  onTintChanged: requestPaint()
                  onWidthChanged: requestPaint()
                }
                MouseArea {
                  id: pick
                  anchors.fill: parent
                  hoverEnabled: true
                  cursorShape: Qt.PointingHandCursor
                  onClicked: { form.shape = option.modelData; form.eyes = Object.assign({}, form.eyes, Shapes.eyes(option.modelData)) }
                }
              }
            }
          }
        }

        Dropdown {
          width: parent.width
          label: form.t("form.eyes")
          value: form.eyes.style
          options: ["sparkle", "cat", "button", "led", "glow", "shiny", "dots", "arcs", "pills"].map(function(s) {
            return { value: s, label: form.t("form.eyes." + s) }
          })
          onChanged: function(value) { form.eyes = Object.assign({}, form.eyes, { style: value }) }
        }
      }

      Column {
        width: parent.width
        spacing: Style.space(12)

        Row {
          width: parent.width
          spacing: Style.space(8)
          Dropdown {
            id: agentPick
            width: (parent.width - Style.space(8)) / 2
            label: form.t("form.agent")
            value: form.agent
            options: Model.agentOptions()
            onChanged: function(value) { form.agent = value; form.model = ""; modelField.text = ""; if (value === "opencode") modelList.running = true }
          }
          Dropdown {
            visible: form.agent === "opencode"
            width: (parent.width - Style.space(8)) / 2
            label: form.t("form.model")
            value: form.model
            options: form.models.map(function(m) { return { value: m, label: m } })
            onChanged: function(value) { form.model = value }
          }
          Column {
            visible: form.agent !== "opencode"
            width: (parent.width - Style.space(8)) / 2
            spacing: Style.spacing.labelGap
            FieldLabel { text: form.t("form.model") }
            TextField {
              id: modelField
              width: parent.width
              height: agentPick.rowHeight
              placeholderText: form.t("form.modelOptional")
              font.family: form.uiFont
              onTextChanged: form.model = text
            }
          }
        }

        Dropdown {
          width: (parent.width - Style.space(8)) / 2
          label: form.t("form.profile")
          value: form.permissions
          options: [{ value: "ler", label: form.t("form.profile.ler") }, { value: "editar", label: form.t("form.profile.editar") },
                    { value: "editar+comandos", label: form.t("form.profile.comandos") }]
          onChanged: function(value) { form.permissions = value }
        }
      }
    }
  }

  Note {
    visible: form.message !== ""
    error: true
    maximumLineCount: 3
    text: form.message
  }

  // The agent's own sign-in sits with the quiet actions; save is the one accent.
  Item {
    width: parent.width
    height: saveButton.implicitHeight
    Button {
      anchors.left: parent.left
      anchors.leftMargin: faceColumn.width + Style.space(24)  // its edge on the fields' edge
      focusable: true
      height: Style.space(32)
      text: Model.put(form.t("form.login"), Model.agentLook(form.agent).name)
      fontFamily: form.uiFont
      bordered: true
      onClicked: Quickshell.execDetached(Model.loginCommand(form.agent))
    }
    Row {
      anchors.right: parent.right
      spacing: Style.space(8)
      Button {
        focusable: true
        height: Style.space(32)
        text: form.t("form.cancel")
        fontFamily: form.uiFont
        bordered: true
        onClicked: form.done()
      }
      AccentButton {
        id: saveButton
        text: form.t(form.editing ? "form.saveEdit" : "form.save")
        font: form.uiFont
        enabled: !saver.running
        onClicked: form.save()
      }
    }
  }

  Process {
    id: modelList
    command: ["opencode", "models"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: form.models = text.split("\n").map(function(l) { return l.trim() }).filter(function(l) { return l })
    }
  }

  Process {
    id: saver
    property string payload: ""
    command: [form.riceBin + "rice-bot", "add"]
    stdinEnabled: true
    stderr: StdioCollector { id: saveErr; waitForEnd: true }
    onStarted: { saver.write(saver.payload); saver.stdinEnabled = false }
    onExited: function(code) {
      if (code !== 0) { form.message = saveErr.text.trim() || form.t("form.saveFailed"); saver.stdinEnabled = true; return }
      if (form.island && form.island.agents) form.island.agents.reloadTeam()
      form.done()
    }
  }
}
