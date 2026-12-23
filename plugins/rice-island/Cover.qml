import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Tokens.js" as T

// The art of what is playing, square; a note on a quiet ground when there is none.
// shortcut: clip keeps the art square-cornered; round it with a mask if a world asks for big radii.
Rectangle {
  id: cover
  property var player: null
  property real size: Style.space(80)
  width: size
  height: size
  radius: Style.cornerRadius
  color: Commons.Util.alpha(Commons.Color.foreground, T.surface)
  clip: true
  Icon { visible: art.status !== Image.Ready; anchors.centerIn: parent; name: "music"; color: Commons.Color.foreground; opacity: T.disabled; size: cover.size * 0.32 }
  Image {
    id: art
    anchors.fill: parent
    source: cover.player && cover.player.trackArtUrl ? cover.player.trackArtUrl : ""
    fillMode: Image.PreserveAspectCrop
    asynchronous: true
    sourceSize.width: cover.size * 2
    sourceSize.height: cover.size * 2
  }
}
