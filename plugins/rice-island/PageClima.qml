import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "file:///usr/share/omarchy/shell/plugins/panels/weather/Model.js" as Weather
import "file:///usr/share/omarchy/shell/plugins/panels/clock/Model.js" as Clock
import "Tokens.js" as T

// Weather and time: now and the next days (island.weather), the month, the
// world clocks (island.clocks) and the time zone. The island fetches; this
// page only shows.
Page {
  id: page

  readonly property var weather: island ? island.weather : null
  readonly property var now: weather ? weather.now : null
  readonly property var days: weather && weather.days ? weather.days : []
  readonly property var clocks: island && island.clocks ? island.clocks : []
  property string zone: ""
  property date shown: new Date()
  // Dates in the shell's language, not the process locale.
  readonly property var loc: Qt.locale(String(Commons.I18n.formatLocale || "pt-BR").replace("-", "_"))
  function cap(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : "" }
  readonly property var weeks: Clock.monthGrid(shown.getFullYear(), shown.getMonth(), 0, Qt.formatDate(new Date(), "yyyy-MM-dd"))
  readonly property real half: (width - Style.space(14)) / 2

  Process {
    id: readZone
    command: ["timedatectl", "show", "-p", "Timezone", "--value"]
    stdout: StdioCollector { onStreamFinished: page.zone = text.trim() }
  }
  // Again each time the page shows, since "Mudar fuso" changes it elsewhere.
  onLiveChanged: if (live) readZone.running = true
  Component.onCompleted: readZone.running = true

  PageHeader {
    title: page.t("page.clima")
    font: page.uiFont
  }

  Box {
    title: page.weather && page.weather.place && page.weather.place.name ? page.weather.place.name : page.t("clima.now")
    detail: page.weather ? page.weather.condition || "" : ""
    font: page.uiFont
    Note {
      visible: !page.now
      text: page.weather && page.weather.offline ? page.t("clima.offline") : page.t("clima.loading")
    }
    Row {
      visible: !!page.now
      spacing: Style.space(16)
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.weather ? page.weather.icon : ""
        color: page.ink
        font.family: Style.font.family
        font.pixelSize: Style.space(34)
      }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.now ? page.weather.shown.temp + "°" : ""
        color: page.ink
        font.family: Style.font.family
        font.pixelSize: Style.font.display
        font.weight: Font.DemiBold
        font.features: { "tnum": 1 }
      }
      Column {
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(2)
        Repeater {
          model: page.now ? [page.t("clima.feels").replace("%1", page.weather.shown.feels),
                             page.t("clima.humidity").replace("%1", page.now.humidity),
                             page.t(page.weather.shown.windKey).replace("%1", page.weather.shown.wind)] : []
          Text {
            required property string modelData
            textFormat: Text.PlainText
            text: modelData
            color: page.ink
            opacity: T.secondary
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.features: { "tnum": 1 }
          }
        }
      }
    }
    Row {
      visible: page.days.length > 0
      width: parent.width
      Repeater {
        model: page.days
        Column {
          required property var modelData
          width: parent.width / Math.max(1, page.days.length)
          spacing: Style.space(2)
          Text {
            textFormat: Text.PlainText
            text: page.cap(Weather.dayName(modelData.date, function(d) { return d.toLocaleDateString(page.loc, "dddd") }))
            color: page.ink
            font.family: page.uiFont
            font.pixelSize: Style.font.body
          }
          Text {
            textFormat: Text.PlainText
            text: Weather.iconForOpenMeteoCode(modelData.openMeteoWeatherCode, false) + "  " + Weather.bareTempForDay(modelData, "max", page.weather.imperial)
                  + " / " + Weather.bareTempForDay(modelData, "min", page.weather.imperial)
            color: page.ink
            opacity: T.secondary
            font.family: Style.font.family
            font.pixelSize: Style.font.body
            font.features: { "tnum": 1 }
          }
        }
      }
    }
  }

  Row {
    width: parent.width
    spacing: Style.space(14)

    Box {
      width: page.half
      title: page.cap(page.shown.toLocaleDateString(page.loc, "MMMM yyyy"))
      font: page.uiFont
      actions: [
        PanelActionButton {
          iconText: String.fromCodePoint(0xF0141)
          tooltipText: page.t("clima.prev")
          onClicked: page.shown = new Date(page.shown.getFullYear(), page.shown.getMonth() - 1, 1)
        },
        PanelActionButton {
          iconText: String.fromCodePoint(0xF0142)
          tooltipText: page.t("clima.next")
          onClicked: page.shown = new Date(page.shown.getFullYear(), page.shown.getMonth() + 1, 1)
        }
      ]
      Grid {
        columns: 7
        width: parent.width
        Repeater {
          model: 7
          Text {
            required property int index
            width: parent.width / 7
            horizontalAlignment: Text.AlignHCenter
            textFormat: Text.PlainText
            text: page.cap(new Date(2026, 1, 1 + index).toLocaleDateString(page.loc, "ddd").replace(".", "").slice(0, 3))
            color: page.ink
            opacity: T.secondary
            font.family: page.uiFont
            font.pixelSize: Style.font.bodySmall
          }
        }
        Repeater {
          model: page.weeks.reduce(function(all, w) { return all.concat(w.days) }, [])
          Item {
            required property var modelData
            width: parent.width / 7
            height: Style.space(28)
            Rectangle {
              visible: parent.modelData.today
              anchors.centerIn: parent
              width: Style.space(26)
              height: width
              radius: width / 2
              color: Commons.Util.alpha(page.ink, T.current)
            }
            Text {
              anchors.centerIn: parent
              textFormat: Text.PlainText
              text: parent.modelData.day
              color: page.ink
              opacity: parent.modelData.inMonth ? 1 : 0.3
              font.family: Style.font.family
              font.pixelSize: Style.font.body
              font.weight: parent.modelData.today ? Font.DemiBold : Font.Normal
              font.features: { "tnum": 1 }
            }
          }
        }
      }
    }

    Column {
      width: page.half
      spacing: Style.space(14)

      Box {
        title: page.t("clima.clocks")
        font: page.uiFont
        spacing: 0
        Note {
          visible: page.clocks.length === 0
          text: page.t("clima.noClocks")
        }
        Repeater {
          model: page.clocks
          ListRow {
            required property var modelData
            required property int index
            divider: index > 0
            title: modelData.name
            value: modelData.time
            strongValue: true
          }
        }
      }

      Box {
        title: page.t("clima.zone")
        font: page.uiFont
        Item {
          width: parent.width
          height: Style.space(32)
          Text {
            anchors.left: parent.left
            anchors.right: changeZone.left
            anchors.rightMargin: Style.space(10)
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
            text: page.zone
            color: page.ink
            font.family: Style.font.family
            font.pixelSize: Style.font.body
          }
          Button {
            focusable: true
            fontFamily: page.uiFont
            id: changeZone
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            text: page.t("clima.changeZone")
            bordered: true
            onClicked: Quickshell.execDetached(["omarchy-menu-timezone"])
          }
        }
      }
    }
  }
}
