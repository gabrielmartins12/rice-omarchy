import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Tokens.js" as T

// A level to drag with its number at the right: volume, brightness, warmth.
// Optional: an icon before it (clickable when `iconActs`) and a mute button after it.
Item {
  id: level
  property var bar: null
  property real value: 0
  property real minimum: 0
  property real maximum: 1
  property real step: 0.05
  property string text: ""
  property bool dim: false
  property string icon: ""
  property string iconName: ""
  property bool iconActs: false
  property bool muted: false
  property string muteTip: ""
  signal moved(real value)
  signal released(real value)
  signal mute()
  width: parent ? parent.width : 0
  height: Style.space(32)
  // Left and Right nudge it by one step when the keyboard is on it.
  activeFocusOnTab: true
  function nudge(by) {
    var v = Math.max(minimum, Math.min(maximum, value + by * step))
    moved(v); released(v)
  }
  Keys.onLeftPressed: if (enabled) nudge(-1)
  Keys.onRightPressed: if (enabled) nudge(1)
  FocusRing { anchors.margins: -Style.space(4) }

  Icon {
    id: lead
    visible: level.icon !== ""
    anchors.left: parent.left
    anchors.verticalCenter: parent.verticalCenter
    name: level.icon
    color: Commons.Color.foreground
    size: Style.space(16)
    Accessible.role: level.iconActs ? Accessible.Button : Accessible.Graphic
    Accessible.name: level.iconName
    MouseArea {
      anchors.fill: parent
      anchors.margins: -Style.space(8)
      enabled: level.iconActs && level.enabled
      cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
      onClicked: level.mute()
    }
  }
  PanelSlider {
    anchors.left: lead.visible ? lead.right : parent.left
    anchors.leftMargin: lead.visible ? Style.space(12) : 0
    anchors.right: number.left
    anchors.rightMargin: Style.space(12)
    anchors.verticalCenter: parent.verticalCenter
    bar: level.bar
    // The sketch's .sl: a 6 px track.
    trackHeight: Style.space(6)
    trackColor: Commons.Util.alpha(Commons.Color.foreground, T.track)
    minimum: level.minimum
    maximum: level.maximum
    step: level.step
    value: level.value
    enabled: level.enabled
    opacity: level.dim || !level.enabled ? T.disabled : 1
    onMoved: function(v) { level.moved(v) }
    onReleased: function(v) { level.released(v) }
  }
  Text {
    id: number
    anchors.right: muteButton.visible ? muteButton.left : parent.right
    anchors.rightMargin: muteButton.visible ? Style.space(10) : 0
    anchors.verticalCenter: parent.verticalCenter
    width: Math.max(Style.space(44), implicitWidth)
    horizontalAlignment: Text.AlignRight
    textFormat: Text.PlainText
    text: level.text
    color: Commons.Color.foreground
    font.family: Style.font.family
    font.pixelSize: Style.font.bodySmall
    font.features: { "tnum": 1 }
  }
  GhostIcon {
    id: muteButton
    visible: level.muteTip !== ""
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    icon: level.muted ? "mute" : "vol"
    tip: level.muteTip
    onClicked: level.mute()
  }
}
