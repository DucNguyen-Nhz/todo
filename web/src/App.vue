<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, type Component } from 'vue'
import TopBar from './components/TopBar.vue'
import SideBar from './components/SideBar.vue'
import StatusBar from './components/StatusBar.vue'
import HelpModal from './components/HelpModal.vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import QuickAddDialog from './components/QuickAddDialog.vue'
import QuickSearch from './components/QuickSearch.vue'
import Toast from './components/Toast.vue'
import ListView from './views/ListView.vue'
import BoardView from './views/BoardView.vue'
import MatrixView from './views/MatrixView.vue'
import SummaryView from './views/SummaryView.vue'
import TrackerView from './views/TrackerView.vue'
import { useCommands } from './composables/useCommands'
import { useKeymap } from './composables/useKeymap'
import { useUiStore } from './stores/ui'
import { todayISO } from './utils/date'
import { parseViewHash, type View } from './utils/view'

const VIEWS: Record<View, Component> = {
  list: ListView,
  board: BoardView,
  matrix: MatrixView,
  summary: SummaryView,
  tracker: TrackerView,
}

const ui = useUiStore()
const cmd = useCommands()
useKeymap()

const RETRY_MS = 10_000
let retryTimer: ReturnType<typeof setInterval> | undefined

/** Back / forward / edited URL. */
function onHashChange() {
  const view = parseViewHash(location.hash)
  if (view !== ui.view) cmd.showView(view)
}

onMounted(() => {
  ui.initNarrow()
  window.addEventListener('hashchange', onHashChange)
  void cmd.refreshAll().then(() => cmd.focusPane())
  // Quietly reconnect while the backend is down.
  retryTimer = setInterval(() => {
    // Past midnight: dates regroup and yesterday's done todos leave the list.
    if (ui.today !== todayISO()) {
      ui.today = todayISO()
      void cmd.refreshAll({ quiet: true })
      return
    }
    if (ui.connected === false && ui.mode === 'normal' && !ui.overlayOpen) void cmd.refreshAll({ quiet: true })
  }, RETRY_MS)
})
onBeforeUnmount(() => {
  clearInterval(retryTimer)
  window.removeEventListener('hashchange', onHashChange)
})

// Narrow screens show one at a time: the menu (pane "workspaces") or the view.
const showSidebar = computed(() => !ui.narrow || ui.pane === 'workspaces')
const showMain = computed(() => !ui.narrow || ui.pane === 'todos')
</script>

<template>
  <div class="app">
    <div class="shell" :inert="ui.quickSearchOpen || ui.quickAddOpen">
      <TopBar />
      <div class="body">
        <SideBar v-show="showSidebar" class="body__side" />
        <main v-show="showMain" class="body__main" tabindex="-1">
          <component :is="VIEWS[ui.view]" />
        </main>
      </div>
      <StatusBar />
    </div>

    <QuickSearch v-if="ui.quickSearchOpen" @close="cmd.closeQuickSearch()" />
    <QuickAddDialog v-if="ui.quickAddOpen" @close="cmd.toggleQuickAdd(false)" />
    <HelpModal v-if="ui.helpOpen" @close="cmd.toggleHelp(false)" />
    <ConfirmDialog v-if="ui.confirm" :title="ui.confirm.title" :detail="ui.confirm.detail" @yes="cmd.confirmYes()" @no="cmd.confirmNo()" />
    <Toast />
  </div>
</template>

<style scoped>
.app {
  height: 100%;
  background: var(--bg);
}
.shell {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.body {
  flex: 1;
  min-height: 0;
  display: flex;
}
.body__side {
  flex: 0 0 240px;
}
.body__main {
  flex: 1;
  min-width: 0;
  position: relative; /* contains absolutely placed .sr-only text */
  overflow: auto;
  outline: none;
}
@media (max-width: 699px) {
  .body__side {
    flex: 1;
    border-right: none;
  }
}
</style>
