import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Tokens.js" as T

// A quiet action with an icon and, usually, a label (Procurar, Gerenciar).
// The icon can spin while something runs, sit after the label, or turn (a chevron).
Button {
  id: ghost
  property string icon: ""
  property string label: ""
  property bool trailing: false
  property bool spinning: false
  property real turn: 0
  implicitWidth: label !== "" ? ghostRow.implicitWidth + Style.space(24) : implicitHeight
  implicitHeight: Style.space(32)
  focusable: true
  opacity: enabled ? 1 : T.disabled
  Accessible.role: Accessible.Button
  Accessible.name: label || tooltipText
  Row {
    id: ghostRow
    anchors.centerIn: parent
    spacing: Style.space(6)
    layoutDirection: ghost.trailing ? Qt.RightToLeft : Qt.LeftToRight
    Icon {
      property real spinAngle: 0
      anchors.verticalCenter: parent.verticalCenter
      name: ghost.icon
      size: Style.space(16)
      rotation: ghost.spinning ? spinAngle : ghost.turn
      NumberAnimation on spinAngle {
        running: ghost.spinning && ghost.visible && !Style.reduceMotion
        from: 0; to: 360; duration: 900; loops: Animation.Infinite
      }
    }
    Text {
      visible: ghost.label !== ""
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: ghost.label
      color: Commons.Color.foreground
      font.family: Commons.Color.pick("rice.ui-font", Style.font.family)
      font.pixelSize: Style.font.body
    }
  }
}
