import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Model.js" as Model

// A coding agent at a glance: shape and colour say who, the eyes say what.
// With animations off (Style.reduceMotion) only the eye shape changes.
Item {
  id: avatar

  property var session: ({})
  property real size: 16
  property color ink: "#000000"
  readonly property string status: session.status || "idle"
  readonly property var look: Model.agentLook(session.agent)
  readonly property bool still: Style.duration(100) === 0
  readonly property real eye: Math.max(2, Math.round(size * 0.16))

  // Animated offsets; they stay 0 when still.
  property real eyeDx: 0
  property real blink: 1
  property real bob: 0

  implicitWidth: look.shape === "capsule" ? Math.round(size * 1.4) : size
  implicitHeight: size

  Rectangle {
    visible: avatar.status === "waiting"
    anchors.centerIn: body
    width: body.width + 5
    height: body.height + 5
    radius: body.radius + 2.5
    color: "transparent"
    border.width: 1.5
    border.color: Commons.Color.accent
  }

  Rectangle {
    id: body
    width: avatar.implicitWidth
    height: avatar.size
    y: avatar.bob
    radius: avatar.look.shape === "circle" || avatar.look.shape === "capsule" ? height / 2
          : avatar.look.shape === "square" ? height * 0.3 : height * 0.14
    color: avatar.look.color || Commons.Color.muted
    opacity: avatar.status === "blocked" ? 0.45 : 1

    Row {
      visible: avatar.status !== "done"
      spacing: Math.round(avatar.size * 0.16)
      x: (parent.width - width) / 2 + avatar.eyeDx
         + (avatar.status === "thinking" && avatar.still ? avatar.size * 0.12 : 0)
      y: (parent.height - height) / 2
         + (avatar.status === "waiting" ? avatar.size * 0.14 : 0)
         - (avatar.status === "thinking" && avatar.still ? avatar.size * 0.1 : 0)

      Repeater {
        model: 2
        Rectangle {
          width: avatar.eye
          height: avatar.status === "blocked" ? Math.max(1.5, avatar.eye * 0.35)
                : avatar.status === "working" ? avatar.eye * 1.7
                : avatar.eye * avatar.blink
          radius: Math.min(width, height) / 2
          color: avatar.ink
          anchors.verticalCenter: parent.verticalCenter
        }
      }
    }

    Text {
      visible: avatar.status === "done"
      anchors.centerIn: parent
      anchors.verticalCenterOffset: avatar.size * 0.08
      textFormat: Text.PlainText
      text: "^ ^"
      color: avatar.ink
      font.pixelSize: Math.round(avatar.size * 0.62)
      font.weight: Font.Black
    }
  }

  // idle: a slow blink
  SequentialAnimation {
    running: !avatar.still && avatar.status === "idle"
    loops: Animation.Infinite
    onStopped: avatar.blink = 1
    PauseAnimation { duration: 3600 }
    NumberAnimation { target: avatar; property: "blink"; to: 0.12; duration: Style.duration(80) }
    NumberAnimation { target: avatar; property: "blink"; to: 1; duration: Style.duration(140); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut }
  }

  // thinking: the eyes wander
  SequentialAnimation {
    running: !avatar.still && avatar.status === "thinking"
    loops: Animation.Infinite
    onStopped: avatar.eyeDx = 0
    NumberAnimation { target: avatar; property: "eyeDx"; to: -avatar.size * 0.14; duration: Style.duration(260); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut }
    PauseAnimation { duration: 700 }
    NumberAnimation { target: avatar; property: "eyeDx"; to: avatar.size * 0.14; duration: Style.duration(280); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut }
    PauseAnimation { duration: 900 }
  }

  // working: eyes ahead, a light bob
  SequentialAnimation {
    running: !avatar.still && avatar.status === "working"
    loops: Animation.Infinite
    onStopped: avatar.bob = 0
    NumberAnimation { target: avatar; property: "bob"; to: -1; duration: Style.duration(280); easing.type: Easing.InOutSine }
    PauseAnimation { duration: 120 }
    NumberAnimation { target: avatar; property: "bob"; to: 1; duration: Style.duration(280); easing.type: Easing.InOutSine }
    PauseAnimation { duration: 120 }
  }
}
