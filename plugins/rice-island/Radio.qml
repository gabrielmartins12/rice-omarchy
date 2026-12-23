import QtQuick
import qs.Commons
import qs.Commons as Commons

// A round choice mark: a ring, filled with the accent when chosen.
Rectangle {
  property bool checked: false
  width: Style.space(16)
  height: width
  radius: width / 2
  color: checked ? Commons.Color.accent : "transparent"
  border.width: checked ? Style.space(4.5) : 1.5
  border.color: checked ? Commons.Color.pick("rice.island", Commons.Color.background) : Commons.Util.alpha(Commons.Color.foreground, 0.45)
  Rectangle {
    visible: parent.checked
    anchors.fill: parent
    radius: width / 2
    color: "transparent"
    border.width: 1.5
    border.color: Commons.Color.accent
  }
}
