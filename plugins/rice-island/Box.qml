import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Tokens.js" as T

// A block of a page, as in the sketch: an optional title line (with actions at
// its right) above a group with a 1 px hairline. `framed: false` keeps the rows
// but drops the hairline and its padding (lists like "Redes por perto").
Column {
  id: box
  default property alias content: inner.data
  property alias spacing: inner.spacing
  property string title: ""
  property string detail: ""
  property alias actions: actionRow.data
  property string font: Style.font.family
  property bool framed: true
  width: parent ? parent.width : 0
  readonly property color ink: Commons.Color.foreground

  Item {
    id: head
    visible: box.title !== "" || actionRow.children.length > 0
    width: box.width
    height: visible ? Math.max(Style.space(22), actionRow.implicitHeight) + Style.space(8) : 0
    Row {
      anchors.left: parent.left
      anchors.right: actionRow.left
      anchors.rightMargin: Style.space(10)
      anchors.top: parent.top
      anchors.topMargin: Math.max(0, (Math.max(Style.space(22), actionRow.implicitHeight) - heading.implicitHeight) / 2)
      spacing: Style.space(8)
      clip: true
      Text {
        id: heading
        textFormat: Text.PlainText
        text: box.title
        color: box.ink
        font.family: box.font
        font.pixelSize: Style.font.title
        font.weight: Font.DemiBold
      }
      Text {
        visible: box.detail !== ""
        anchors.baseline: heading.baseline
        textFormat: Text.PlainText
        text: "· " + box.detail
        color: box.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
    }
    Row {
      id: actionRow
      anchors.right: parent.right
      anchors.top: parent.top
      spacing: Style.space(8)
    }
  }

  Rectangle {
    width: box.width
    implicitHeight: inner.implicitHeight + (box.framed ? Style.space(24) : 0)
    height: implicitHeight
    color: "transparent"
    radius: Style.cornerRadius
    border.width: box.framed ? 1 : 0
    border.color: Commons.Util.alpha(box.ink, T.hairline)
    Column {
      id: inner
      x: box.framed ? Style.space(14) : 0
      y: box.framed ? Style.space(12) : 0
      width: parent.width - (box.framed ? Style.space(28) : 0)
      spacing: Style.space(8)
    }
  }
}
