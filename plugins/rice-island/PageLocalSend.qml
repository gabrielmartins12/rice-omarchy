import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Agora.js" as Agora
import "Tokens.js" as T

// LocalSend: whether the app is open and as what this PC shows, the last thing
// received, and sending through Omarchy's share menu (file, folder or what was
// copied). LocalSend has no local API to accept a transfer, so requests to
// receive show in the app itself.
Page {
  id: page
  // QString.arg, but quiet while the strings are still loading (no markers yet).
  function fmt(s) { for (var i = 1; i < arguments.length; i++) if (s.indexOf("%" + i) >= 0) s = s.arg(arguments[i]); return s }
  function share(what) {
    Quickshell.execDetached(["omarchy", "share", what])
    // The share menu opens its own picker; the island steps out of the way.
    if (island) island.close()
  }

  property bool running: false
  Process {
    id: check
    command: ["pgrep", "-x", "localsend"]
    onExited: function(code) { page.running = code === 0 }
  }
  Timer { interval: 3000; repeat: true; running: page.live; triggeredOnStart: true; onTriggered: check.running = true }

  // The settings file also holds LocalSend's private key: Agora.localSend keeps
  // only the alias and the receive history.
  property var ls: ({ alias: "", last: null })
  FileView {
    path: Quickshell.env("HOME") + "/.local/share/org.localsend.localsend_app/shared_preferences.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: page.ls = Agora.localSend(text(), Date.now())
    onLoadFailed: page.ls = { alias: "", last: null }
  }
  property date today: new Date()
  Timer { interval: 60000; repeat: true; running: page.live; onTriggered: page.today = new Date() }
  onLiveChanged: if (live) today = new Date()
  readonly property string last: {
    var l = ls.last
    if (!l) return ""
    var what = l.kind === "image" ? (l.count === 1 ? t("localsend.image1") : fmt(t("localsend.imageN"), l.count))
             : l.kind === "video" ? (l.count === 1 ? t("localsend.video1") : fmt(t("localsend.videoN"), l.count))
             : (l.count === 1 ? t("localsend.file1") : fmt(t("localsend.fileN"), l.count))
    var m = Math.max(0, Math.floor((today.getTime() - l.at) / 60000))
    var when = m < 1 ? t("localsend.justNow") : m < 60 ? fmt(t("localsend.minAgo"), m) : fmt(t("localsend.hoursAgo"), Math.floor(m / 60))
    return fmt(t("localsend.got"), what, when, l.from)
  }

  PageHeader {
    title: page.t("page.localsend")
    font: page.uiFont
    Button {
      focusable: true
      fontFamily: page.uiFont
      text: page.running ? page.t("localsend.show") : page.t("localsend.open")
      bordered: true
      onClicked: { Quickshell.execDetached(["uwsm-app", "--", "localsend"]); if (page.island) page.island.close() }
    }
  }

  Box {
    font: page.uiFont
    spacing: 0
    Item {
      width: parent.width
      height: Math.max(Style.space(44), about.implicitHeight + Style.space(8))
      Icon {
        id: mark
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        name: "send"
        color: page.ink
        opacity: page.running ? 1 : 0.55
        size: Style.space(16)
      }
      Column {
        id: about
        anchors.left: mark.right
        anchors.leftMargin: Style.space(12)
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(2)
        Text {
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: !page.running ? page.t("localsend.closedShort")
                : page.ls.alias ? page.t("page.localsend") + " · " + page.fmt(page.t("localsend.visibleAs"), page.ls.alias)
                : page.t("page.localsend")
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Style.font.body
          font.weight: Font.DemiBold
        }
        Text {
          width: parent.width
          wrapMode: Text.Wrap
          textFormat: Text.PlainText
          text: page.running ? page.t("localsend.running") : page.t("localsend.closed")
          color: page.ink
          opacity: T.secondary
          font.family: Style.font.family
          font.pixelSize: Style.font.bodySmall
        }
      }
    }
    Item {
      visible: page.last !== ""
      width: parent.width
      height: visible ? Style.space(38) : 0
      Rectangle { width: parent.width; height: 1; color: Commons.Util.alpha(page.ink, T.divider) }
      Icon {
        id: gotIcon
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        name: "download"
        color: page.ink
        size: Style.space(16)
      }
      Text {
        id: gotLabel
        anchors.left: gotIcon.right
        anchors.leftMargin: Style.space(12)
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.t("localsend.lastReceive")
        color: page.ink
        font.family: page.uiFont
        font.pixelSize: Style.font.body
        font.weight: Font.DemiBold
      }
      Text {
        anchors.left: gotLabel.right
        anchors.leftMargin: Style.space(8)
        anchors.right: parent.right
        anchors.baseline: gotLabel.baseline
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: "· " + page.last
        color: page.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
    }
    Item {
      width: parent.width
      height: receiveHint.implicitHeight + Style.space(20)
      Rectangle { width: parent.width; height: 1; color: Commons.Util.alpha(page.ink, T.divider) }
      Text {
        id: receiveHint
        anchors.left: parent.left
        anchors.leftMargin: Style.space(29)
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        text: page.t("localsend.receiveHint")
        color: page.ink
        opacity: T.secondary
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }
    }
  }

  Box {
    title: page.t("localsend.send")
    font: page.uiFont
    Text {
      width: parent.width
      wrapMode: Text.Wrap
      textFormat: Text.PlainText
      text: page.t("localsend.sendHint")
      color: page.ink
      opacity: T.secondary
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
    }
    Flow {
      width: parent.width
      spacing: Style.space(8)
      AccentButton {
        icon: "file"
        text: page.t("localsend.sendFile")
        font: page.uiFont
        onClicked: page.share("file")
      }
      Button {
        focusable: true
        fontFamily: page.uiFont
        text: page.t("localsend.sendFolder")
        bordered: true
        onClicked: page.share("folder")
      }
      Button {
        focusable: true
        fontFamily: page.uiFont
        text: page.t("localsend.sendClipboard")
        bordered: true
        onClicked: page.share("clipboard")
      }
    }
  }
}
