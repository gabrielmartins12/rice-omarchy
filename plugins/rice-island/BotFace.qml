import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Eyes.js" as Eyes
import "Shapes.js" as Shapes

// A bot's face: its furry shape in its colour (or its picture, for a bot that
// still has one) with live eyes drawn on top. The eyes say the state; with reduce motion nothing moves.
Item {
  id: face

  property var bot: ({})
  property string state: "idle"
  property real size: 64
  property bool frozen: false
  readonly property bool shaped: !!bot && Shapes.SHAPES.indexOf(bot.shape) >= 0
  readonly property bool still: frozen || Style.duration(100) === 0
  readonly property var eyes: bot && bot.eyes ? bot.eyes
    : ({ style: "dots", left: [0.38, 0.5], right: [0.62, 0.5], color: "#1F2326" })
  readonly property real eye: Math.max(2, Math.round(size * 0.1))
  readonly property real squeeze: state === "blocked" ? 0.28 : state === "talking" ? 0.55 : blink

  property real lookX: 0
  property real lookY: 0
  property real blink: 1
  property real hop: 0     // up, in face sizes
  property real squash: 0  // wider and shorter; negative stretches
  property real tilt: 0
  // how often each state hops, in ms; the others sway or shake instead
  readonly property int beat: ({ idle: 6000, waiting: 2400, working: 1500, happy: 800 })[state] || 0
  onStateChanged: if (!still) bounce.restart()

  width: size
  height: size
  opacity: state === "idle" ? 0.5 : 1

  Rectangle {
    visible: face.state === "waiting"
    anchors.centerIn: parent
    width: face.size + 8
    height: face.size + 8
    radius: width * 0.26
    color: "transparent"
    border.width: 2
    border.color: Commons.Color.accent
  }

  // The shadow on the ground stays put and shrinks as the body leaves it.
  Rectangle {
    visible: face.shaped
    anchors.horizontalCenter: parent.horizontalCenter
    y: face.size * 0.9
    width: face.size * 0.62 * (1 - face.hop * 5 + face.squash)
    height: face.size * 0.09
    radius: height / 2
    color: "#000000"
    opacity: 0.32 - face.hop * 3
  }

  // The body moves as one soft thing: it squashes, hops and tilts from its feet.
  Item {
    id: body
    anchors.fill: parent
    transform: [
      Scale { origin.x: face.size / 2; origin.y: face.size * 0.92; xScale: 1 + face.squash; yScale: 1 - face.squash },
      Rotation { origin.x: face.size / 2; origin.y: face.size * 0.92; angle: face.tilt },
      Translate { y: -face.hop * face.size }
    ]

    Rectangle {
      anchors.fill: parent
      visible: !face.shaped && picture.status !== Image.Ready
      radius: face.size * 0.22
      color: face.bot && face.bot.color ? face.bot.color : Commons.Color.muted
    }

    Canvas {
      id: clay
      anchors.fill: parent
      visible: face.shaped
      onPaint: Shapes.paint(getContext("2d"), face.bot.shape, String(face.bot.color || ""), width, face.bot.maestro === true)
      onWidthChanged: requestPaint()
      Connections {
        target: face
        function onBotChanged() { clay.requestPaint() }
      }
    }

    Image {
      id: picture
      anchors.fill: parent
      source: !face.shaped && face.bot && face.bot.face ? "file://" + face.bot.face : ""
      fillMode: Image.PreserveAspectFit
      sourceSize.width: face.size * 2
      asynchronous: true
      smooth: true
    }

    Repeater {
      model: [face.eyes.left, face.eyes.right]

      Item {
        id: eyeSpot
        required property var modelData
        required property int index
        width: face.eye * 2
        height: face.eye * 2
        x: modelData[0] * face.size - width / 2 + face.lookX
        y: modelData[1] * face.size - height / 2 + face.lookY

        Text {
          visible: face.state === "happy"
          anchors.centerIn: parent
          textFormat: Text.PlainText
          text: "^"
          color: face.eyes.color
          font.pixelSize: Math.round(face.eye * 2.4)
          font.weight: Font.Black
        }

        Rectangle {
          visible: face.state !== "happy" && ["dots", "pills", "shiny"].indexOf(face.eyes.style) >= 0
          anchors.centerIn: parent
          readonly property bool shiny: face.eyes.style === "shiny"
          width: face.eye * (face.eyes.style === "pills" ? 0.8 : shiny ? 1.35 : 1)
          height: face.eye * (face.eyes.style === "pills" || shiny ? 1.6 : 1) * face.squeeze
          radius: Math.min(width, height) / 2
          color: face.eyes.color

          // shiny: the two catchlights that make the face cute; gone while the eye narrows
          Rectangle {
            visible: parent.shiny && face.squeeze > 0.7
            width: face.eye * 0.5
            height: width
            radius: width / 2
            x: parent.width * 0.32 - width / 2
            y: parent.height * 0.3 - height / 2
            color: "#FFFFFF"
          }
          Rectangle {
            visible: parent.shiny && face.squeeze > 0.7
            width: face.eye * 0.25
            height: width
            radius: width / 2
            x: parent.width * 0.7 - width / 2
            y: parent.height * 0.72 - height / 2
            color: "#AAFFFFFF"
          }
        }

        // The cute styles (Eyes.js); blinking squeezes the whole drawing.
        Canvas {
          id: drawn
          visible: face.state !== "happy" && Eyes.STYLES.indexOf(face.eyes.style) >= 0
          anchors.centerIn: parent
          width: face.eye * 2.6
          height: width
          transform: Scale { origin.x: drawn.width / 2; origin.y: drawn.height / 2; yScale: Math.max(0.12, face.squeeze) }
          onPaint: Eyes.paint(getContext("2d"), face.eyes, face.eye, width / 2, height / 2)
          onWidthChanged: requestPaint()
          Connections {
            target: face
            function onEyesChanged() { drawn.requestPaint() }
          }
        }

        Canvas {
          id: arc
          visible: face.state !== "happy" && face.eyes.style === "arcs"
          anchors.centerIn: parent
          width: face.eye * 1.8
          height: Math.max(2, face.eye * face.squeeze)
          onWidthChanged: requestPaint()
          onHeightChanged: requestPaint()
          onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            ctx.strokeStyle = face.eyes.color
            ctx.lineWidth = Math.max(1.5, face.eye * 0.35)
            ctx.lineCap = "round"
            ctx.beginPath()
            ctx.ellipse(ctx.lineWidth, ctx.lineWidth, width - ctx.lineWidth * 2, (height - ctx.lineWidth) * 2)
            ctx.stroke()
          }
        }
      }
    }

    // The maestro's top hat: it sits on the head and moves with it.
    Item {
      visible: !!face.bot && face.bot.maestro === true
      readonly property real rest: Shapes.top(face.shaped ? face.bot.shape : "circle") * face.size
      x: face.size * 0.5 - width / 2
      y: rest + face.size * 0.05 - height
      width: face.size * 0.46
      height: face.size * 0.3
      rotation: -8
      Rectangle {  // crown
        anchors.horizontalCenter: parent.horizontalCenter
        width: parent.width * 0.62
        height: parent.height
        radius: Math.max(1, face.size * 0.02)
        color: "#17171B"
        border.width: 1
        border.color: "#30FFFFFF"
        Rectangle {  // band, the gold of his bow tie
          y: parent.height * 0.6
          width: parent.width
          height: Math.max(1, parent.height * 0.16)
          color: Shapes.SUIT.tie
        }
      }
      Rectangle {  // brim
        anchors.bottom: parent.bottom
        width: parent.width
        height: Math.max(2, parent.height * 0.16)
        radius: height / 2
        color: "#17171B"
        border.width: 1
        border.color: "#30FFFFFF"
      }
    }
  }

  // Every state but happy and blocked blinks, every 3 to 6 s.
  Timer {
    running: !face.still && face.state !== "happy" && face.state !== "blocked"
    repeat: true
    interval: 3000 + Math.random() * 3000
    onTriggered: { interval = 3000 + Math.random() * 3000; blinking.restart() }
  }
  SequentialAnimation {
    id: blinking
    onStopped: face.blink = 1
    NumberAnimation { target: face; property: "blink"; to: 0.1; duration: Style.duration(70) }
    NumberAnimation { target: face; property: "blink"; to: 1; duration: Style.duration(130); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut }
  }

  // thinking: a slow look up, from one side to the other
  SequentialAnimation {
    running: !face.still && face.state === "thinking"
    loops: Animation.Infinite
    onStopped: { face.lookX = 0; face.lookY = 0 }
    NumberAnimation { target: face; property: "lookY"; to: -face.size * 0.05; duration: Style.duration(400); easing.type: Easing.InOutSine }
    NumberAnimation { target: face; property: "lookX"; to: -face.size * 0.05; duration: Style.duration(700); easing.type: Easing.InOutSine }
    PauseAnimation { duration: 900 }
    NumberAnimation { target: face; property: "lookX"; to: face.size * 0.05; duration: Style.duration(1100); easing.type: Easing.InOutSine }
    PauseAnimation { duration: 900 }
  }

  // working: quick glances
  SequentialAnimation {
    running: !face.still && face.state === "working"
    loops: Animation.Infinite
    onStopped: face.lookX = 0
    NumberAnimation { target: face; property: "lookX"; to: -face.size * 0.04; duration: Style.duration(110) }
    PauseAnimation { duration: 500 }
    NumberAnimation { target: face; property: "lookX"; to: face.size * 0.04; duration: Style.duration(110) }
    PauseAnimation { duration: 380 }
    NumberAnimation { target: face; property: "lookX"; to: 0; duration: Style.duration(110) }
    PauseAnimation { duration: 700 }
  }

  // One hop: crouch, stretch up, land soft and wobble back.
  Timer {
    running: !face.still && face.beat > 0
    repeat: true
    interval: face.beat * (0.8 + Math.random() * 0.6)
    onTriggered: { interval = face.beat * (0.8 + Math.random() * 0.6); bounce.restart() }
  }
  SequentialAnimation {
    id: bounce
    onStopped: { face.hop = 0; face.squash = 0 }
    NumberAnimation { target: face; property: "squash"; to: 0.09; duration: Style.duration(110); easing.type: Easing.OutQuad }
    ParallelAnimation {
      NumberAnimation { target: face; property: "squash"; to: -0.05; duration: Style.duration(150); easing.type: Easing.OutQuad }
      NumberAnimation { target: face; property: "hop"; to: 0.05; duration: Style.duration(190); easing.type: Easing.OutQuad }
    }
    ParallelAnimation {
      NumberAnimation { target: face; property: "squash"; to: 0; duration: Style.duration(170) }
      NumberAnimation { target: face; property: "hop"; to: 0; duration: Style.duration(170); easing.type: Easing.InQuad }
    }
    NumberAnimation { target: face; property: "squash"; to: 0.08; duration: Style.duration(80); easing.type: Easing.OutQuad }
    NumberAnimation { target: face; property: "squash"; to: 0; duration: Style.duration(420); easing.type: Easing.OutElastic }
  }

  // thinking sways slowly, talking wobbles fast
  SequentialAnimation {
    running: !face.still && (face.state === "thinking" || face.state === "talking")
    loops: Animation.Infinite
    onStopped: face.tilt = 0
    NumberAnimation { target: face; property: "tilt"; to: -4; duration: Style.duration(face.state === "talking" ? 170 : 900); easing.type: Easing.InOutSine }
    NumberAnimation { target: face; property: "tilt"; to: 4; duration: Style.duration(face.state === "talking" ? 170 : 900); easing.type: Easing.InOutSine }
  }

  // blocked: a little shake of the head, then a sulk
  SequentialAnimation {
    running: !face.still && face.state === "blocked"
    loops: Animation.Infinite
    onStopped: face.tilt = 0
    NumberAnimation { target: face; property: "tilt"; to: -6; duration: Style.duration(70) }
    NumberAnimation { target: face; property: "tilt"; to: 6; duration: Style.duration(90) }
    NumberAnimation { target: face; property: "tilt"; to: -6; duration: Style.duration(90) }
    NumberAnimation { target: face; property: "tilt"; to: 0; duration: Style.duration(70) }
    PauseAnimation { duration: 1800 }
  }
}
