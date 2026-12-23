import QtQuick
import qs.Commons
import qs.Commons as Commons
import "Tokens.js" as T

// A line that explains: nothing here yet, still looking, or what went wrong
// (`error`, in the urgent colour). `row` gives it the height of a list row.
Text {
  property bool error: false
  property bool row: false
  width: parent ? parent.width : 0
  height: row ? Math.max(Style.space(38), implicitHeight) : implicitHeight
  verticalAlignment: Text.AlignVCenter
  wrapMode: Text.Wrap
  textFormat: Text.PlainText
  color: error ? Commons.Color.urgent : Commons.Color.foreground
  opacity: error ? 1 : T.secondary
  font.family: Commons.Color.pick("rice.ui-font", Style.font.family)
  font.pixelSize: Style.font.bodySmall
}
