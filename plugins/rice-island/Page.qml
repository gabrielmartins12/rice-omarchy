import QtQuick
import qs.Commons
import qs.Commons as Commons

// What every page of the island starts from: the island and its labels (set by
// the island when it loads the page), the world's font and ink, and `live`.
Column {
  property var island: null
  property var strings: null
  readonly property string uiFont: island ? island.uiFont : Style.font.family
  readonly property color ink: Commons.Color.foreground
  // The page outlives a closed panel (the Loader keeps it): work only while shown.
  readonly property bool live: !!island && island.opened && visible
  spacing: Style.space(14)

  function t(key) { return strings ? strings.t(key) : "" }
  // Scroll the panel back to the top of the page (an error shows under the title).
  function reveal() { for (var p = parent; p; p = p.parent) if (p.contentY !== undefined) { p.contentY = 0; return } }
}
