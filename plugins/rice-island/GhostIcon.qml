import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Tokens.js" as T

// An icon-only action: quiet until hovered, 32 px to hit, named for screen
// readers and with a tooltip. `on` marks a toggle that is active.
Rectangle {
  id: ghost
  property string icon: ""
  property string tip: ""
  property bool on: false
  property color ink: Commons.Color.foreground
  signal clicked()
  width: Style.space(32)
  height: width
  radius: Style.cornerRadius
  color: Commons.Util.alpha(ink, (on ? T.current : 0) + (hit.containsMouse && enabled ? T.hover : 0))
  opacity: enabled ? 1 : T.disabled
  Accessible.role: Accessible.Button
  activeFocusOnTab: true
  Keys.onReturnPressed: if (enabled) clicked()
  Keys.onEnterPressed: if (enabled) clicked()
  Keys.onSpacePressed: if (enabled) clicked()
  FocusRing {}
  Accessible.name: tip
  Icon { anchors.centerIn: parent; name: ghost.icon; color: ghost.ink; size: Style.space(16) }
  MouseArea {
    id: hit
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: ghost.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
    onClicked: if (ghost.enabled) ghost.clicked()
  }
  PanelToolTip { visible: ghost.tip !== "" && hit.containsMouse; text: ghost.tip }
}
