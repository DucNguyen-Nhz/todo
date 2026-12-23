<script setup lang="ts">
import Icon from './Icon.vue'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useUiStore } from '../stores/ui'
import { shortcut } from '../utils/platform'

const ui = useUiStore()
const overview = useOverviewStore()
const cmd = useCommands()
</script>

<template>
  <header class="topbar">
    <div class="side brand"><span class="logo" aria-hidden="true">✓</span>todo</div>
    <button type="button" class="search" aria-haspopup="dialog" aria-keyshortcuts="Meta+K Control+K" @click="cmd.openQuickSearch()">
      <Icon name="search" :size="16" /><span class="search__text">Search</span><kbd class="key">{{ shortcut('K') }}</kbd>
    </button>
    <div class="side side--end">
      <button v-if="overview.overdue.length" type="button" class="overdue" @click="cmd.showView('summary')">
        <span class="dot" aria-hidden="true" />{{ overview.overdue.length }}<span class="overdue__word"> overdue</span>
      </button>
      <button v-if="ui.narrow" type="button" class="btn" @click="cmd.switchPane()">{{ ui.pane === 'todos' ? 'Menu' : 'Close' }}</button>
      <button type="button" class="btn btn--icon" aria-label="Keyboard shortcuts" @click="cmd.toggleHelp(true)">?</button>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  flex: none;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 20px;
  background: var(--overlay);
  border-bottom: 1px solid var(--line);
}
.side {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 180px;
}
.side--end {
  justify-content: flex-end;
}
.brand {
  font-size: 16px;
  font-weight: 700;
}
.logo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--accent);
  color: var(--bg);
}
.search {
  flex: 1 1 auto;
  max-width: 480px;
  min-width: 0;
  margin: 0 auto;
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 0 12px;
  background: var(--bg);
  border: 1px solid transparent;
  border-radius: 10px;
  color: var(--muted);
  text-align: left;
}
.search:hover {
  border-color: var(--border);
}
.search__text {
  flex: 1;
}
.overdue {
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 44px;
  padding: 0 8px;
  background: none;
  border: none;
  border-radius: 8px;
  color: var(--red);
  white-space: nowrap;
}
.overdue:hover {
  background: var(--hover);
}
.overdue .dot {
  background: var(--red);
}
.btn--icon {
  width: 44px;
  padding: 0;
}
@media (max-width: 699px) {
  .topbar {
    gap: 8px;
    padding: 8px 12px;
  }
  .side {
    min-width: 0;
  }
  .overdue__word {
    position: absolute;
    clip-path: inset(50%);
  }
}
</style>
