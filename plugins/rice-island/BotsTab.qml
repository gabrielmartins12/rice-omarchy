import QtQuick
import QtQuick.Controls as QQC
import QtQuick.Effects
import Quickshell
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model
import "Tokens.js" as T

// Split bots workspace inspired by a clean two-pane team chat:
// left sidebar ("Todos" global stream + every bot), right conversation pane
// with message bubbles and a rounded composer pill (input + mic + send).
Item {
  id: tab
  property var island: null
  property var strings: null
  readonly property bool live: !!island && island.opened && visible
  readonly property var agents: island ? island.agents : null
  readonly property var team: agents ? agents.team : []
  readonly property var bots: agents ? agents.bots : ({})
  readonly property var queue: agents && agents.queue ? agents.queue : []
  readonly property var voice: agents ? agents.voice : ({ on: true, speaking: false })
  readonly property var maestro: agents ? agents.maestro : null
  readonly property var chatMessages: agents && agents.chatMessages ? agents.chatMessages : []
  readonly property var usage: {
    var out = {}
    Model.usageView(agents ? agents.usage : {}, tab.team, Date.now()).forEach(function(v) { out[v.agent] = v })
    return out
  }
  readonly property string home: Quickshell.env("HOME")
  readonly property string riceBin: home + "/.config/omarchy/rice/bin/"
  readonly property string uiFont: island ? island.uiFont : Style.font.family
  readonly property color ink: Commons.Color.foreground

  // "all" = global stream across all bots; otherwise a bot id.
  property string channel: "all"
  property string search: ""
  property string result: ""
  readonly property var archived: agents && agents.archived ? agents.archived : []
  property bool showArchived: false
  readonly property string shelfError: agents ? agents.shelfError : ""
  onShelfErrorChanged: if (shelfError) show(shelfError)
  readonly property bool creating: island ? island.botForm : false

  readonly property var selectedBot: tab.channel === "all" ? null
    : tab.team.filter(function(b) { return b.id === tab.channel })[0] || null
  readonly property var sendTargetBot: tab.selectedBot
    || tab.team.filter(function(b) { return b.maestro })[0]
    || tab.team[0] || null
  readonly property var filteredTeam: {
    var q = tab.search.trim().toLowerCase()
    if (!q) return tab.team
    return tab.team.filter(function(b) {
      return String(b.name || "").toLowerCase().indexOf(q) >= 0
          || String(b.agent || "").toLowerCase().indexOf(q) >= 0
    })
  }
  readonly property var visibleMessages: Model.channelMessages(tab.chatMessages, tab.channel)
  readonly property var lastGlobalMessage: tab.chatMessages.length ? tab.chatMessages[tab.chatMessages.length - 1] : null

  readonly property Item view: { var p = parent; while (p && p.contentY === undefined) p = p.parent; return p }
  implicitHeight: view ? Math.max(Style.space(420), view.height - Style.space(8)) : Style.space(460)
  height: implicitHeight

  onLiveChanged: {
    if (live && agents && agents.checkMaestro) { agents.checkMaestro(); agents.reloadTeam() }
    if (live) Qt.callLater(function() { if (!tab.creating) field.forceActiveFocus() })  // ready to type, as in Claude's chat
  }
  // Messages already on screen for this channel: only what comes after slides in.
  property int settled: 0
  property string settledChannel: ""
  onVisibleMessagesChanged: Qt.callLater(function() {
    tab.settled = tab.visibleMessages.length
    tab.settledChannel = tab.channel
    tab.scrollToEnd()
  })
  readonly property bool moving: tab.live && Style.duration(100) > 0
  readonly property var busyBots: tab.team.filter(function(b) {
    return (tab.channel === "all" || b.id === tab.channel) && tab.busyState(b.id) !== ""
  })
  // The message being sent, until the conversation note shows it.
  readonly property string pendingText: {
    if (!tab.agents || !tab.agents.sending) return ""
    if (tab.channel !== "all" && tab.channel !== tab.agents.sendingBot) return ""
    var text = tab.agents.sendingText
    for (var i = tab.chatMessages.length - 1; i >= 0; i--)
      if (tab.chatMessages[i].kind === "user") return Model.splitFiles(tab.chatMessages[i].text).text === text ? "" : text
    return text
  }

  function t(key) { return strings ? strings.t(key) : "" }
  function show(text) { tab.result = text; resultTimer.restart() }
  function requestFor(id) { return tab.queue.filter(function(r) { return r.bot === id })[0] || null }
  function lastForBot(id) {
    for (var i = tab.chatMessages.length - 1; i >= 0; i--) {
      if (tab.chatMessages[i].botId === id) return tab.chatMessages[i]
    }
    return null
  }
  // "" when the bot is at rest; a message on its way counts as thinking.
  function busyState(id) {
    var s = (tab.bots[id] || {}).state || "idle"
    if (s === "thinking" || s === "working" || s === "talking" || s === "waiting") return s
    return tab.agents && tab.agents.sending && tab.agents.sendingBot === id ? "thinking" : ""
  }
  function stateText(s) { return tab.t("status." + (s === "talking" ? "working" : s)) }
  function botById(id) {
    return tab.team.filter(function(b) { return b.id === id })[0] || null
  }
  function oneLine(s) {
    return String(s || "").replace(/\s+/g, " ").trim()
  }
  function scrollToEnd() {
    if (!tab.follow || feed.count === 0) return
    tab.autoScrolling = true
    feed.positionViewAtEnd()
    tab.autoScrolling = false
  }
  property bool autoScrolling: false
  function voiceAction() {
    var args = !tab.voice.on ? ["voz", "on"] : tab.voice.speaking ? ["calar"] : ["voz", "off"]
    Quickshell.execDetached([tab.riceBin + "rice-maestro"].concat(args))
  }
  // The voice shortcut: the Maestro's chat with the field ready; only its own text is sent back.
  function armTalk() {
    var m = tab.team.filter(function(b) { return b.maestro })[0]
    if (!tab.agents || !tab.agents.talkArmed || !m) return  // the team may arrive after the page
    tab.agents.talkArmed = false
    tab.channel = m.id
    Qt.callLater(function() { field.forceActiveFocus() })
  }
  Component.onCompleted: armTalk()
  onTeamChanged: armTalk()
  function send() {
    var files = tab.attachments.slice()
    var text = field.text.trim() || (files.length ? tab.t("chat.seeFiles") : "")
    var bot = tab.sendTargetBot ? tab.sendTargetBot.id : ""
    if (!text || !bot || !tab.agents) return
    var choice = Object.assign({}, tab.choice, { files: files })
    if (!tab.agents.sendToBot(bot, text, choice)) return
    field.text = ""
    tab.agents.attachments = []
    tab.follow = true
    sentTimer.restart()
  }
  readonly property var attachments: agents ? agents.attachments : []
  readonly property var choice: agents && sendTargetBot ? agents.pickFor(sendTargetBot.id) : ({})
  // The bot this chat sends to is at work on a message from here: Esc and the stop button end it.
  readonly property bool workingHere: !!agents && agents.sending && !!sendTargetBot && agents.sendingBot === sendTargetBot.id
  onSendTargetBotChanged: if (agents && sendTargetBot) agents.loadModels(sendTargetBot.agent)
  // the models the agent says it has right now (`rice-bot modelos`), and the efforts of the one in use
  readonly property var liveModels: agents && sendTargetBot ? agents.modelLists[sendTargetBot.agent] || [] : []
  readonly property var liveEfforts: sendTargetBot
    ? Model.effortsFor(sendTargetBot.agent, liveModels, choice.model || sendTargetBot.model || "") : []
  // The feed sticks to the newest message only while you are at the bottom; scroll up and it stays put.
  property bool follow: true
  function act(line, bot, request) {
    if (line.action === "request" && request) {
      tab.agents.showRequest(request.request_id)
      if (tab.island) tab.island.close()
    } else if (line.action === "login") {
      var argv = Model.loginCommand(bot.agent)
      if (argv.length) Quickshell.execDetached(argv)
    }
  }

  // Bot create / edit form takes over cleanly while open.
  Loader {
    anchors.fill: parent
    active: tab.creating
    visible: active
    source: "BotForm.qml"
    onLoaded: {
      item.island = Qt.binding(function() { return tab.island })
      item.strings = Qt.binding(function() { return tab.strings })
      item.editing = tab.island ? tab.island.botEdit : null
      item.done.connect(function() { if (tab.island) tab.island.botForm = false })
    }
  }

  // Two-pane workspace
  Row {
    anchors.fill: parent
    visible: !tab.creating
    spacing: 0

    // ---- LEFT SIDEBAR ----
    Item {
      id: sidebar
      width: Math.max(Style.space(185), Math.min(Style.space(235), Math.round(parent.width * 0.34)))
      height: parent.height

      Column {
        id: sideTop
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.rightMargin: Style.space(10)
        spacing: Style.space(8)

        // Header + new bot (+)
        Item {
          width: parent.width
          height: Style.space(32)
          Text {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            textFormat: Text.PlainText
            text: tab.t("page.bots")
            color: tab.ink
            font.family: tab.uiFont
            font.pixelSize: Math.round(Style.font.heading * 1.05)
            font.weight: Font.DemiBold
          }
          GhostIcon {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            icon: "plus"
            tip: tab.t("bots.new")
            onClicked: if (tab.island) { tab.island.botEdit = null; tab.island.botForm = true }
          }
        }

        // Search input
        Rectangle {
          width: parent.width
          height: Style.space(34)
          radius: Style.cornerRadius
          color: Commons.Util.alpha(tab.ink, T.surface)
          border.width: 1
          border.color: searchField.activeFocus ? Commons.Util.alpha(tab.ink, 0.25) : "transparent"

          TextField {
            id: searchField
            anchors.fill: parent
            anchors.leftMargin: Style.space(6)
            anchors.rightMargin: Style.space(6)
            background: Item {}
            placeholderText: tab.t("bots.search")
            font.family: tab.uiFont
            font.pixelSize: Style.font.body
            onTextChanged: tab.search = text
          }
        }

        // Pinned "Todos" (global channel)
        Item {
          id: allRow
          width: parent.width
          height: Style.space(52)
          readonly property bool chosen: tab.channel === "all"
          activeFocusOnTab: true
          Keys.onReturnPressed: { tab.channel = "all"; field.forceActiveFocus() }
          Keys.onEnterPressed: { tab.channel = "all"; field.forceActiveFocus() }
          Accessible.name: tab.t("bots.all")
          FocusRing { anchors.margins: 0 }

          Rectangle {
            anchors.fill: parent
            radius: Style.cornerRadius
            color: Commons.Util.alpha(tab.ink, allRow.chosen ? T.current : allArea.containsMouse ? T.hover : 0)
          }
          MouseArea {
            id: allArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
              tab.channel = "all"
              if (tab.agents && tab.agents.refreshChat) tab.agents.refreshChat()
              field.forceActiveFocus()
            }
          }
          // Everyone: a huddle of the first bots of the team.
          Item {
            id: allIcon
            x: Style.space(6)
            anchors.verticalCenter: parent.verticalCenter
            width: Style.space(34)
            height: width
            Repeater {
              model: tab.team.slice(0, 3)
              BotFace {
                required property var modelData
                required property int index
                x: [Style.space(7), 0, Style.space(14)][index]
                y: [0, Style.space(13), Style.space(13)][index]
                bot: modelData
                state: "idle"
                size: Style.space(20)
                frozen: true
              }
            }
            Icon { visible: tab.team.length === 0; anchors.centerIn: parent; name: "bot"; size: Style.space(16) }
          }
          Column {
            anchors.left: allIcon.right
            anchors.leftMargin: Style.space(10)
            anchors.right: parent.right
            anchors.rightMargin: Style.space(8)
            anchors.verticalCenter: parent.verticalCenter
            spacing: Style.space(1)

            Row {
              width: parent.width
              spacing: Style.space(6)
              Text {
                textFormat: Text.PlainText
                text: tab.t("bots.all")
                color: tab.ink
                width: parent.width - allTime.width - parent.spacing
                elide: Text.ElideRight
                font.family: tab.uiFont
                font.pixelSize: Style.font.body
                font.weight: Font.DemiBold
              }
              Text {
                id: allTime
                textFormat: Text.PlainText
                text: tab.lastGlobalMessage ? tab.lastGlobalMessage.time : ""
                color: tab.ink
                opacity: T.secondary
                font.family: tab.uiFont
                font.pixelSize: Style.font.caption
                font.features: { "tnum": 1 }
              }
            }
            Text {
              width: parent.width
              elide: Text.ElideRight
              textFormat: Text.PlainText
              text: tab.lastGlobalMessage ? tab.oneLine(tab.lastGlobalMessage.text) : tab.t("bots.allNote")
              color: tab.ink
              opacity: T.secondary
              font.family: tab.uiFont
              font.pixelSize: Style.font.caption
            }
          }
        }
      }

      // Scrollable bots list
      Flickable {
        anchors.top: sideTop.bottom
        anchors.topMargin: Style.space(4)
        anchors.bottom: sideFoot.top
        anchors.bottomMargin: Style.space(6)
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.rightMargin: Style.space(10)
        clip: true
        contentHeight: sideList.implicitHeight
        boundsBehavior: Flickable.StopAtBounds

        Column {
          id: sideList
          width: parent.width
          spacing: Style.space(2)

          Note {
            visible: tab.team.length === 0
            text: tab.t("bots.empty")
          }

          Repeater {
            model: tab.filteredTeam

            Item {
              id: member
              required property var modelData
              readonly property var st: tab.bots[modelData.id] || ({ state: "idle" })
              readonly property var lastMsg: tab.lastForBot(modelData.id)
              readonly property var req: tab.requestFor(modelData.id)
              readonly property bool chosen: tab.channel === modelData.id
              activeFocusOnTab: true
              Keys.onReturnPressed: { tab.channel = modelData.id; field.forceActiveFocus() }
              Keys.onEnterPressed: { tab.channel = modelData.id; field.forceActiveFocus() }
              Accessible.name: modelData.name
              FocusRing { anchors.margins: 0 }
              width: parent.width
              height: Style.space(52)

              Rectangle {
                anchors.fill: parent
                radius: Style.cornerRadius
                color: Commons.Util.alpha(tab.ink, member.chosen ? T.current : pickArea.containsMouse ? T.hover : 0)
              }
              MouseArea {
                id: pickArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                  tab.channel = member.modelData.id
                  field.forceActiveFocus()
                }
              }

              BotFace {
                id: face
                x: Style.space(6)
                anchors.verticalCenter: parent.verticalCenter
                bot: member.modelData
                state: tab.busyState(member.modelData.id) || member.st.state || "idle"
                size: Style.space(34)
                frozen: !tab.live
              }

              Column {
                anchors.left: face.right
                anchors.leftMargin: Style.space(9)
                anchors.right: parent.right
                anchors.rightMargin: Style.space(8)
                anchors.verticalCenter: parent.verticalCenter
                spacing: Style.space(1)

                Row {
                  width: parent.width
                  spacing: Style.space(6)
                  Text {
                    textFormat: Text.PlainText
                    text: member.modelData.name
                    color: tab.ink
                    width: parent.width - mTime.width - parent.spacing
                    elide: Text.ElideRight
                    font.family: tab.uiFont
                    font.pixelSize: Style.font.body
                    font.weight: Font.DemiBold
                  }
                  Text {
                    id: mTime
                    textFormat: Text.PlainText
                    text: member.lastMsg ? member.lastMsg.time : ""
                    color: tab.ink
                    opacity: T.secondary
                    font.family: tab.uiFont
                    font.pixelSize: Style.font.caption
                    font.features: { "tnum": 1 }
                  }
                }
                Text {
                  width: parent.width
                  elide: Text.ElideRight
                  textFormat: Text.PlainText
                  text: member.req ? tab.t("bots.seeRequest")
                      : tab.busyState(member.modelData.id) ? tab.stateText(tab.busyState(member.modelData.id)) + "…"
                      : member.lastMsg ? tab.oneLine(member.lastMsg.text)
                      : member.st.task ? tab.oneLine(member.st.task)
                      : Model.agentLook(member.modelData.agent).name
                  color: member.lastMsg && member.lastMsg.kind === "fail" ? Commons.Color.accent : tab.ink
                  opacity: member.lastMsg && member.lastMsg.kind === "fail" ? 0.95 : T.secondary
                  font.family: tab.uiFont
                  font.pixelSize: Style.font.caption
                }
              }
            }
          }

          // Archived toggle inside sidebar
          Item {
            visible: tab.archived.length > 0
            width: parent.width
            height: Style.space(30)
            Text {
              anchors.left: parent.left
              anchors.leftMargin: Style.space(8)
              anchors.verticalCenter: parent.verticalCenter
              textFormat: Text.PlainText
              text: tab.t("bots.archived") + " · " + tab.archived.length
              color: tab.ink
              opacity: T.secondary
              font.family: tab.uiFont
              font.pixelSize: Style.font.caption
            }
            Ghost {
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              label: tab.t(tab.showArchived ? "bots.hide" : "bots.show")
              icon: "chev"
              trailing: true
              turn: tab.showArchived ? 90 : 0
              onClicked: tab.showArchived = !tab.showArchived
            }
          }
          Repeater {
            model: tab.showArchived ? tab.archived : []
            Item {
              id: kept
              required property var modelData
              width: parent.width
              height: Style.space(36)
              Text {
                anchors.left: parent.left
                anchors.leftMargin: Style.space(8)
                anchors.right: restoreBtn.left
                anchors.rightMargin: Style.space(6)
                anchors.verticalCenter: parent.verticalCenter
                elide: Text.ElideRight
                textFormat: Text.PlainText
                text: kept.modelData.name
                color: tab.ink
                opacity: T.secondary
                font.family: tab.uiFont
                font.pixelSize: Style.font.caption
              }
              GhostIcon {
                id: restoreBtn
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                icon: "plus"
                tip: tab.t("bots.restore")
                onClicked: tab.agents.shelf("restore", kept.modelData.id)
              }
            }
          }
        }
      }

      // Sidebar footer: voice toggle + maestro indicator
      Item {
        id: sideFoot
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.rightMargin: Style.space(10)
        height: Style.space(36)

        Hairline { anchors.top: parent.top }

        Text {
          anchors.left: parent.left
          anchors.leftMargin: Style.space(6)
          anchors.right: voiceBtn.left
          anchors.rightMargin: Style.space(6)
          anchors.verticalCenter: parent.verticalCenter
          elide: Text.ElideRight
          textFormat: Text.PlainText
          text: tab.maestro
                ? [tab.t("bots.maestro"), Model.agentLook(String(tab.maestro.agent || "")).name].join(" · ")
                : tab.t("bots.noMaestro")
          color: tab.ink
          opacity: T.secondary
          font.family: tab.uiFont
          font.pixelSize: Style.font.caption
        }

        GhostIcon {
          id: voiceBtn
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          icon: !tab.voice.on ? "mute" : tab.voice.speaking ? "stop" : "vol"
          tip: tab.t(!tab.voice.on ? "bots.voiceOn" : tab.voice.speaking ? "bots.silence" : "bots.voiceOff")
          onClicked: tab.voiceAction()
        }
      }
    }

    // Vertical divider
    Rectangle {
      width: 1
      height: parent.height
      color: Commons.Util.alpha(tab.ink, T.divider)
    }

    // ---- RIGHT CONVERSATION PANE ----
    Item {
      id: mainPane
      width: parent.width - sidebar.width - 1
      height: parent.height

      // Header
      Item {
        id: paneHead
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.leftMargin: Style.space(14)
        anchors.right: parent.right
        height: Style.space(44)

        BotFace {
          id: headFace
          visible: !!tab.selectedBot
          anchors.left: parent.left
          anchors.verticalCenter: parent.verticalCenter
          bot: tab.selectedBot || ({})
          state: !tab.selectedBot ? "idle" : tab.busyState(tab.selectedBot.id) || (tab.bots[tab.selectedBot.id] || {}).state || "idle"
          size: Style.space(28)
          frozen: !tab.live
        }

        Row {
          anchors.left: headFace.visible ? headFace.right : parent.left
          anchors.leftMargin: headFace.visible ? Style.space(8) : 0
          anchors.right: headActions.left
          anchors.rightMargin: Style.space(12)
          anchors.verticalCenter: parent.verticalCenter
          spacing: Style.space(8)

          Text {
            id: headName
            textFormat: Text.PlainText
            text: tab.selectedBot ? tab.selectedBot.name : tab.t("bots.all")
            color: tab.ink
            font.family: tab.uiFont
            font.pixelSize: Style.font.subtitle
            font.weight: Font.DemiBold
          }
          // "Claude · Opus 5.5": the agent and the model this chat sends to (the picked one, else the bot's).
          Text {
            anchors.baseline: headName.baseline
            width: Math.max(0, parent.width - headName.width - parent.spacing)
            elide: Text.ElideRight
            textFormat: Text.PlainText
            text: !tab.selectedBot ? tab.t("bots.allNote")
                  : [Model.agentLook(tab.selectedBot.agent).name,
                     Model.modelName(tab.choice.model || tab.selectedBot.model || "", tab.liveModels)]
                    .filter(function(x) { return x }).join(" · ")
            color: tab.ink
            opacity: T.secondary
            font.family: tab.uiFont
            font.pixelSize: Style.font.caption
          }
        }

        Row {
          id: headActions
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          spacing: Style.space(4)

          // A fresh conversation: the bot stops rereading the old one (it grows and costs more each message).
          GhostIcon {
            visible: !!tab.selectedBot
            icon: "rotate"
            tip: tab.t("chat.newChat")
            onClicked: {
              Quickshell.execDetached([tab.riceBin + "rice-bot", "nova", tab.selectedBot.id])
              tab.show(Model.put(tab.t("chat.newChatDone"), tab.selectedBot.name))
            }
          }
          GhostIcon {
            visible: !!tab.selectedBot && Model.canGoBack(tab.chatMessages, tab.selectedBot.id)
            icon: "undo"
            tip: tab.t("chat.goBack")
            onClicked: {
              Quickshell.execDetached([tab.riceBin + "rice-bot", "voltar", tab.selectedBot.id])
              tab.show(Model.put(tab.t("chat.goBackDone"), tab.selectedBot.name))
            }
          }
          GhostIcon {
            visible: !!tab.selectedBot
            icon: "edit"
            tip: tab.t("bots.edit")
            onClicked: { tab.island.botEdit = tab.selectedBot; tab.island.botForm = true }
          }
          GhostIcon {
            visible: !!tab.selectedBot
            icon: "archive"
            tip: tab.t("bots.archive")
            onClicked: tab.island.confirm(Model.put(tab.t("bots.archiveAsk"), tab.selectedBot.name), tab.t("bots.archive"),
                                          function() { tab.agents.shelf("archive", tab.selectedBot.id); tab.channel = "all" })
          }
          GhostIcon {
            visible: !!tab.selectedBot
            icon: "trash"
            tip: tab.t("bots.remove")
            onClicked: tab.island.confirm(Model.put(tab.t("bots.removeAsk"), tab.selectedBot.name), tab.t("bots.remove"),
                                          function() { tab.agents.shelf("remove", tab.selectedBot.id); tab.channel = "all" })
          }
        }

        Hairline { anchors.bottom: parent.bottom }
      }

      // The conversation: each bot speaks as a named block (face, name, time, prose),
      // the owner in a bubble at the right. No bubble around a bot's prose.
      ListView {
        id: feed
        anchors.top: paneHead.bottom
        anchors.bottom: composerWrap.top
        anchors.bottomMargin: Style.space(8)
        anchors.left: parent.left
        anchors.leftMargin: Style.space(14)
        anchors.right: parent.right
        clip: true
        model: tab.visibleMessages
        boundsBehavior: Flickable.StopAtBounds
        onCountChanged: Qt.callLater(tab.scrollToEnd)
        onContentHeightChanged: Qt.callLater(tab.scrollToEnd)
        onContentYChanged: if (!tab.autoScrolling && (moving || dragging || flicking || wheel.active)) tab.follow = atYEnd
        onMovementEnded: tab.follow = atYEnd
        WheelHandler {
          id: wheel
          property bool active: false
          onWheel: function(event) {
            active = true
            feed.contentY = Math.max(feed.originY, Math.min(feed.originY + feed.contentHeight - feed.height,
                                                            feed.contentY - event.angleDelta.y))
            active = false
            tab.follow = feed.atYEnd
          }
        }

        // Nothing said yet: the bot itself, awake, and one line.
        Column {
          visible: tab.visibleMessages.length === 0 && !tab.busyBots.length && !tab.pendingText
          anchors.centerIn: parent
          width: parent.width * 0.8
          spacing: Style.space(10)
          BotFace {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: !!tab.sendTargetBot
            bot: tab.sendTargetBot || ({})
            state: "idle"
            size: Style.space(56)
            frozen: !tab.live
          }
          Note {
            horizontalAlignment: Text.AlignHCenter
            text: tab.t("bots.chatEmpty")
          }
        }

        delegate: Item {
          id: row
          required property var modelData
          required property int index
          readonly property bool isUser: modelData.kind === "user"
          readonly property bool isDecision: modelData.kind === "decision"
          readonly property bool isFail: modelData.kind === "fail"
          readonly property bool isTask: modelData.kind === "task"
          readonly property var botObj: modelData.botId ? tab.botById(modelData.botId) : null
          readonly property var prev: index > 0 ? tab.visibleMessages[index - 1] : null
          // A bot that keeps talking shows its face and name once.
          readonly property bool lead: !prev || prev.kind !== modelData.kind || prev.botId !== modelData.botId
          readonly property int gap: index === 0 ? Style.space(10) : lead ? Style.space(14) : Style.space(4)
          width: feed.width
          height: gap + (isDecision ? decPill.height : isUser ? userBubble.height : botRow.height)

          transform: Translate { id: slide }
          Component.onCompleted: if (index >= tab.settled && tab.settledChannel === tab.channel) enter.start()
          ParallelAnimation {
            id: enter
            NumberAnimation { target: row; property: "opacity"; from: 0; to: 1; duration: Style.duration(200) }
            NumberAnimation { target: slide; property: "y"; from: Style.space(10); to: 0; duration: Style.duration(280); easing.type: Easing.OutCubic }
          }

          // A decision: a quiet line in the middle.
          Rectangle {
            id: decPill
            visible: row.isDecision
            y: row.gap
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(parent.width * 0.9, decTxt.implicitWidth + Style.space(20))
            height: decTxt.height + Style.space(8)
            radius: Style.cornerRadius
            color: Commons.Util.alpha(tab.ink, T.surface)
            Text {
              id: decTxt
              anchors.centerIn: parent
              width: Math.min(implicitWidth, row.width * 0.82)
              wrapMode: Text.Wrap
              horizontalAlignment: Text.AlignHCenter
              textFormat: Text.PlainText
              text: row.modelData.header + " · " + row.modelData.text
              color: tab.ink
              opacity: T.secondary
              font.family: tab.uiFont
              font.pixelSize: Style.font.caption
            }
          }

          UserBubble {
            id: userBubble
            visible: row.isUser
            y: row.gap
            readonly property var parts: Model.splitFiles(row.modelData.text)
            text: parts.text
            files: parts.files
            note: tab.channel === "all" && row.modelData.botName !== ""
                  ? "→ " + row.modelData.botName + " · " + row.modelData.time : row.modelData.time
          }

          Item {
            id: botRow
            visible: !row.isUser && !row.isDecision
            y: row.gap
            width: parent.width
            height: botCol.height

            BotFace {
              visible: row.lead && !!row.botObj
              bot: row.botObj || ({})
              state: row.isFail ? "blocked" : "idle"
              size: Style.space(28)
              frozen: true
            }

            Column {
              id: botCol
              x: Style.space(38)
              width: parent.width - x - Style.space(8)
              spacing: Style.space(3)

              Row {
                visible: row.lead
                spacing: Style.space(6)
                Text {
                  textFormat: Text.PlainText
                  text: row.isTask ? row.modelData.header : (row.modelData.botName || row.modelData.header)
                  color: row.isTask ? tab.ink : (row.modelData.color || tab.ink)
                  opacity: row.isTask ? T.secondary : 1
                  font.family: tab.uiFont
                  font.pixelSize: Style.font.bodySmall
                  font.weight: Font.DemiBold
                }
                Text {
                  anchors.baseline: parent.children[0].baseline
                  visible: row.modelData.time !== ""
                  textFormat: Text.PlainText
                  text: row.modelData.time
                  color: tab.ink
                  opacity: T.secondary
                  font.family: tab.uiFont
                  font.pixelSize: Style.font.caption
                  font.features: { "tnum": 1 }
                }
              }
              // The reply sits in a box lit in its bot's colour; a failure in the urgent one.
              Rectangle {
                id: box
                readonly property color tint: row.isFail ? Commons.Color.urgent
                                            : row.isTask ? tab.ink : (row.modelData.color || tab.ink)
                width: Math.min(parent.width, said.implicitWidth + Style.space(24))
                height: said.height + Style.space(16)
                radius: Math.round(Style.cornerRadius * 1.4)
                color: Commons.Util.alpha(tint, row.isTask ? T.surface : 0.12)
                border.width: row.isTask ? 0 : 1
                border.color: Commons.Util.alpha(tint, 0.6)
                layer.enabled: !row.isTask
                layer.effect: MultiEffect {
                  shadowEnabled: true
                  shadowColor: box.tint
                  shadowBlur: 1
                  shadowOpacity: 0.55
                  blurMax: 32
                }
                Text {
                  id: said
                  x: Style.space(12)
                  anchors.verticalCenter: parent.verticalCenter
                  width: Math.min(implicitWidth, botCol.width - 2 * x)
                  wrapMode: Text.Wrap
                  textFormat: Text.PlainText
                  text: row.modelData.text
                  color: row.isFail ? Commons.Color.urgent : tab.ink
                  opacity: row.isTask ? T.secondary : 1
                  lineHeight: 1.25
                  font.family: tab.uiFont
                  font.pixelSize: Style.font.body
                }
              }
            }
          }
        }

        // What is happening now: the message on its way and every bot at work.
        footer: Column {
          width: feed.width
          topPadding: tab.pendingText || tab.busyBots.length ? Style.space(14) : 0
          bottomPadding: Style.space(4)
          spacing: Style.space(10)

          UserBubble {
            visible: tab.pendingText !== ""
            text: tab.pendingText
            opacity: 0.6
          }
          Repeater {
            model: tab.busyBots
            WorkingRow { required property var modelData; bot: modelData }
          }
        }
      }

      // Scrolled up: a way back to the newest message.
      Ghost {
        visible: !tab.follow && feed.count > 0
        anchors.horizontalCenter: feed.horizontalCenter
        anchors.bottom: composerWrap.top
        anchors.bottomMargin: Style.space(10)
        icon: "chev"
        turn: 90
        tooltipText: tab.t("chat.latest")
        onClicked: { tab.follow = true; tab.scrollToEnd() }
      }

      // Files dropped from the file manager go into the composer.
      DropArea {
        id: drop
        anchors.fill: parent
        keys: ["text/uri-list"]
        onDropped: function(event) {
          tab.agents.attach(event.urls.map(function(u) { return decodeURIComponent(String(u).replace(/^file:\/\//, "")) })
                              .filter(function(p) { return p.indexOf("/") === 0 }))
          field.forceActiveFocus()
        }
      }

      // Bottom composer pill
      Column {
        id: composerWrap
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.leftMargin: Style.space(14)
        anchors.right: parent.right
        anchors.rightMargin: Style.space(8)
        spacing: Style.space(6)

        Text {
          width: parent.width
          visible: tab.result !== ""
          textFormat: Text.PlainText
          text: tab.result
          color: tab.ink
          opacity: T.secondary
          elide: Text.ElideRight
          font.family: tab.uiFont
          font.pixelSize: Style.font.caption
        }

        // The composer, as in Claude's own chat: files on top, the text growing up to
        // six lines, and a toolbar with attach, mode, model, effort, voice and send/stop.
        Rectangle {
          id: composer
          width: parent.width
          height: box.implicitHeight + Style.space(16)
          radius: Style.cornerRadius
          color: Commons.Util.alpha(tab.ink, T.surface)
          border.width: 1
          border.color: Style.controlBorder(field.activeFocus || drop.containsDrag, field.hovered, tab.ink, Commons.Color.accent)

          Column {
            id: box
            x: Style.space(8)
            y: Style.space(8)
            width: parent.width - 2 * x
            spacing: Style.space(6)

            Flow {
              width: parent.width
              visible: tab.attachments.length > 0
              spacing: Style.space(6)
              Repeater {
                model: tab.attachments
                FileCard {
                  required property var modelData
                  path: modelData
                  removable: true
                  onRemove: tab.agents.detach(modelData)
                }
              }
            }

            Flickable {
              id: fieldView
              width: parent.width
              height: Math.min(field.implicitHeight, Style.space(120))
              contentHeight: field.implicitHeight
              clip: true
              boundsBehavior: Flickable.StopAtBounds
              QQC.TextArea {
                id: field
                width: fieldView.width
                leftPadding: Style.space(4)
                rightPadding: Style.space(4)
                topPadding: Style.space(4)
                bottomPadding: Style.space(4)
                background: null
                wrapMode: TextEdit.Wrap
                textFormat: TextEdit.PlainText
                color: tab.ink
                selectionColor: Commons.Util.alpha(Commons.Color.accent, 0.4)
                placeholderText: Model.put(tab.t("bots.messageTo"), tab.sendTargetBot ? tab.sendTargetBot.name : tab.t("bots.all"))
                placeholderTextColor: Commons.Util.alpha(tab.ink, 0.5)
                font.family: tab.uiFont
                font.pixelSize: Style.font.body
                onCursorRectangleChanged: {
                  var r = cursorRectangle
                  if (r.y < fieldView.contentY) fieldView.contentY = r.y
                  else if (r.y + r.height > fieldView.contentY + fieldView.height) fieldView.contentY = r.y + r.height - fieldView.height
                }
                // Enter sends, Shift+Enter breaks the line; Esc stops the bot at work;
                // Ctrl+V takes copied files or an image before plain text.
                Keys.onPressed: function(event) {
                  if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && !(event.modifiers & Qt.ShiftModifier)) {
                    tab.send(); event.accepted = true
                  } else if (event.key === Qt.Key_Escape && tab.workingHere) {
                    tab.agents.stop(); event.accepted = true
                  } else if (event.key === Qt.Key_Tab || event.key === Qt.Key_Backtab) {
                    field.nextItemInFocusChain(event.key === Qt.Key_Tab).forceActiveFocus(); event.accepted = true
                  } else if (event.key === Qt.Key_V && (event.modifiers & Qt.ControlModifier) && !(event.modifiers & Qt.ShiftModifier)) {
                    tab.agents.fetchFiles("colar"); event.accepted = true
                  }
                }
              }
            }

            Item {
              width: parent.width
              height: Style.space(32)

              Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: Style.space(6)
                GhostIcon {
                  icon: "clip"
                  tip: tab.t("chat.attach")
                  onClicked: {
                    // The picker is a window: the island steps aside and comes back with the files.
                    if (tab.island) { tab.island.backAfterPick = true; tab.island.close() }
                    tab.agents.fetchFiles("escolher")
                  }
                }
                Picker {
                  bounds: composer
                  visible: !!tab.sendTargetBot
                  anchors.verticalCenter: parent.verticalCenter
                  tip: tab.t("chat.mode")
                  compact: true
                  value: tab.choice.profile || (tab.sendTargetBot ? tab.sendTargetBot.permissions : "")
                  options: tab.sendTargetBot ? Model.modesFor(tab.sendTargetBot.permissions).map(function(p) {
                    return { value: p, label: tab.t("chat.mode." + p), note: tab.t("chat.modeNote." + p),
                             icon: ({ "ler": "eye", "editar": "edit", "editar+comandos": "zap" })[p] }
                  }) : []
                  onChanged: function(v) { tab.agents.setPick(tab.sendTargetBot.id, "profile", v === tab.sendTargetBot.permissions ? "" : v) }
                }
                Picker {
                  bounds: composer
                  visible: !!tab.sendTargetBot
                  anchors.verticalCenter: parent.verticalCenter
                  tip: tab.t("chat.model")
                  maxLabel: Style.space(96)
                  value: tab.choice.model || ""
                  options: [{ value: "", icon: "cpu", label: tab.sendTargetBot && tab.sendTargetBot.model
                                ? Model.modelName(tab.sendTargetBot.model, tab.liveModels) : tab.t("chat.modelDefault") }]
                    .concat(tab.liveModels
                    .filter(function(m) { return !tab.sendTargetBot || m.id !== tab.sendTargetBot.model })
                    .map(function(m) { return { value: m.id, icon: "cpu", label: m.name } }))
                  onChanged: function(v) {
                    tab.agents.setPick(tab.sendTargetBot.id, "model", v)
                    // an effort the new model lacks would make the agent refuse the message
                    if (tab.choice.effort && tab.liveEfforts.indexOf(tab.choice.effort) < 0) tab.agents.setPick(tab.sendTargetBot.id, "effort", "")
                  }
                }
                Picker {
                  bounds: composer
                  visible: !!tab.sendTargetBot && tab.liveEfforts.length > 0
                  anchors.verticalCenter: parent.verticalCenter
                  tip: tab.t("chat.effort")
                  compact: true
                  value: tab.choice.effort || ""
                  options: [{ value: "", level: 0, label: tab.t("chat.effortDefault"), note: tab.t("chat.effortNote.default") }].concat(
                    tab.liveEfforts.map(function(e) {
                      return { value: e, level: Math.min(5, Model.EFFORTS.indexOf(e)), label: tab.t("chat.effort." + e), note: tab.t("chat.effortNote." + e) }
                    }))
                  onChanged: function(v) { tab.agents.setPick(tab.sendTargetBot.id, "effort", v) }
                }
              }

              Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: Style.space(2)
                GhostIcon {
                  icon: "mic"
                  tip: tab.t("bots.talk")
                  onClicked: {
                    var m = tab.team.filter(function(b) { return b.maestro })[0]
                    if (m) tab.channel = m.id
                    field.forceActiveFocus()
                    Quickshell.execDetached([tab.riceBin + "rice-maestro", "falar"])
                  }
                }
                AccentButton {
                  id: go
                  anchors.verticalCenter: parent.verticalCenter
                  icon: tab.workingHere ? "stop" : "arrow"
                  tooltip: tab.workingHere ? tab.t("chat.stop") : tab.t("bots.send")
                  enabled: tab.workingHere || ((field.text.trim() !== "" || tab.attachments.length > 0) && !!tab.sendTargetBot && !(tab.agents && tab.agents.sending))
                  onClicked: tab.workingHere ? tab.agents.stop() : tab.send()
                }
              }
            }
          }
        }
      }
    }
  }

  // The owner's words: a bubble at the right, with a small line under the text.
  component UserBubble: Rectangle {
    id: bubble
    property string text: ""
    property string note: ""
    property var files: []
    anchors.right: parent ? parent.right : undefined
    anchors.rightMargin: Style.space(8)
    width: Math.min(feed.width * 0.78, Math.max(words.implicitWidth, stamp.implicitWidth, cards.implicitWidth) + Style.space(24))
    height: (cards.visible ? cards.height + Style.space(6) : 0) + words.height + (stamp.visible ? stamp.height + Style.space(2) : 0) + Style.space(16)
    radius: Math.round(Style.cornerRadius * 1.4)
    // Lit like a bot's reply, in the world's accent.
    color: Commons.Util.alpha(Commons.Color.accent, 0.12)
    border.width: 1
    border.color: Commons.Util.alpha(Commons.Color.accent, 0.6)
    layer.enabled: true
    layer.effect: MultiEffect {
      shadowEnabled: true
      shadowColor: Commons.Color.accent
      shadowBlur: 1
      shadowOpacity: 0.55
      blurMax: 32
    }
    Flow {
      id: cards
      visible: bubble.files.length > 0
      x: Style.space(12)
      y: Style.space(8)
      width: feed.width * 0.78 - Style.space(24)
      spacing: Style.space(6)
      Repeater {
        model: bubble.files
        FileCard { required property var modelData; path: modelData }
      }
    }
    Text {
      id: words
      x: Style.space(12)
      y: cards.visible ? cards.y + cards.height + Style.space(6) : Style.space(8)
      width: Math.min(implicitWidth, feed.width * 0.78 - Style.space(24))
      wrapMode: Text.Wrap
      textFormat: Text.PlainText
      text: bubble.text
      color: tab.ink
      lineHeight: 1.25
      font.family: tab.uiFont
      font.pixelSize: Style.font.body
    }
    Text {
      id: stamp
      visible: bubble.note !== ""
      anchors.right: parent.right
      anchors.rightMargin: Style.space(12)
      anchors.top: words.bottom
      anchors.topMargin: Style.space(2)
      textFormat: Text.PlainText
      text: bubble.note
      color: tab.ink
      opacity: T.secondary
      font.family: tab.uiFont
      font.pixelSize: Style.font.caption
      font.features: { "tnum": 1 }
    }
  }

  // A file going with a message: a picture shows itself, anything else its icon and name.
  component FileCard: Rectangle {
    id: card
    property string path: ""
    property bool removable: false
    signal remove()
    readonly property bool picture: Model.isImage(path)
    width: picture ? Style.space(64) : Math.min(Style.space(200), name.implicitWidth + Style.space(44) + (removable ? Style.space(20) : 0))
    height: picture ? Style.space(64) : Style.space(32)
    radius: Style.cornerRadius
    color: Commons.Util.alpha(tab.ink, T.surface)
    border.width: 1
    border.color: Commons.Util.alpha(tab.ink, T.hairline)
    clip: true
    Image {
      visible: card.picture
      anchors.fill: parent
      anchors.margins: 1
      source: card.picture ? "file://" + card.path : ""
      sourceSize.width: Style.space(128)
      fillMode: Image.PreserveAspectCrop
      asynchronous: true
    }
    Icon {
      id: kind
      visible: !card.picture
      x: Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      name: "file"
      size: Style.space(14)
    }
    Text {
      id: name
      visible: !card.picture
      anchors.left: kind.right
      anchors.leftMargin: Style.space(6)
      anchors.right: parent.right
      anchors.rightMargin: card.removable ? Style.space(28) : Style.space(10)
      anchors.verticalCenter: parent.verticalCenter
      elide: Text.ElideMiddle
      textFormat: Text.PlainText
      text: card.path.split("/").pop()
      color: tab.ink
      font.family: tab.uiFont
      font.pixelSize: Style.font.bodySmall
    }
    Rectangle {
      visible: card.removable
      anchors.right: parent.right
      anchors.top: parent.top
      anchors.margins: Style.space(4)
      width: Style.space(18)
      height: width
      radius: Style.cornerRadius
      color: Commons.Util.alpha(Commons.Color.popups.background, 0.9)
      Icon { anchors.centerIn: parent; name: "x"; size: Style.space(10) }
      MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: card.remove() }
      Accessible.role: Accessible.Button
      Accessible.name: tab.t("chat.removeFile")
    }
    PanelToolTip { visible: hover.hovered; text: card.path }
    HoverHandler { id: hover }
  }

  // A bot at work: its face moving, what it is doing with a light passing over
  // the words, and the seconds counting. The face is the signal, not a spinner.
  component WorkingRow: Item {
    id: work
    property var bot: ({})
    readonly property var st: tab.bots[bot.id] || ({})
    readonly property string mood: tab.busyState(bot.id) || "thinking"
    readonly property real born: Date.now() / 1000
    property int secs: 0
    property real sweep: 0
    width: parent ? parent.width : 0
    height: Style.space(32)

    opacity: 0
    Component.onCompleted: opacity = 1
    Behavior on opacity { NumberAnimation { duration: Style.duration(200) } }
    Timer {
      interval: 1000; repeat: true; running: tab.live; triggeredOnStart: true
      onTriggered: work.secs = Math.max(0, Math.round(Date.now() / 1000
                     - (work.st.state && work.st.state !== "idle" && work.st.since ? work.st.since : work.born)))
    }
    NumberAnimation on sweep { from: 0; to: 1; duration: 1600; loops: Animation.Infinite; running: tab.moving }

    BotFace {
      id: workFace
      anchors.verticalCenter: parent.verticalCenter
      bot: work.bot
      state: work.mood
      size: Style.space(28)
      frozen: !tab.live
    }
    Text {
      id: who
      x: Style.space(38)
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: work.bot.name || ""
      color: work.bot.color || tab.ink
      font.family: tab.uiFont
      font.pixelSize: Style.font.bodySmall
      font.weight: Font.DemiBold
    }
    Item {
      id: doing
      anchors.left: who.right
      anchors.leftMargin: Style.space(8)
      anchors.right: clock.left
      anchors.rightMargin: Style.space(8)
      anchors.verticalCenter: parent.verticalCenter
      height: dim.height
      // The task is told only when it is not the message right above.
      readonly property string task: {
        var task = Model.brief(work.st.task)
        for (var i = tab.chatMessages.length - 1; i >= 0; i--)
          if (tab.chatMessages[i].kind === "user") return Model.brief(tab.chatMessages[i].text) === task ? "" : task
        return task
      }
      readonly property string line: [tab.stateText(work.mood), task].filter(function(x) { return x }).join(" · ")
      Text {
        id: dim
        width: parent.width
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: doing.line
        color: tab.ink
        opacity: tab.moving ? 0.45 : T.secondary
        font.family: tab.uiFont
        font.pixelSize: Style.font.bodySmall
      }
      Text {
        id: lit
        visible: tab.moving
        width: parent.width
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: doing.line
        color: tab.ink
        font: dim.font
        layer.enabled: true
        layer.effect: MultiEffect { maskEnabled: true; maskSource: band; maskThresholdMin: 0.5; maskSpreadAtMin: 0.5 }
      }
      Item {
        id: band
        width: doing.width
        height: doing.height
        visible: false
        layer.enabled: true
        Rectangle {
          width: Style.space(90)
          height: parent.height
          x: -width + work.sweep * (Math.min(doing.width, dim.implicitWidth) + 2 * width)
          gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.5; color: "white" }
            GradientStop { position: 1; color: "transparent" }
          }
        }
      }
    }
    Text {
      id: clock
      anchors.right: parent.right
      anchors.rightMargin: Style.space(8)
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: work.secs < 60 ? work.secs + " s" : Math.floor(work.secs / 60) + " min " + (work.secs % 60) + " s"
      color: tab.ink
      opacity: T.secondary
      font.family: tab.uiFont
      font.pixelSize: Style.font.caption
      font.features: { "tnum": 1 }
    }
  }

  Timer { id: resultTimer; interval: 4000; onTriggered: tab.result = "" }
  Timer { id: sentTimer; interval: 1200; onTriggered: if (tab.agents && tab.agents.sending) tab.show(tab.t("bots.sent")) }

  Connections {
    target: tab.agents
    function onPasteText() { field.paste() }
    function onTalkArmedChanged() { tab.armTalk() }
    function onTalkSend() { if (tab.sendTargetBot && tab.sendTargetBot.maestro && field.text.trim()) tab.send() }
    function onSendDoneChanged() {
      var d = tab.agents.sendDone
      if (tab.agents.stopping) tab.show(tab.t("chat.stopped"))
      else if (d.code === 0 && d.said === "na fila") tab.show(tab.t("bots.queued"))
      else if (d.code === 0) tab.show(Model.brief(d.said) || tab.t("bots.sent"))
      else tab.show(Model.brief(d.error || d.said) || tab.t("bots.failed"))
    }
  }
}
