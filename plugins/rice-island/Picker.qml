import QtQuick
import QtQuick.Controls
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Tokens.js" as T

// One choice in the composer's toolbar (mode, model, effort): a small control with
// its icon (or the effort bars), the current label and a chevron; the menu opens
// upward, each row with its icon, label and, when it helps, one line saying what it does.
// Keys: Enter/Space/Up opens, Up/Down walk, Enter picks, Esc closes.
Item {
  id: pick
  property string value: ""
  // [{ value, label, icon?, note?, level? }]; level (0-5) draws effort bars instead of an icon.
  property var options: []
  property string tip: ""
  property real maxLabel: Style.space(110)
  // Only the sign shows (mode icon, effort bars); the label is in the menu and the tooltip.
  property bool compact: false
  // The box the menu stays inside (the composer); near its right edge the menu lines up to the right.
  property Item bounds: null
  signal changed(string value)

  readonly property string uiFont: Commons.Color.pick("rice.ui-font", Style.font.family)
  readonly property color ink: Commons.Color.foreground
  readonly property var current: {
    for (var i = 0; i < options.length; i++) if (options[i].value === value) return options[i]
    return options.length ? options[0] : ({ label: "" })
  }
  readonly property bool hot: area.containsMouse || menu.opened

  implicitWidth: row.implicitWidth + Style.space(16)
  implicitHeight: Style.space(26)
  activeFocusOnTab: true
  Accessible.role: Accessible.ComboBox
  Accessible.name: tip + ": " + current.label

  Keys.onPressed: function(event) {
    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space || event.key === Qt.Key_Up) {
      menu.open(); event.accepted = true
    }
  }

  Rectangle {
    anchors.fill: parent
    radius: Style.cornerRadius
    color: Commons.Util.alpha(pick.ink, pick.hot ? T.current : T.surface)
    Behavior on color { ColorAnimation { duration: Style.duration(120) } }
  }
  Row {
    id: row
    anchors.centerIn: parent
    spacing: Style.space(6)
    Mark { anchors.verticalCenter: parent.verticalCenter; option: pick.current }
    Text {
      visible: !pick.compact
      anchors.verticalCenter: parent.verticalCenter
      width: Math.min(implicitWidth, pick.maxLabel)
      elide: Text.ElideRight
      textFormat: Text.PlainText
      text: pick.current.label
      color: pick.ink
      font.family: pick.uiFont
      font.pixelSize: Style.font.bodySmall
    }
    Icon {
      anchors.verticalCenter: parent.verticalCenter
      name: "down"
      size: Style.space(10)
      opacity: T.secondary
    }
  }
  MouseArea {
    id: area
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    onClicked: menu.opened ? menu.close() : menu.open()
  }
  PanelToolTip { visible: area.containsMouse && !menu.opened && pick.tip !== ""; text: pick.compact ? pick.tip + ": " + pick.current.label : pick.tip }
  FocusRing {}

  // An option's sign: its icon, or the effort bars (level 0 = the bot's own, drawn empty).
  component Mark: Item {
    property var option: ({})
    readonly property bool bars: option.level !== undefined
    width: Style.space(14)
    height: Style.space(14)
    Icon {
      visible: !parent.bars && !!parent.option.icon
      anchors.centerIn: parent
      name: parent.option.icon || ""
      size: Style.space(14)
    }
    Row {
      visible: parent.bars
      anchors.bottom: parent.bottom
      anchors.bottomMargin: Style.space(1)
      anchors.horizontalCenter: parent.horizontalCenter
      spacing: Style.space(1)
      Repeater {
        model: 5
        Rectangle {
          required property int index
          anchors.bottom: parent.bottom
          width: Style.space(2)
          height: Style.space(4) + index * Style.space(2)
          radius: 1
          color: Commons.Util.alpha(pick.ink, index < (parent.parent.option.level || 0) ? 1 : 0.28)
        }
      }
    }
  }

  Popup {
    id: menu
    property int at: 0
    y: -height - Style.space(6)
    width: Math.max(pick.width, Style.space(pick.options.some(function(o) { return o.note }) ? 280 : 170))
    padding: Style.space(4)
    closePolicy: Popup.CloseOnPressOutsideParent | Popup.CloseOnEscape
    focus: true
    onAboutToShow: {
      var at = pick.bounds ? pick.mapToItem(pick.bounds, 0, 0).x : 0
      menu.x = pick.bounds ? Math.min(0, pick.bounds.width - at - menu.width) : 0
    }
    onOpened: {
      menu.at = Math.max(0, pick.options.map(function(o) { return o.value }).indexOf(pick.value))
      list.forceActiveFocus()
    }
    onClosed: pick.forceActiveFocus()
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Style.duration(120) } }
    background: Rectangle {
      color: Commons.Color.popups.background
      border.width: 1
      border.color: Commons.Color.popups.border
      radius: Style.cornerRadius
    }
    contentItem: Column {
      id: list
      spacing: Style.space(2)
      Keys.onPressed: function(event) {
        if (event.key === Qt.Key_Down) { menu.at = Math.min(pick.options.length - 1, menu.at + 1); event.accepted = true }
        else if (event.key === Qt.Key_Up) { menu.at = Math.max(0, menu.at - 1); event.accepted = true }
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
          pick.changed(pick.options[menu.at].value); menu.close(); event.accepted = true
        }
      }
      Repeater {
        model: pick.options
        Rectangle {
          id: item
          required property var modelData
          required property int index
          readonly property bool chosen: modelData.value === pick.value
          width: list.width
          height: modelData.note ? words.implicitHeight + Style.space(16) : Style.space(32)
          radius: Style.cornerRadius
          color: Commons.Util.alpha(pick.ink, index === menu.at ? T.hover * 1.5 : 0)
          Mark {
            id: sign
            x: Style.space(10)
            y: item.modelData.note ? Style.space(9) : (item.height - height) / 2
            option: item.modelData
          }
          Column {
            id: words
            anchors.left: sign.right
            anchors.leftMargin: Style.space(10)
            anchors.right: check.left
            anchors.rightMargin: Style.space(8)
            anchors.verticalCenter: parent.verticalCenter
            spacing: Style.space(2)
            Text {
              width: parent.width
              elide: Text.ElideRight
              textFormat: Text.PlainText
              text: item.modelData.label
              color: pick.ink
              font.family: pick.uiFont
              font.pixelSize: Style.font.body
              font.weight: item.chosen ? Font.DemiBold : Font.Normal
            }
            Text {
              visible: !!item.modelData.note
              width: parent.width
              wrapMode: Text.Wrap
              textFormat: Text.PlainText
              text: item.modelData.note || ""
              color: pick.ink
              opacity: T.secondary
              font.family: pick.uiFont
              font.pixelSize: Style.font.caption
            }
          }
          Icon {
            id: check
            visible: item.chosen
            anchors.right: parent.right
            anchors.rightMargin: Style.space(10)
            anchors.verticalCenter: parent.verticalCenter
            name: "check"
            color: Commons.Color.accent
            size: Style.space(14)
          }
          MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onEntered: menu.at = item.index
            onClicked: { pick.changed(item.modelData.value); menu.close() }
          }
        }
      }
    }
  }
}
