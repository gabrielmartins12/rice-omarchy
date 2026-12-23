import QtQuick
import qs.Commons
import qs.Commons as Commons

// The mark of the control the keyboard is on. Put inside the control: it shows
// while its parent has the keyboard.
Rectangle {
  visible: parent && parent.activeFocus
  anchors.fill: parent
  anchors.margins: -Style.space(2)
  color: "transparent"
  radius: Style.cornerRadius
  border.width: 2
  border.color: Commons.Color.accent
}
