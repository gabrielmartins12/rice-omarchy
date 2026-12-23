import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages
import "Tokens.js" as T

// Notifications: do-not-disturb and the last 24 hours, read from Omarchy's own
// history file (it keeps up to 100). Omarchy offers no way to delete entries,
// so the list is read-only; "close the ones on screen" dismisses the toasts.
Page {
  id: page

  property bool dnd: false
  property var entries: []
  readonly property var view: Pages.historyView(entries, Date.now(), 0)

  FileView {
    path: Quickshell.env("HOME") + "/.local/state/omarchy/notifications/history.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: { try { var list = JSON.parse(text()); page.entries = Array.isArray(list) ? list : [] } catch (e) { page.entries = [] } }
    onLoadFailed: page.entries = []
  }
  Process {
    id: readDnd
    command: ["omarchy-shell", "notifications", "isDnd"]
    stdout: StdioCollector { onStreamFinished: page.dnd = text.trim() === "on" }
  }
  Timer { id: rereadLater; interval: 500; onTriggered: readDnd.running = true }
  // Looking at this page marks everything as seen for the rail's count.
  onLiveChanged: if (live) { readDnd.running = true; if (island) island.avisosSeen = Date.now() }
  Component.onCompleted: { readDnd.running = true; if (live && island) island.avisosSeen = Date.now() }
  function flipDnd() {
    dnd = !dnd
    Quickshell.execDetached(["omarchy-shell", "notifications", "setDnd", dnd ? "on" : "off"])
    rereadLater.restart()
  }

  PageHeader {
    title: page.t("page.avisos")
    font: page.uiFont
    Button {
      focusable: true
      fontFamily: page.uiFont
      text: page.t("avisos.closeShown")
      bordered: true
      onClicked: Quickshell.execDetached(["omarchy-shell", "notifications", "dismissAll"])
    }
  }

  // Do not disturb: the row and the switch both flip it.
  Box {
    font: page.uiFont
    Item {
      width: parent.width
      height: Math.max(Style.space(40), dndWords.implicitHeight)
      Accessible.role: Accessible.CheckBox
      Accessible.name: page.t("avisos.dnd")
      Accessible.checked: page.dnd
      MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.flipDnd() }
      Icon {
        id: dndIcon
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        name: "belloff"
        color: page.ink
        size: Style.space(16)
      }
      Column {
        id: dndWords
        anchors.left: dndIcon.right
        anchors.leftMargin: Style.space(12)
        anchors.right: dndSwitch.left
        anchors.rightMargin: Style.space(12)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(2)
        Text {
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.t("avisos.dnd")
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
          font.weight: Font.DemiBold
        }
        Text {
          width: parent.width
          wrapMode: Text.Wrap
          textFormat: Text.PlainText
          text: page.t("avisos.dndHint")
          color: page.ink
          opacity: T.secondary
          font.family: Style.font.family
          font.pixelSize: Style.font.bodySmall
        }
      }
      Switch {
        id: dndSwitch
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        checked: page.dnd
        onToggled: page.flipDnd()
      }
    }
  }

  Box {
    title: page.t("avisos.history")
    font: page.uiFont
    spacing: 0
    Row {
      visible: page.view.rows.length === 0
      spacing: Style.space(10)
      Icon { anchors.verticalCenter: parent.verticalCenter; name: "bell"; color: page.ink; opacity: 0.55; size: Style.space(16) }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.t("avisos.empty")
        color: page.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.body
      }
    }
    Repeater {
      model: page.view.rows
      ListRow {
        required property var modelData
        required property int index
        divider: index > 0
        strong: true
        title: modelData.app ? modelData.app + " · " + modelData.summary : modelData.summary
        detail: modelData.body
        value: modelData.time
      }
    }
  }
}
