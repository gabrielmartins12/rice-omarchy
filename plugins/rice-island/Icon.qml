import QtQuick
import qs.Commons as Commons
import "Icons.js" as Icons

// One line icon from Icons.js, drawn in `color`.
Image {
  id: icon
  property string name: ""
  property color color: Commons.Color.foreground
  property real size: 17
  width: size
  height: size
  sourceSize.width: Math.ceil(size * 2)
  sourceSize.height: Math.ceil(size * 2)
  source: Icons.url(name, color)
  smooth: true
}
