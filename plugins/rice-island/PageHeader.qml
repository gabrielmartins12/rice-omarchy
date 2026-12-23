import QtQuick
import qs.Commons
import qs.Commons as Commons

// A page's title on the left and its actions on the right.
Item {
  id: header
  property string title: ""
  property string font: Style.font.family
  default property alias actions: actionRow.data
  width: parent ? parent.width : 0
  height: Math.max(Style.space(34), actionRow.implicitHeight)

  Text {
    anchors.left: parent.left
    anchors.right: actionRow.left
    anchors.rightMargin: Style.space(10)
    anchors.verticalCenter: parent.verticalCenter
    elide: Text.ElideRight
    textFormat: Text.PlainText
    text: header.title
    color: Commons.Color.foreground
    font.family: header.font
    font.pixelSize: Math.round(Style.font.heading * 1.25)
    font.weight: Font.DemiBold
  }
  Row {
    id: actionRow
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    spacing: Style.space(8)
  }
}
