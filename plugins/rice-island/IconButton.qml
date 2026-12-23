import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Tokens.js" as T

// An outlined button with an icon before its label: a secondary action of a page.
Button {
  id: iconButton
  property string icon: ""
  readonly property real iconRoom: Style.space(16) + Style.spacing.controlGap
  bordered: true
  focusable: true
  leftAlign: true
  leftPadding: horizontalPadding + iconRoom
  width: implicitWidth + iconRoom
  fontFamily: Commons.Color.pick("rice.ui-font", Style.font.family)
  opacity: enabled ? 1 : T.disabled
  Icon {
    x: iconButton._reservedBorderLeft + iconButton.horizontalPadding
    anchors.verticalCenter: parent.verticalCenter
    name: iconButton.icon
    color: iconButton.foreground
    size: Style.space(16)
  }
}
