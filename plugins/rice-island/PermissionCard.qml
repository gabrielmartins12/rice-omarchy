import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
import "Tokens.js" as T

// An agent asks before it acts. Only two answers, never "always": Allow, and
// Deny kept apart from it. The command shows whole, as plain text.
Column {
  id: card
  property var request: ({})
  property int count: 1
  property var strings: null
  property color ink: "#000000"
  // The request on screen, and since when; a click answers exactly that one.
  readonly property string requestId: request && request.request_id ? request.request_id : ""
  property double shownSince: 0
  onRequestIdChanged: { shownSince = Date.now(); scroller.contentY = 0 }
  signal answered(string requestId, string decision)
  function choose(decision) {
    if (Model.clickAllowed(shownSince, Date.now())) answered(requestId, decision)
  }
  readonly property string uiFont: Commons.Color.pick("rice.ui-font", Style.font.family)
  readonly property bool seal: Commons.Color.pick("rice.signature", "") === "seal"
  spacing: Style.space(12)

  function t(key) { return strings ? strings.t(key) : "" }

  Row {
    width: parent.width
    spacing: Style.space(12)

    Item {
      width: Style.space(36)
      height: Style.space(32)
      Avatar {
        anchors.centerIn: parent
        session: ({ agent: card.request.agent, status: "waiting" })
        size: Style.space(24)
        ink: card.ink
      }
    }

    Column {
      width: parent.width - Style.space(48) - counter.width
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.space(2)
      Text {
        width: parent.width
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: [Model.agentLook(card.request.agent).name, String(card.request.cwd || "").replace(/\/+$/, "").split("/").pop()]
              .filter(function(p) { return p }).join(" · ")
        color: Commons.Color.foreground
        font.family: card.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
      Text {
        width: parent.width
        wrapMode: Text.Wrap // whole: a long MCP name ends with the action
        textFormat: Text.PlainText
        text: card.request.tool || ""
        visible: text !== ""
        color: Commons.Color.foreground
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
    }

    Text {
      id: counter
      visible: card.count > 1
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: card.t("card.count").arg(1).arg(card.count)
      color: Commons.Color.foreground
      opacity: T.secondary
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      font.features: { "tnum": 1 }
    }
  }

  Rectangle {
    width: parent.width
    readonly property real oneLine: command.lineCount > 0 ? command.contentHeight / command.lineCount : 0
    height: Math.min(command.contentHeight, oneLine * 12) + Style.space(16)
    radius: Style.cornerRadius
    color: Commons.Util.alpha(Commons.Color.foreground, T.surface)

    Flickable {
      id: scroller
      anchors.fill: parent
      anchors.margins: Style.space(8)
      clip: true
      contentHeight: command.contentHeight
      boundsBehavior: Flickable.StopAtBounds
      interactive: contentHeight > height
      // The card never takes the keyboard, and the wheel did not always reach the Flickable: move it here.
      WheelHandler {
        onWheel: function(event) {
          scroller.contentY = Math.max(0, Math.min(scroller.contentHeight - scroller.height, scroller.contentY - event.angleDelta.y / 2))
        }
      }

      Text {
        id: command
        width: scroller.width
        wrapMode: Text.WrapAnywhere
        textFormat: Text.PlainText
        text: card.request.summary || card.request.tool || ""
        lineHeight: 1.35
        color: Commons.Color.foreground
        font.family: "monospace"
        font.pixelSize: Style.font.caption
      }
    }

    // A sliver of scroll position, only when the command runs past 12 lines.
    Rectangle {
      visible: scroller.interactive
      anchors.right: parent.right
      anchors.rightMargin: 2
      width: 3
      radius: 1.5
      y: Style.space(8) + scroller.visibleArea.yPosition * scroller.height
      height: scroller.visibleArea.heightRatio * scroller.height
      color: Commons.Util.alpha(Commons.Color.foreground, 0.35)
    }
  }

  Item {
    width: parent.width
    height: allow.implicitHeight

    Button {

      focusable: true
      id: deny
      anchors.left: parent.left
      text: card.t("card.deny")
      fontFamily: card.uiFont
      bordered: true
      onClicked: card.choose("deny")
    }
    Button {
      focusable: true
      id: allow
      anchors.right: parent.right
      text: card.t("card.allow")
      fontFamily: card.uiFont
      property bool over: false
      readonly property color fill: Commons.Color.accent
      onHovered: function(isHovered) { over = isHovered }
      color: over ? Qt.lighter(fill, 1.12) : fill
      // Ink on light accents, white on dark ones (noren's seal red).
      foreground: (0.2126 * fill.r + 0.7152 * fill.g + 0.0722 * fill.b) > 0.5 ? card.ink : "#FFFFFF"
      radius: card.seal ? height / 2 : Style.cornerRadius
      onClicked: card.choose("allow")
    }
  }
}
