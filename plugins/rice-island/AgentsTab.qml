import QtQuick
import "Pages.js" as Pages
import "Model.js" as Model

// The Agentes page is Omarchy's own agents panel, whole and in the page.
Column {
  id: tab
  property var island: null
  property var strings: null

  // What Omarchy's collectors can't say, so the bots' other agents get a
  // section too: Gemini's quota as agy itself reports it, and OpenCode, which
  // has no plan to show.
  function patch(record) {
    var agents = tab.island ? tab.island.agents : null
    if (!record) return record
    if (record.id === "agy" && agents && agents.agyLimits) return Model.withQuota(record, agents.agyLimits)
    if (record.id === "opencode" && !record.tierLabel) return Object.assign({}, record, { tierLabel: tab.strings ? tab.strings.t("agentes.free") : "" })
    return record
  }

  Loader {
    id: omarchy
    readonly property bool live: !!tab.island && tab.island.opened && tab.visible
    width: parent.width
    height: item && item.column ? item.column.implicitHeight : 0
    active: !!tab.island
    source: "OmarchyAgents.qml"
    function sync() {
      if (!item) return
      item.bar = tab.island.bar
      item.patch = tab.patch
      if (live) item.open(); else item.close()
    }
    onLoaded: sync()
    onLiveChanged: sync()
    // Esc inside the panel closes it; here that closes the island.
    Connections {
      target: omarchy.item
      function onOpenedChanged() { if (!omarchy.item.opened && omarchy.live) tab.island.close() }
      function onTabbed(direction) { tab.island.page = Pages.nextPage(tab.island.page, direction) }
    }
  }
}
