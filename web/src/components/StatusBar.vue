<script setup lang="ts">
import { computed } from 'vue'
import { API_HOST } from '../api/client'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useTodosStore } from '../stores/todos'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { isGlobalView, type View } from '../utils/view'

const ui = useUiStore()
const todos = useTodosStore()
const overview = useOverviewStore()
const ws = useWorkspacesStore()
const cmd = useCommands()

const global = computed(() => isGlobalView(ui.view))
const path = computed(() => (ws.openPath.length ? ws.openPath.join(' / ') : '—'))
const searchText = computed(() => (ui.searchPane === 'todos' ? todos.filter : ws.filter))
const matches = computed(() => {
  if (ui.searchPane === 'todos') return todos.matchCount
  return ws.matches.length
})
const HINTS: Record<View, string> = {
  list: '?:help  a:add  A:child  space:done  i:edit  /:search  enter:details',
  board: '?:help  a:add  space:done  enter:details  /:search  1:summary  2:tracker',
  matrix: '?:help  a:add  space:done  m:important  +/-:urgency  enter:details',
  summary: '?:help  a:add  u:undo done  2:tracker  tab:workspaces',
  tracker: '?:help  a:add  u:undo done  1:summary  tab:workspaces',
}
const hints = computed(() => (ui.pane === 'todos' ? HINTS[ui.view] : '?:help  a:add  l/enter:open  i:rename  tab:todos'))
</script>

<template>
  <footer class="status-bar" aria-label="Status">
    <span class="badge" :class="`badge--${ui.mode}`" aria-live="polite">{{ ui.mode.toUpperCase() }}</span>

    <template v-if="ui.mode === 'insert' && ui.edit">
      <span>editing: {{ ui.edit.field }}</span>
      <span class="sep" aria-hidden="true">│</span>
      <span class="hints">enter:save  esc:cancel</span>
    </template>

    <template v-else-if="ui.mode === 'search'">
      <span class="query">/{{ searchText }}</span>
      <span class="sep" aria-hidden="true">│</span>
      <span aria-live="polite">{{ matches }} {{ matches === 1 ? 'match' : 'matches' }}</span>
      <span class="sep" aria-hidden="true">│</span>
      <span class="hints">enter:keep  esc:clear</span>
    </template>

    <template v-else>
      <span>{{ global ? 'all workspaces' : path }}</span>
      <template v-if="global">
        <span class="sep" aria-hidden="true">│</span>
        <span>{{ overview.open.length }} open</span>
      </template>
      <template v-else>
        <span class="sep" aria-hidden="true">│</span>
        <span>{{ todos.doneCount }}/{{ todos.items.length }} done</span>
      </template>
      <template v-if="todos.filter && (ui.view === 'list' || ui.view === 'board')">
        <span class="sep" aria-hidden="true">│</span>
        <span>filter: /{{ todos.filter }}</span>
      </template>
      <span class="sep" aria-hidden="true">│</span>
      <span v-if="ui.connected === false" class="offline">
        ✗ offline · {{ API_HOST }}
        <button type="button" class="link-btn retry" @click="cmd.refreshAll()">retry</button>
      </span>
      <span v-else-if="ui.connected" class="online">connected · {{ API_HOST }}</span>
      <span v-else>connecting · {{ API_HOST }}</span>
      <span class="hints hints--right">{{ hints }}</span>
    </template>
  </footer>
</template>

<style scoped>
.status-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  padding: 6px 20px;
  font-size: 12px;
  border-top: 1px solid var(--cursor);
  color: var(--muted);
  white-space: pre;
}
.query {
  color: var(--text);
}
.offline {
  color: var(--red);
}
.retry {
  padding: 0 4px;
}
.hints--right {
  flex: 1;
  text-align: right;
}
@media (max-width: 699px) {
  .status-bar {
    padding: 8px 12px;
  }
  .hints--right {
    display: none;
  }
}
</style>
