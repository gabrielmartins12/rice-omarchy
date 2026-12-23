import QtQuick
import qs.Commons

// Stands in for Omarchy's KeyboardPanel (a popup window) inside OmarchyAgents:
// the same properties, but the content is drawn right here, in the page.
Item {
  id: root
  property Item anchorItem: null
  property QtObject bar: null
  property var owner: null
  property bool open: false
  property Item focusTarget: null
  // Omarchy's content reaches into the popup's padding for its scroll bar.
  property int padding: Style.space(4)
  property int contentWidth: 0
  property int contentHeight: 0
  property Component content: null
  readonly property Item loadedContent: loader.item
  readonly property real loadedContentHeight: loader.item ? loader.item.implicitHeight : 0
  function fittedContentWidth(width, cap) { return Math.round(width) }
  function fittedContentHeight(height, cap) { return Math.round(height) }
  function ensureContent() { return loader.item }
  function close() {}
  anchors.fill: parent
  Loader { id: loader; anchors.fill: parent; sourceComponent: root.content }
}
