import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Pages.js" as Pages
import "Tokens.js" as T

// The list on the left of the island: one row per page, with the one value
// worth seeing at its right and a dot when a bot is waiting.
Rectangle {
  id: rail
  property var island: null
  property var strings: null
  property string current: ""
  property var values: ({})
  signal picked(string id)

  readonly property color ink: Commons.Color.foreground
  color: island ? island.rice("card", Commons.Color.background) : Commons.Color.background
  radius: Style.cornerRadius

  function t(key) { return strings ? strings.t(key) : "" }

  Column {
    anchors.fill: parent
    anchors.margins: Style.space(8)
    anchors.topMargin: Style.space(10)
    spacing: Style.space(2)

    Repeater {
      model: Pages.rail()

      Column {
        id: entry
        required property var modelData
        readonly property bool here: rail.current === modelData.id
        readonly property bool waiting: Pages.railWaiting(modelData.id, rail.values)
        width: parent.width

        Item {
          visible: entry.modelData.separator
          width: parent.width
          height: Style.space(13)
          PanelSeparator {
            anchors.verticalCenter: parent.verticalCenter
            x: Style.space(10)
            width: parent.width - Style.space(20)
            foreground: rail.ink
          }
        }

        Rectangle {
          width: parent.width
          height: Style.space(34)
          radius: Style.cornerRadius
          color: entry.here ? Commons.Util.alpha(rail.ink, T.current)
               : hover.containsMouse ? Commons.Util.alpha(rail.ink, T.hover) : "transparent"

          Icon {
            id: glyph
            anchors.left: parent.left
            anchors.leftMargin: Style.space(10)
            anchors.verticalCenter: parent.verticalCenter
            name: Pages.icon(entry.modelData.id)
            color: rail.ink
            opacity: 0.9
          }
          Text {
            anchors.left: glyph.right
            anchors.leftMargin: Style.space(10)
            anchors.right: value.left
            anchors.rightMargin: Style.space(6)
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
            text: rail.t("page." + entry.modelData.id)
            color: rail.ink
            font.family: rail.island ? rail.island.uiFont : Style.font.family
            font.pixelSize: Style.font.body
            font.weight: entry.here ? Font.DemiBold : Font.Normal
          }
          Row {
            id: value
            anchors.right: parent.right
            anchors.rightMargin: Style.space(10)
            anchors.verticalCenter: parent.verticalCenter
            spacing: Style.space(6)
            Rectangle {
              visible: entry.waiting
              anchors.verticalCenter: parent.verticalCenter
              width: Style.space(7)
              height: width
              radius: width / 2
              color: Commons.Color.accent
            }
            Text {
              anchors.verticalCenter: parent.verticalCenter
              width: Math.min(implicitWidth, Style.space(78))
              elide: Text.ElideRight
              textFormat: Text.PlainText
              text: Pages.railValue(entry.modelData.id, rail.values, rail.t)
              color: rail.ink
              opacity: T.secondary
              font.family: Style.font.family
              font.pixelSize: Style.font.bodySmall
              font.features: { "tnum": 1 }
            }
          }
          MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: rail.picked(entry.modelData.id)
          }
        }
      }
    }
  }
}
