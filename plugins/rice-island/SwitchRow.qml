import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Tokens.js" as T

// A setting that is on or off: its name, an optional line that explains it, the switch.
Item {
  id: switchRow
  property string label: ""
  property string hint: ""
  property bool checked: false
  property bool divider: false
  readonly property string uiFont: Commons.Color.pick("rice.ui-font", Style.font.family)
  signal toggled()
  width: parent ? parent.width : 0
  height: Math.max(Style.space(38), words.implicitHeight + Style.space(12))
  Hairline { visible: switchRow.divider }
  Column {
    id: words
    anchors.left: parent.left
    anchors.right: toggle.left
    anchors.rightMargin: Style.space(12)
    anchors.verticalCenter: parent.verticalCenter
    spacing: Style.space(2)
    Text {
      width: parent.width
      elide: Text.ElideRight
      textFormat: Text.PlainText
      text: switchRow.label
      color: Commons.Color.foreground
      font.family: switchRow.uiFont
      font.pixelSize: Style.font.body
    }
    Text {
      visible: switchRow.hint !== ""
      width: parent.width
      wrapMode: Text.Wrap
      textFormat: Text.PlainText
      text: switchRow.hint
      color: Commons.Color.foreground
      opacity: T.secondary
      font.family: switchRow.uiFont
      font.pixelSize: Style.font.bodySmall
    }
  }
  Switch {
    id: toggle
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    checked: switchRow.checked
    Accessible.name: switchRow.label
    onToggled: switchRow.toggled()
  }
}
