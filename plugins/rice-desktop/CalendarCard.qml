import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Model.js" as Model

// This month, today marked; the arrows change month, the title comes back to today.
Card {
  id: cal
  property date today: new Date()
  property int year: today.getFullYear()
  property int month: today.getMonth()
  readonly property var loc: desk ? desk.locale : Qt.locale()
  readonly property int weekStart: loc.firstDayOfWeek
  readonly property real cell: width > 0 ? (width - pad * 2) / 7 : 36

  function shift(by) {
    var d = new Date(cal.year, cal.month + by, 1)
    cal.year = d.getFullYear()
    cal.month = d.getMonth()
  }

  Timer {
    interval: 60000; repeat: true; running: true
    onTriggered: {
      var now = new Date()
      if (now.getDate() !== cal.today.getDate()) cal.today = now
    }
  }

  Item {
    width: parent.width
    height: Style.space(26)

    Text {
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: {
        var name = cal.loc.standaloneMonthName(cal.month, Locale.LongFormat)
        return name.charAt(0).toUpperCase() + name.slice(1) + " " + cal.year
      }
      color: Commons.Color.foreground
      font.family: cal.desk ? cal.desk.uiFont : Style.font.family
      font.pixelSize: Style.font.subtitle
      font.weight: Font.DemiBold
      MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { cal.year = cal.today.getFullYear(); cal.month = cal.today.getMonth() } }
    }

    Row {
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.space(4)
      Repeater {
        model: [{ glyph: "‹", by: -1, name: "calendar.previous" }, { glyph: "›", by: 1, name: "calendar.next" }]
        Rectangle {
          required property var modelData
          width: Style.space(26); height: Style.space(26); radius: Style.space(13)
          color: arrow.containsMouse ? Commons.Util.alpha(Commons.Color.foreground, 0.06) : "transparent"
          Accessible.role: Accessible.Button
          Accessible.name: cal.t(modelData.name)
          Text {
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: modelData.glyph
            color: Commons.Color.foreground
            font.pixelSize: Style.font.subtitle
          }
          MouseArea {
            id: arrow
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: cal.shift(modelData.by)
          }
        }
      }
    }
  }

  Row {
    Repeater {
      model: 7
      Text {
        required property int index
        width: cal.cell
        horizontalAlignment: Text.AlignHCenter
        textFormat: Text.PlainText
        text: cal.loc.dayName((cal.weekStart + index) % 7, Locale.NarrowFormat).toUpperCase()
        color: Commons.Color.foreground
        opacity: 0.78
        font.family: cal.desk ? cal.desk.uiFont : Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
    }
  }

  Grid {
    columns: 7
    Repeater {
      model: Model.monthGrid(cal.year, cal.month, cal.weekStart, cal.today)
      Item {
        required property var modelData
        width: cal.cell
        height: Style.space(28)
        Rectangle {
          anchors.centerIn: parent
          width: Style.space(26); height: Style.space(26); radius: Style.space(13)
          visible: modelData.today
          color: Commons.Color.accent
        }
        Text {
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: modelData.day
          color: modelData.today ? Commons.Color.background : Commons.Color.foreground
          opacity: modelData.inMonth ? 1 : 0.3
          font.family: Style.font.family
          font.pixelSize: Style.font.body
          font.weight: modelData.today ? Font.Bold : Font.Normal
          font.features: { "tnum": 1 }
        }
      }
    }
  }
}
