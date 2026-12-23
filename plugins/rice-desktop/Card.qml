import QtQuick
import qs.Commons
import qs.Commons as Commons

// The theme's card: its colour, alpha and radius come from the world (shell.rice.toml).
Rectangle {
  id: card
  property var desk: null
  property var strings: null
  readonly property real pad: 16
  default property alias content: inner.data
  function t(key) { return strings ? strings.t(key) : "" }

  color: desk ? desk.card : "transparent"
  radius: desk ? desk.radius : 10
  border.width: 1
  // painel ("flap"): a hard departures-board frame; the rest a hairline.
  border.color: Commons.Util.alpha(Commons.Color.foreground, desk && desk.signature === "flap" ? 0.22 : 0.08)
  implicitHeight: inner.implicitHeight + pad * 2

  // bonde ("sign"): the sakura stripe of the tram's destination plate.
  Rectangle {
    visible: !!card.desk && card.desk.signature === "sign"
    x: card.radius
    width: card.width - card.radius * 2
    height: 3
    color: "#F2C6D2"
  }

  Column {
    id: inner
    x: card.pad
    y: card.pad
    width: card.width - card.pad * 2
    spacing: Style.space(10)
  }
}
