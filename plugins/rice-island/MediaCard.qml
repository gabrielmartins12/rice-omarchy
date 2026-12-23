import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Pages.js" as Pages
import "Tokens.js" as T

// What drops from the pill under the pointer: the record with the cover,
// the track, how far it is, and previous, play/pause and next.
Row {
  id: card
  property var player: null
  property color ink: Commons.Color.foreground
  property string uiFont: Style.font.family
  signal openPage()
  property bool active: true
  property var strings: null
  readonly property bool timed: !!player && player.lengthSupported && player.length > 0
  spacing: Style.space(14)

  // Mpris does not push the position; ask for it while the card is up.
  Timer {
    interval: 1000
    repeat: true
    running: card.active && !!card.player && card.player.isPlaying
    onTriggered: card.player.positionChanged()
  }

  Item {
    id: cover
    width: Style.space(72)
    height: width
    anchors.verticalCenter: parent.verticalCenter
    // the cover leads to the whole Mídia page
    MouseArea { anchors.fill: parent; z: 1; cursorShape: Qt.PointingHandCursor; onClicked: card.openPage() }
    Vinyl {
      size: parent.width
      art: card.player && card.player.trackArtUrl ? card.player.trackArtUrl : ""
      spinning: card.active && !!card.player && card.player.isPlaying
    }
  }

  Column {
    width: parent.width - cover.width - parent.spacing
    anchors.verticalCenter: parent.verticalCenter
    spacing: Style.space(6)

    Text {
      width: parent.width
      elide: Text.ElideRight
      textFormat: Text.PlainText
      text: card.player ? (card.player.trackTitle || card.player.identity || "") : ""
      color: card.ink
      font.family: card.uiFont
      font.pixelSize: Style.font.subtitle
      font.weight: Font.DemiBold
    }
    Text {
      width: parent.width
      elide: Text.ElideRight
      textFormat: Text.PlainText
      text: card.player ? (card.player.trackArtist || card.player.identity || "") : ""
      color: card.ink
      opacity: T.secondary
      font.family: card.uiFont
      font.pixelSize: Style.font.bodySmall
    }

    Meter {
      visible: card.timed
      width: parent.width
      player: card.player
      ink: card.ink
      thick: Style.space(4)
    }

    Row {
      width: parent.width
      Text {
        id: elapsed
        visible: card.timed
        anchors.verticalCenter: parent.verticalCenter
        width: Style.space(40)
        textFormat: Text.PlainText
        text: card.timed ? Pages.clock(card.player.position) : ""
        color: card.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.caption
        font.features: { "tnum": 1 }
      }
      Row {
        width: parent.width - Style.space(80)
        anchors.verticalCenter: parent.verticalCenter
        Item { width: (parent.width - buttons.width) / 2; height: 1 }
        Row {
          id: buttons
          spacing: Style.space(10)
          Repeater {
            model: ["prev", "toggle", "next"]
            Item {
              id: slot
              required property string modelData
              readonly property bool can: !!card.player && (modelData === "prev" ? card.player.canGoPrevious
                : modelData === "next" ? card.player.canGoNext : card.player.canTogglePlaying)
              width: Style.space(32)
              height: width
              // play/pause is the card's one accent; previous and next stay quiet
              AccentButton {
                visible: slot.modelData === "toggle"
                anchors.fill: parent
                radius: width / 2
                icon: card.player && card.player.isPlaying ? "pause" : "play"
                enabled: slot.can
                onClicked: card.player.togglePlaying()
              }
              GhostIcon {
                visible: slot.modelData !== "toggle"
                anchors.fill: parent
                icon: slot.modelData
                tip: card.strings ? card.strings.t(slot.modelData === "prev" ? "midia.previous" : "midia.next") : ""
                ink: card.ink
                enabled: slot.can
                onClicked: slot.modelData === "prev" ? card.player.previous() : card.player.next()
              }
            }
          }
        }
      }
      Text {
        visible: card.timed
        anchors.verticalCenter: parent.verticalCenter
        width: Style.space(40)
        horizontalAlignment: Text.AlignRight
        textFormat: Text.PlainText
        text: card.timed ? Pages.clock(card.player.length) : ""
        color: card.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.caption
        font.features: { "tnum": 1 }
      }
    }
  }
}
