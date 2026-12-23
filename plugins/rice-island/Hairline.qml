import QtQuick
import qs.Commons as Commons
import "Tokens.js" as T

// The 1 px line between two rows of the same group.
Rectangle {
  width: parent ? parent.width : 0
  height: 1
  color: Commons.Util.alpha(Commons.Color.foreground, T.divider)
}
