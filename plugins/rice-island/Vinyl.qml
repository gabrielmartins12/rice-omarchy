import QtQuick
import Quickshell.Widgets
import qs.Commons

// A record with the track's cover as its label; it turns while the music plays.
Item {
  id: vinyl
  property string art: ""
  property bool spinning: false
  property real size: 18
  width: size
  height: size

  Item {
    id: disc
    anchors.fill: parent

    Rectangle {
      anchors.fill: parent
      radius: width / 2
      color: "#0B0B0D"
      border.width: 1
      border.color: "#33FFFFFF"
    }
    // grooves: two thin rings that catch the light
    Repeater {
      model: [0.86, 0.72]
      Rectangle {
        required property real modelData
        anchors.centerIn: parent
        width: vinyl.size * modelData
        height: width
        radius: width / 2
        color: "transparent"
        border.width: 1
        border.color: "#1FFFFFFF"
      }
    }
    ClippingRectangle {
      anchors.centerIn: parent
      width: vinyl.size * 0.58
      height: width
      radius: width / 2
      color: "#3A3A40"
      Image {
        anchors.fill: parent
        source: vinyl.art
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize.width: Math.ceil(vinyl.size * 1.2)
        sourceSize.height: Math.ceil(vinyl.size * 1.2)
      }
    }
    Rectangle {
      anchors.centerIn: parent
      width: Math.max(2, vinyl.size * 0.08)
      height: width
      radius: width / 2
      color: "#0B0B0D"
    }

    // It stops where it is and goes on from there, like a real one.
    RotationAnimation on rotation {
      running: vinyl.spinning && Style.duration(100) !== 0
      loops: Animation.Infinite
      from: disc.rotation
      to: disc.rotation + 360
      duration: 3600
    }
  }
}
