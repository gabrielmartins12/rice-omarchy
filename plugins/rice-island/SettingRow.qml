import QtQuick
import qs.Commons
import qs.Commons as Commons

// A label on the left (110 px) and its control filling the rest.
Item {
  id: row
  property string label: ""
  property string font: Style.font.family
  default property alias control: slot.data
  // A hairline above, for rows that follow another row in the same group.
  property bool divider: false
  width: parent ? parent.width : 0
  implicitHeight: Math.max(Style.space(38), slot.childrenRect.height)

  Hairline { visible: row.divider }
  Text {
    id: name
    anchors.left: parent.left
    anchors.verticalCenter: parent.verticalCenter
    width: Style.space(110)
    elide: Text.ElideRight
    textFormat: Text.PlainText
    text: row.label
    color: Commons.Color.foreground
    font.family: row.font
    font.pixelSize: Style.font.body
  }
  Item {
    id: slot
    anchors.left: name.right
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    height: childrenRect.height
  }
}
