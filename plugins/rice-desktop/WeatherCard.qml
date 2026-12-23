import QtQuick
import qs.Commons
import qs.Commons as Commons
import "file:///usr/share/omarchy/shell/plugins/panels/weather/Model.js" as Weather

// Now and today's range, from the same sources as Omarchy's weather pill.
Card {
  id: wcard
  readonly property var now: desk && desk.weather && desk.weather.current ? desk.weather.current : null
  readonly property var daily: desk && desk.weather && desk.weather.daily ? desk.weather.daily : null

  function deg(v) { return Math.round(Number(desk.imperial ? Weather.celsiusToFahrenheit(v) : v)) + "°" }

  Text {
    visible: !wcard.now
    textFormat: Text.PlainText
    text: wcard.t("weather.empty")
    color: Commons.Color.foreground
    opacity: 0.78
    font.family: Style.font.family
    font.pixelSize: Style.font.body
  }

  Row {
    visible: !!wcard.now
    width: parent.width
    spacing: Style.space(14)

    Text {
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: wcard.now ? Weather.iconForOpenMeteoCode(wcard.now.weather_code, wcard.now.is_day === 0) : ""
      color: Commons.Color.accent
      font.family: Style.font.family
      font.pixelSize: 30
    }

    Column {
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.space(2)
      Text {
        textFormat: Text.PlainText
        text: wcard.now ? wcard.deg(wcard.now.temperature_2m) : ""
        color: Commons.Color.foreground
        font.family: Style.font.family
        font.pixelSize: 26
        font.weight: Font.DemiBold
        font.features: { "tnum": 1 }
      }
      Text {
        textFormat: Text.PlainText
        text: wcard.desk && wcard.desk.place ? String(wcard.desk.place.name || "") : ""
        visible: text !== ""
        color: Commons.Color.foreground
        opacity: 0.78
        font.family: wcard.desk ? wcard.desk.uiFont : Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
    }
  }

  Text {
    visible: !!wcard.daily && !!wcard.daily.temperature_2m_max
    textFormat: Text.PlainText
    text: visible ? wcard.t("weather.range").arg(wcard.deg(wcard.daily.temperature_2m_max[0])).arg(wcard.deg(wcard.daily.temperature_2m_min[0])) : ""
    color: Commons.Color.foreground
    opacity: 0.78
    font.family: wcard.desk ? wcard.desk.uiFont : Style.font.family
    font.pixelSize: Style.font.bodySmall
    font.features: { "tnum": 1 }
  }
}
