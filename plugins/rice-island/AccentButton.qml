import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Tokens.js" as T

// The one primary action of a page: filled with the world's accent. With only
// `icon` set it is a 32 px square (play, send).
Rectangle {
  id: button
  property string text: ""
  property string icon: ""
  property string font: Style.font.family
  property string tooltip: ""
  signal clicked()
  readonly property color fill: Commons.Color.accent
  // Dark ink on light accents, white on dark ones (noren's seal red).
  readonly property color onFill: (0.2126 * fill.r + 0.7152 * fill.g + 0.0722 * fill.b) > 0.5 ? Commons.Color.pick("rice.island", Commons.Color.background) : "#FFFFFF"
  implicitHeight: Style.space(32)
  implicitWidth: text ? label.implicitWidth + (icon ? Style.space(22) : 0) + Style.space(24) : implicitHeight
  radius: Style.cornerRadius
  color: !enabled ? Commons.Util.alpha(fill, T.disabled) : area.pressed ? Qt.darker(fill, 1.15) : area.containsMouse ? Qt.lighter(fill, 1.08) : fill
  Accessible.role: Accessible.Button
  activeFocusOnTab: true
  Keys.onReturnPressed: if (enabled) clicked()
  Keys.onEnterPressed: if (enabled) clicked()
  Keys.onSpacePressed: if (enabled) clicked()
  FocusRing {}
  Accessible.name: text || tooltip
  Row {
    anchors.centerIn: parent
    spacing: Style.space(6)
    Icon { visible: button.icon !== ""; anchors.verticalCenter: parent.verticalCenter; name: button.icon; color: button.onFill; size: Style.space(16) }
    Text {
      id: label
      visible: button.text !== ""
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: button.text
      color: button.onFill
      font.family: button.font
      font.pixelSize: Style.font.body
      font.weight: Font.DemiBold
    }
  }
  MouseArea {
    id: area
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: button.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: if (button.enabled) button.clicked()
  }
}
