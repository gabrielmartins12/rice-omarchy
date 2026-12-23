import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model

// Tasks: click the dot to check, × to delete, Enter in the field to add.
Card {
  id: todo
  readonly property var items: desk ? desk.todos : []
  readonly property int pending: items.filter(function(i) { return !i.done }).length

  Item {
    width: parent.width
    height: Style.space(24)
    Text {
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: todo.t("todo.title")
      color: Commons.Color.foreground
      font.family: todo.desk ? todo.desk.uiFont : Style.font.family
      font.pixelSize: Style.font.subtitle
      font.weight: Font.DemiBold
    }
    Text {
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      visible: todo.pending > 0
      textFormat: Text.PlainText
      text: todo.t("todo.left").arg(todo.pending)
      color: Commons.Color.foreground
      opacity: 0.78
      font.family: todo.desk ? todo.desk.uiFont : Style.font.family
      font.pixelSize: Style.font.bodySmall
      font.features: { "tnum": 1 }
    }
  }

  Text {
    visible: todo.items.length === 0
    textFormat: Text.PlainText
    text: todo.t("todo.empty")
    color: Commons.Color.foreground
    opacity: 0.78
    font.family: todo.desk ? todo.desk.uiFont : Style.font.family
    font.pixelSize: Style.font.body
  }

  Repeater {
    model: todo.items

    Item {
      id: row
      required property var modelData
      width: todo.width - todo.pad * 2
      height: Style.space(28)

      HoverHandler { id: rowHover }

      Rectangle {
        id: check
        anchors.verticalCenter: parent.verticalCenter
        width: Style.space(16); height: Style.space(16); radius: Style.space(8)
        color: row.modelData.done ? Commons.Color.accent : "transparent"
        border.width: row.modelData.done ? 0 : 1.5
        border.color: Commons.Util.alpha(Commons.Color.foreground, 0.5)
        Text {
          anchors.centerIn: parent
          visible: row.modelData.done
          textFormat: Text.PlainText
          text: "✓"
          color: Commons.Color.background
          font.pixelSize: 11
          font.weight: Font.Bold
        }
        MouseArea {
          anchors.fill: parent
          anchors.margins: -6
          cursorShape: Qt.PointingHandCursor
          onClicked: todo.desk.saveTodos(Model.toggleTodo(todo.items, row.modelData.id))
        }
      }

      Text {
        anchors.left: check.right
        anchors.leftMargin: Style.space(10)
        anchors.right: remove.left
        anchors.rightMargin: Style.space(6)
        anchors.verticalCenter: parent.verticalCenter
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: row.modelData.text
        color: Commons.Color.foreground
        opacity: row.modelData.done ? 0.45 : 1
        font.strikeout: row.modelData.done
        font.family: todo.desk ? todo.desk.uiFont : Style.font.family
        font.pixelSize: Style.font.body
      }

      Text {
        id: remove
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        opacity: rowHover.hovered ? 0.8 : 0
        textFormat: Text.PlainText
        text: "×"
        color: Commons.Color.foreground
        font.pixelSize: Style.font.subtitle
        Accessible.name: todo.t("todo.delete")
        MouseArea {
          anchors.fill: parent
          anchors.margins: -6
          enabled: rowHover.hovered
          cursorShape: Qt.PointingHandCursor
          onClicked: todo.desk.saveTodos(Model.removeTodo(todo.items, row.modelData.id))
        }
      }
    }
  }

  Text {
    visible: !!todo.desk && todo.desk.todoReadError
    width: parent.width
    wrapMode: Text.Wrap
    textFormat: Text.PlainText
    text: todo.t("todo.readonly")
    color: Commons.Color.urgent
    font.family: todo.desk ? todo.desk.uiFont : Style.font.family
    font.pixelSize: Style.font.bodySmall
  }

  TextField {
    id: field
    width: parent.width
    placeholderText: todo.t("todo.placeholder")
    onAccepted: {
      todo.desk.saveTodos(Model.addTodo(todo.items, text, Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36)))
      text = ""
    }
    Keys.onEscapePressed: { text = ""; focus = false }
  }
}
