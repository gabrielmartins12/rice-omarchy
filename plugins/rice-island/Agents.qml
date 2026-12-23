import QtQuick
import QtQml
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import "Model.js" as Model

// The island's ear: one socket for every coding agent. Events update the
// avatars; a permission request waits in a queue, with its connection, until
// it is answered here, the agent hangs up, or the user looks at the agent's
// own terminal ("vai para onde eu olho": then it answers "ask" at once).
// Protocol: rice/bin/rice-island-emit (one JSON object per line).
Item {
  id: root

  property var shell: null
  readonly property string socketPath: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/rice-island.sock"
  readonly property string windowForPid: Quickshell.env("HOME") + "/.config/omarchy/rice/bin/rice-window-for-pid"

  property var state: ({ sessions: {}, order: 0 })
  readonly property var sessions: Model.sessionList(state)
  // The bots: the team from rice-bot, their stage state, and the maestro's voice.
  readonly property string riceBin: Quickshell.env("HOME") + "/.config/omarchy/rice/bin/"
  property var team: []
  // Bots taken out of the team but kept (bots.arquivo.toml).
  property var archived: []
  property string shelfError: ""
  property var bots: ({})
  // LLM usage per agent, from the records omarchy-agent-usage-update keeps fresh;
  // a record that can't be read just isn't there.
  property var usageRecords: ({})
  // agy 1.6 keeps a sign-in Omarchy 4.5's collector can't use; agy itself answers.
  property var agyLimits: null
  readonly property var usage: {
    var out = Object.assign({}, usageRecords)
    if (out.agy || agyLimits) out.agy = Model.withQuota(out.agy, agyLimits)
    return out
  }
  readonly property string usageDir: Quickshell.env("HOME") + "/.local/state/omarchy/agents/usage/"
  Instantiator {
    model: Model.usageView({}, root.team, 0).map(function(v) { return v.agent })
    delegate: FileView {
      required property string modelData
      path: root.usageDir + modelData + ".json"
      watchChanges: true
      printErrors: false
      onFileChanged: reload()
      onLoaded: {
        var next = Object.assign({}, root.usageRecords)
        try { next[modelData] = JSON.parse(text()) } catch (e) { delete next[modelData] }
        root.usageRecords = next
      }
      onLoadFailed: {
        var next = Object.assign({}, root.usageRecords)
        delete next[modelData]
        root.usageRecords = next
      }
    }
  }
  // Omarchy's agents bar widget used to refresh those records; the bar no longer
  // holds it, so this one service does (one per shell, not one per screen).
  Process {
    id: usageUpdate
    command: ["omarchy-agent-usage-update"]
    onExited: if (root.team.some(function(b) { return b.agent === "agy" }) && !agyUsage.running) agyUsage.running = true
  }
  // A failed answer keeps the last good quota rather than reading as signed out.
  Process {
    id: agyUsage
    command: ["agy", "usage", "--json"]
    stdout: StdioCollector { onStreamFinished: { var l = Model.agyQuota(text); if (l) root.agyLimits = l } }
  }
  Timer {
    interval: 900000
    repeat: true
    running: true
    triggeredOnStart: true
    onTriggered: if (!usageUpdate.running) usageUpdate.running = true
  }
  // The maestro the bots answer to, from the mark rice-maestro leaves: {pid, agent, cwd, remoto}
  // while its process lives, else null. The Bots page reads it again each time it shows.
  readonly property string botsState: Quickshell.env("RICE_BOTS_STATE") || Quickshell.env("HOME") + "/.local/state/rice/bots"
  property var maestroMark: null
  property bool maestroAlive: false
  readonly property var maestro: maestroMark && maestroAlive ? maestroMark : null
  function checkMaestro() { maestroFile.reload(); maestroProc.reload() }
  FileView {
    id: maestroFile
    path: root.botsState + "/maestro.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: { try { var m = JSON.parse(text()); root.maestroMark = m && m.pid > 0 ? m : null } catch (e) { root.maestroMark = null } }
    onLoadFailed: root.maestroMark = null
  }
  // shortcut: a reused pid reads as alive until the next maestro rewrites the mark; check the command line if that bites.
  FileView {
    id: maestroProc
    path: root.maestroMark ? "/proc/" + Math.floor(root.maestroMark.pid) + "/stat" : ""
    printErrors: false
    onLoaded: root.maestroAlive = true
    onLoadFailed: root.maestroAlive = false
  }
  // "Ver pedido": this request goes to the front of the queue, so the island's card shows it.
  function showRequest(requestId) {
    var r = Model.queueTake(root.queue, requestId)
    if (r.taken) root.queue = [r.taken].concat(r.queue)
  }
  // The Maestro speaks only when the owner turns the voice on (the file says "on").
  property var voice: ({ on: false, speaking: false })
  FileView {
    path: root.botsState + "/voz"
    printErrors: false
    onLoaded: root.voice = { on: text().trim() === "on", speaking: false }
  }
  readonly property bool botsResting: Object.keys(bots).some(function(id) { return bots[id].state === "happy" })
  property string activeNotePath: ""
  property string chatNoteText: ""
  readonly property var chatMessages: Model.parseChatNote(chatNoteText, team)
  function refreshChat() { if (!chatJobCheck.running) chatJobCheck.running = true; if (activeNotePath) chatNoteFile.reload() }
  function reloadTeam() { teamList.running = true; shelfList.running = true; refreshChat() }
  // action: "archive", "restore" or "remove" (for good, from the team or the archive).
  function shelf(action, id) {
    if (shelfRun.running) return
    root.shelfError = ""
    shelfRun.command = [root.riceBin + "rice-bot", action, id]
    shelfRun.running = true
  }
  // An instruction from the island runs here, not in the Bots tab: switching
  // tabs destroys the tab, and with it a running Process and the bot's step.
  readonly property bool sending: sender.running
  property string sendingBot: ""
  property string sendingText: ""
  property var sendDone: ({ serial: 0, code: 0, said: "", error: "" })
  // choice: { model, effort, profile, files } picked in the chat for this one message.
  function sendToBot(bot, text, choice) {
    if (sender.running) return false
    root.sendingBot = bot
    root.sendingText = text
    root.stopping = false
    sender.command = Model.sayCommand(root.riceBin, bot, text, choice)
    sender.running = true
    return true
  }
  // Esc in the chat: the step gets SIGTERM, kills its agent and leaves "interrompido por você" in the note.
  property bool stopping: false
  function stop() {
    if (!sender.running) return
    root.stopping = true
    sender.signal(15)
  }

  // What the owner picked per bot for this shell run (model, effort, mode); "" = the bot's own.
  property var picks: ({})
  function pickFor(id) { return root.picks[id] || ({}) }
  function setPick(id, key, value) {
    var all = Object.assign({}, root.picks)
    var one = Object.assign({}, all[id] || {})
    one[key] = value
    all[id] = one
    root.picks = all
  }
  // Files waiting in the composer; kept here, so closing the island for the file picker keeps them.
  property var attachments: []
  function attach(paths) {
    var next = root.attachments.slice()
    paths.forEach(function(p) { if (p && next.indexOf(p) < 0) next.push(p) })
    root.attachments = next
  }
  function detach(path) { root.attachments = root.attachments.filter(function(p) { return p !== path }) }
  signal picked()
  // The voice shortcut (rice-maestro falar): open the Maestro's chat ready for the dictation,
  // then send what the dictation pasted. Armed as a flag: the chat page may load after the call.
  property bool talkArmed: false
  signal talkSend()
  // "escolher" opens the system file picker; "colar" takes files or an image from the clipboard
  // and, with nothing to attach, the chat pastes the text as usual.
  signal pasteText()
  function fetchFiles(how) {
    if (anexo.running) return
    anexo.how = how
    anexo.command = [root.riceBin + "rice-anexo", how]
    anexo.running = true
  }
  Process {
    id: anexo
    property string how: ""
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var paths = text.split("\n").filter(function(l) { return l })
        root.attach(paths)
        if (anexo.how === "escolher") root.picked()
        else if (!paths.length) root.pasteText()
      }
    }
  }

  // Models each agent offers in the chat, {id, name, efforts}, read off the agent every time a
  // chat opens (`rice-bot modelos`); the last list stays on screen until the new one arrives.
  property var modelLists: ({})
  property string modelNext: ""
  function loadModels(agent) {
    if (Model.BOT_AGENTS.indexOf(agent) < 0) return
    if (modelRun.running) { root.modelNext = agent; return }
    modelRun.agent = agent
    modelRun.command = [root.riceBin + "rice-bot", "modelos", agent]
    modelRun.running = true
  }
  Process {
    id: modelRun
    property string agent: ""
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var list = []
        try { list = JSON.parse(text) } catch (e) { list = [] }
        if (!list.length) return  // the agent did not answer: keep what we had
        var next = Object.assign({}, root.modelLists)
        next[modelRun.agent] = list
        root.modelLists = next
      }
    }
    onExited: if (root.modelNext) { var a = root.modelNext; root.modelNext = ""; root.loadModels(a) }
  }
  property var queue: []
  // request_id → Socket and → window address; kept outside the pure queue.
  property var sockets: ({})
  property var windows: ({})
  // session key → the Hyprland window it runs in, for "go to the terminal".
  property var sessionWindows: ({})

  // Fast while an avatar shows "done" (3 s back to idle), slow otherwise (stale sessions and bots).
  Timer {
    interval: root.botsResting || root.sessions.some(function(s) { return s.status === "done" }) ? 500 : 60000
    repeat: true
    running: root.sessions.length > 0 || Object.keys(root.bots).some(function(id) { return root.bots[id].state !== "idle" })
    onTriggered: {
      var tick = { event: "tick", ts: Date.now() / 1000 }
      root.state = Model.reduce(root.state, tick)
      root.bots = Model.reduceBots(root.bots, tick)
    }
  }

  Process {
    id: sender
    stdout: StdioCollector { id: senderOut; waitForEnd: true }
    stderr: StdioCollector { id: senderErr; waitForEnd: true }
    onExited: function(code) {
      root.sendDone = { serial: root.sendDone.serial + 1, code: code, said: senderOut.text.trim(), error: senderErr.text }
      root.refreshChat()
    }
  }

  Process {
    id: chatJobCheck
    command: [root.riceBin + "rice-bot", "status", "--json"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var j = JSON.parse(text)
          root.activeNotePath = j && j.note_path ? j.note_path : ""
        } catch (e) {
          root.activeNotePath = ""
        }
      }
    }
  }

  FileView {
    id: chatNoteFile
    path: root.activeNotePath
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: root.chatNoteText = text()
    onLoadFailed: root.chatNoteText = ""
  }

  Process {
    id: shelfList
    command: [root.riceBin + "rice-bot", "list", "--json", "--archived"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: { try { root.archived = JSON.parse(text) } catch (e) { root.archived = [] } }
    }
  }
  Process {
    id: shelfRun
    stderr: StdioCollector { id: shelfErr; waitForEnd: true }
    onExited: function(code) {
      if (code !== 0) root.shelfError = Model.lastLine(shelfErr.text) || String(code)
      root.reloadTeam()
    }
  }
  Process {
    id: teamList
    command: [root.riceBin + "rice-bot", "list", "--json"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: { try { root.team = JSON.parse(text) } catch (e) { root.team = [] } }
    }
  }
  Process {
    command: [root.riceBin + "rice-maestro", "voz", "status"]
    running: true
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.voice = { on: text.trim() !== "desligada", speaking: false }
    }
  }

  function receive(socket, line) {
    var event = Model.sanitize(line)
    // Unreadable (too long, bad JSON): hang up, so a waiting agent falls back to "ask" now.
    if (!event) { socket.connected = false; return }
    var key = event.agent + ":" + event.session
    // A bot runs headless: no window to find, and "where I look" does not apply to it.
    if (event.pid && !event.bot && !(key in root.state.sessions) && event.event !== "session_end")
      lookup.createObject(root, { sessionKey: key, pid: event.pid })
    root.state = Model.reduce(root.state, event)
    root.bots = Model.reduceBots(root.bots, event)
    root.voice = Model.reduceVoice(root.voice, event)
    if (event.event !== "permission_request") return
    // Nowhere to show it, or too long to show whole: the agent asks in its own terminal.
    if (event.tooLong || !Model.islandFor("")) { reply(socket, event.request_id, "ask"); return }
    // A second request with an id already waiting must not take over the first one's answer.
    if (root.sockets[event.request_id]) { reply(socket, event.request_id, "ask"); return }
    root.sockets[event.request_id] = socket
    root.queue = Model.queuePush(root.queue, event)
    if (event.pid && !event.bot) lookup.createObject(root, { requestId: event.request_id, pid: event.pid })
  }

  function reply(socket, requestId, decision) {
    if (!socket || !socket.connected) return
    socket.write(JSON.stringify({ request_id: requestId, decision: decision }) + "\n")
    socket.flush()
  }

  function answer(requestId, decision) {
    if (["allow", "deny", "ask"].indexOf(decision) === -1) return false
    var result = Model.queueTake(root.queue, requestId)
    if (!result.taken) return false
    root.queue = result.queue
    reply(root.sockets[requestId], requestId, decision)
    delete root.sockets[requestId]
    delete root.windows[requestId]
    return true
  }

  function dropSocket(socket) {
    for (var id in root.sockets) {
      if (root.sockets[id] !== socket) continue
      root.queue = Model.queueTake(root.queue, id).queue
      delete root.sockets[id]
      delete root.windows[id]
    }
  }

  // The user moved to the agent's terminal: the question follows them there.
  Connections {
    target: Hyprland
    function onRawEvent(event) {
      if (event.name !== "activewindowv2") return
      var focused = "0x" + event.data
      for (var id in root.windows) if (root.windows[id] === focused) root.answer(id, "ask")
    }
  }

  Component {
    id: lookup
    Process {
      id: proc
      property string requestId: ""
      property string sessionKey: ""
      property int pid
      command: [root.windowForPid, String(pid)]
      running: true
      stdout: StdioCollector {
        waitForEnd: true
        onStreamFinished: {
          var parts = text.trim().split(" ")
          if (proc.sessionKey) {
            if (parts[0]) {
              var next = Object.assign({}, root.sessionWindows)
              next[proc.sessionKey] = parts[0]
              root.sessionWindows = next
            }
          } else if (parts[1] === "focused") root.answer(proc.requestId, "ask")
          else if (parts[0]) root.windows[proc.requestId] = parts[0]
        }
      }
      onExited: proc.destroy()
    }
  }

  SocketServer {
    id: server
    active: true
    path: root.socketPath
    // The runtime dir is already private (0700); the socket itself is made 0600 too.
    onActiveStatusChanged: if (active) Quickshell.execDetached(["chmod", "600", root.socketPath])

    handler: Socket {
      id: socket
      parser: SplitParser { onRead: function(line) { root.receive(socket, line) } }
      onConnectedChanged: if (!connected) root.dropSocket(socket)
    }
  }
}
