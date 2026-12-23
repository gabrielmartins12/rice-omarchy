import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Tokens.js" as T

// How far the track is: a thin bar to look at inside 16 px to hit.
// A click jumps there when the player lets it.
Item {
  id: meter
  property var player: null
  property color ink: Commons.Color.foreground
  property real thick: Style.space(6)
  readonly property bool timed: !!player && player.lengthSupported && player.length > 0
  height: Style.space(16)
  Rectangle {
    anchors.verticalCenter: parent.verticalCenter
    width: parent.width
    height: meter.thick
    radius: height / 2
    color: Commons.Util.alpha(meter.ink, T.track)
    Rectangle {
      width: meter.timed ? parent.width * Math.max(0, Math.min(1, meter.player.position / meter.player.length)) : 0
      height: parent.height
      radius: parent.radius
      color: meter.ink
    }
  }
  MouseArea {
    anchors.fill: parent
    enabled: meter.timed && meter.player.canSeek
    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: function(mouse) { meter.player.position = meter.player.length * Math.max(0, Math.min(1, mouse.x / width)) }
  }
}
