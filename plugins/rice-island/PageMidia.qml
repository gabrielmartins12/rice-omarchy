import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Mpris
import Quickshell.Services.Pipewire
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
import "Pages.js" as Pages
import "Tokens.js" as T

// Media: what is playing, where it is, the controls the player accepts, which
// player, and which output it plays on (same list and command as the Som page).
// The card is Agora's, bigger; play/pause is the page's one accent.
Page {
  id: page

  readonly property var players: Mpris.players ? Mpris.players.values : []
  // A player picked by hand wins while it exists; otherwise the one playing.
  property string chosen: ""
  readonly property var player: {
    for (var i = 0; i < players.length; i++) if (players[i] && players[i].dbusName === chosen) return players[i]
    return Model.pickPlayer(players) || players[0] || null
  }
  readonly property bool timed: !!player && player.lengthSupported && player.length > 0

  // Mpris does not push the position; ask for it while someone is looking.
  Timer {
    interval: 1000
    repeat: true
    running: page.live && !!page.player && page.player.isPlaying
    onTriggered: page.player.positionChanged()
  }

  readonly property var nodes: Pipewire.nodes ? Pipewire.nodes.values : []
  readonly property var names: nodes.map(function(n) { return n ? String(n.name) : "" })
  property var availability: ({})
  readonly property var sinks: nodes.filter(function(n) {
    return n && n.isSink && !n.isStream && !AudioNodes.platformHides(n.name, page.names) && page.availability[n.name] !== "0"
  })
  PwObjectTracker { objects: page.sinks.concat([Pipewire.defaultAudioSink].filter(Boolean)) }
  Process {
    running: true
    command: ["omarchy-audio-sink-availability"]
    stdout: StdioCollector { onStreamFinished: page.availability = Pages.parseKv(text) }
  }
  function sinkLabel(n) {
    var p = n.properties || {}
    return n.nickname || p["node.nick"] || p["device.profile.description"] || n.description || n.name
  }
  function useSink(id) {
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i]
      if (n && String(n.id) === id) {
        Pipewire.preferredDefaultAudioSink = n
        Quickshell.execDetached(["omarchy-audio-output-set-default", String(n.id), String(n.name)])
        return
      }
    }
  }


  PageHeader {
    title: page.t("page.midia")
    font: page.uiFont
  }

  Box {
    visible: !page.player
    font: page.uiFont
    Row {
      spacing: Style.space(10)
      Icon { anchors.verticalCenter: parent.verticalCenter; name: "music"; color: page.ink; opacity: 0.55; size: Style.space(16) }
      Text {
        anchors.verticalCenter: parent.verticalCenter
        textFormat: Text.PlainText
        text: page.t("midia.empty")
        color: page.ink
        opacity: T.secondary
        font.family: page.uiFont
        font.pixelSize: Style.font.body
      }
    }
  }

  Box {
    visible: !!page.player
    font: page.uiFont
    Item {
      width: parent.width
      height: Style.space(160)

      Cover { id: cover; player: page.player; size: Style.space(160) }

      Column {
        anchors.left: cover.right
        anchors.leftMargin: Style.space(20)
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: Style.space(8)
        Text {
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.player ? (page.player.trackTitle || page.player.identity || "") : ""
          color: page.ink
          font.family: page.uiFont
          font.pixelSize: Math.round(Style.font.heading * 1.125)
          font.weight: Font.DemiBold
        }
        Text {
          visible: text !== ""
          width: parent.width
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: page.player ? [page.player.trackArtist, page.player.identity].filter(function(s) { return !!s }).join(" · ") : ""
          color: page.ink
          opacity: T.secondary
          font.family: Style.font.family
          font.pixelSize: Style.font.body
        }

        // Progress, as on Agora: click the bar to jump when the player can seek.
        Item {
          visible: page.timed
          width: parent.width
          height: Style.space(22)
          Text {
            id: now
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            textFormat: Text.PlainText
            text: page.timed ? Pages.clock(page.player.position) : ""
            color: page.ink
            opacity: T.secondary
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.features: { "tnum": 1 }
          }
          Meter {
            anchors.left: now.right
            anchors.leftMargin: Style.space(10)
            anchors.right: total.left
            anchors.rightMargin: Style.space(10)
            anchors.verticalCenter: parent.verticalCenter
            player: page.player
          }
          Text {
            id: total
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            textFormat: Text.PlainText
            text: page.timed ? Pages.clock(page.player.length) : ""
            color: page.ink
            opacity: T.secondary
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.features: { "tnum": 1 }
          }
        }

        Row {
          spacing: Style.space(8)
          GhostIcon {
            anchors.verticalCenter: parent.verticalCenter
            visible: !!page.player && page.player.shuffleSupported
            icon: "shuffle"
            tip: page.t("midia.shuffle")
            on: !!page.player && page.player.shuffle
            onClicked: page.player.shuffle = !page.player.shuffle
          }
          GhostIcon {
            anchors.verticalCenter: parent.verticalCenter
            icon: "prev"
            tip: page.t("midia.previous")
            enabled: !!page.player && page.player.canGoPrevious
            onClicked: page.player.previous()
          }
          AccentButton {
            width: Style.space(48)
            height: width
            icon: page.player && page.player.isPlaying ? "pause" : "play"
            tooltip: page.player && page.player.isPlaying ? page.t("midia.pause") : page.t("midia.play")
            enabled: !!page.player && page.player.canTogglePlaying
            onClicked: page.player.togglePlaying()
          }
          GhostIcon {
            anchors.verticalCenter: parent.verticalCenter
            icon: "next"
            tip: page.t("midia.next")
            enabled: !!page.player && page.player.canGoNext
            onClicked: page.player.next()
          }
          GhostIcon {
            anchors.verticalCenter: parent.verticalCenter
            visible: !!page.player && page.player.loopSupported
            icon: page.player && page.player.loopState === MprisLoopState.Track ? "repeat1" : "repeat"
            tip: page.t("midia.repeat")
            on: !!page.player && page.player.loopState !== MprisLoopState.None
            onClicked: page.player.loopState = page.player.loopState === MprisLoopState.None ? MprisLoopState.Playlist
                                             : page.player.loopState === MprisLoopState.Playlist ? MprisLoopState.Track : MprisLoopState.None
          }
        }
      }
    }
  }

  Box {
    font: page.uiFont
    spacing: 0
    SettingRow {
      visible: page.players.length > 1
      label: page.t("midia.player")
      font: page.uiFont
      Dropdown {
        width: parent.width
        showLabel: false
        options: page.players.map(function(p) { return { value: String(p.dbusName), label: String(p.identity || p.dbusName) } })
        value: page.player ? String(page.player.dbusName) : ""
        onChanged: function(value) { page.chosen = value }
      }
    }
    SettingRow {
      divider: page.players.length > 1
      label: page.t("midia.output")
      font: page.uiFont
      Dropdown {
        width: parent.width
        showLabel: false
        options: page.sinks.map(function(n) { return { value: String(n.id), label: page.sinkLabel(n) } })
        value: Pipewire.defaultAudioSink ? String(Pipewire.defaultAudioSink.id) : ""
        onChanged: function(value) { page.useSink(value) }
      }
    }
  }
}
