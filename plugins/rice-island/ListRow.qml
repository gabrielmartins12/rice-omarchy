import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Tokens.js" as T

// One row of a list: an optional icon, a title (with a quiet note beside it and
// an optional second line), a value in numerals at the right, and then whatever
// actions the row carries. 38 px, or taller when the second line needs it.
Item {
  id: row
  property bool divider: false
  property string icon: ""
  property string title: ""
  property bool strong: false
  property string note: ""
  property string detail: ""
  property string value: ""
  property bool strongValue: false
  default property alias actions: side.data
  readonly property string uiFont: Commons.Color.pick("rice.ui-font", Style.font.family)
  readonly property color ink: Commons.Color.foreground
  width: parent ? parent.width : 0
  height: Math.max(Style.space(38), words.implicitHeight + Style.space(row.detail !== "" ? 20 : 12))

  Hairline { visible: row.divider }
  Icon {
    id: kind
    visible: row.icon !== ""
    anchors.left: parent.left
    anchors.verticalCenter: parent.verticalCenter
    name: row.icon
    color: row.ink
    size: Style.space(16)
  }
  Column {
    id: words
    anchors.left: kind.visible ? kind.right : parent.left
    anchors.leftMargin: kind.visible ? Style.space(12) : 0
    anchors.right: side.left
    anchors.rightMargin: Style.space(12)
    anchors.verticalCenter: parent.verticalCenter
    spacing: Style.space(2)
    Row {
      width: parent.width
      spacing: Style.space(6)
      Text {
        id: name
        width: Math.min(implicitWidth, parent.width - (aside.visible ? Math.min(aside.implicitWidth, parent.width * 0.4) + parent.spacing : 0))
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: row.title
        color: row.ink
        font.family: row.uiFont
        font.pixelSize: Style.font.body
        font.weight: row.strong ? Font.DemiBold : Font.Normal
      }
      Text {
        id: aside
        visible: row.note !== ""
        anchors.baseline: name.baseline
        width: Math.min(implicitWidth, parent.width * 0.4)
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: "· " + row.note
        color: row.ink
        opacity: T.secondary
        font.family: row.uiFont
        font.pixelSize: Style.font.body
      }
    }
    Text {
      visible: row.detail !== ""
      width: parent.width
      wrapMode: Text.Wrap
      maximumLineCount: 2
      elide: Text.ElideRight
      textFormat: Text.PlainText
      text: row.detail
      color: row.ink
      opacity: T.secondary
      font.family: row.uiFont
      font.pixelSize: Style.font.bodySmall
    }
  }
  Row {
    id: side
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    spacing: Style.space(12)
    Text {
      visible: row.value !== ""
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: row.value
      color: row.ink
      opacity: row.strongValue ? 1 : T.secondary
      font.family: Style.font.family
      font.pixelSize: row.strongValue ? Style.font.body : Style.font.bodySmall
      font.weight: row.strongValue ? Font.DemiBold : Font.Normal
      font.features: { "tnum": 1 }
    }
  }
}
