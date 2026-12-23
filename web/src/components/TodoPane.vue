<script setup lang="ts">
// The list: todo trees grouped by due date, then what was completed today.
import { computed, nextTick, ref, watch } from 'vue'
import GroupHeader from './GroupHeader.vue'
import HighlightText from './HighlightText.vue'
import Icon from './Icon.vue'
import InlineEditor from './InlineEditor.vue'
import TodoCheck from './TodoCheck.vue'
import TodoChips from './TodoChips.vue'
import type { Todo } from '../api/types'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { DRAFT_ID, useUiStore, type EditField } from '../stores/ui'
import { useTodosStore } from '../stores/todos'
import { useWorkspacesStore } from '../stores/workspaces'
import { formatRecurrence, formatTime } from '../utils/date'
import { childrenOf } from '../utils/tree'

const ui = useUiStore()
const todos = useTodosStore()
const ws = useWorkspacesStore()
const overview = useOverviewStore()
const cmd = useCommands()

const focused = computed(() => ui.pane === 'todos')
const title = computed(() => (ws.openPath.length ? ws.openPath.join(' / ') : 'No workspace'))
const query = computed(() => todos.filter.trim())
const completed = computed(() => (query.value ? [] : overview.completedToday.filter((e) => e.workspace_id === todos.workspaceId)))
const completedOpen = ref(false)
const rowId = (id: number) => `todo-row-${id}`

watch(
  () => todos.cursorId,
  (id) => {
    if (id !== null) void nextTick(() => document.getElementById(rowId(id))?.scrollIntoView({ block: 'nearest' }))
  },
)

function subtasks(t: Todo): string {
  const kids = childrenOf(todos.items, t.id)
  return kids.length ? `${kids.filter((k) => k.done).length}/${kids.length} subtasks` : ''
}
function select(id: number) {
  if (ui.mode === 'insert' || id === DRAFT_ID) return
  todos.setCursor(id)
  ui.setDetails(true)
  cmd.focusPane('todos')
}
function edit(id: number, field: EditField = 'label') {
  if (id === DRAFT_ID || ui.mode === 'insert') return
  ui.setPane('todos')
  cmd.startEdit(field, id)
}
/** Field being edited in this row, if any. */
const editing = (id: number) => (ui.edit?.pane === 'todos' && ui.edit.id === id ? ui.edit.field : null)
</script>

<template>
  <section :aria-label="`Todos in ${title}`" :aria-busy="todos.loading">
    <div
      id="pane-todos"
      class="tree"
      role="tree"
      tabindex="0"
      data-pane="todos"
      :aria-label="`Todos in ${title}`"
      :aria-activedescendant="todos.cursorId !== null ? rowId(todos.cursorId) : undefined"
      @focus="ui.setPane('todos')"
    >
      <div v-for="g in todos.groups" :key="g.id" role="group" :aria-label="g.title">
        <GroupHeader :title="g.title" :count="g.count" :color="g.color" :open="!g.closed" @toggle="todos.toggleGroup(g.id)" />
        <ul v-if="!g.closed" class="rows" role="presentation">
          <li
            v-for="{ item, depth, hasChildren, collapsed } in g.rows"
            :id="rowId(item.id)"
            :key="item.id"
            role="treeitem"
            class="row"
            :class="{ 'row--cursor': item.id === todos.cursorId, 'row--active': item.id === todos.cursorId && focused, 'row--done': item.done }"
            :style="{ paddingLeft: `${depth * 44}px` }"
            :aria-level="depth + 1"
            :aria-selected="item.id === todos.cursorId"
            :aria-expanded="hasChildren ? !collapsed : undefined"
            @click="select(item.id)"
            @dblclick.prevent="edit(item.id)"
          >
            <div class="main">
              <TodoCheck tabindex="-1" :label="item.label || 'New todo'" :done="item.done || !!overview.doneToday(item)" @toggle="cmd.toggleDone(item.id)" />
              <InlineEditor v-if="editing(item.id) === 'label'" field="label" />
              <template v-else>
                <span class="label"><HighlightText :text="item.label" :query="query" /></span>
                <button
                  v-if="hasChildren"
                  type="button"
                  class="sub"
                  tabindex="-1"
                  :aria-label="`${collapsed ? 'Show' : 'Hide'} subtasks of ${item.label}`"
                  @click.stop="cmd.toggleFold(item.id)"
                  @dblclick.stop
                >
                  {{ subtasks(item) }}<Icon name="chevron" :size="14" :class="{ closed: collapsed }" />
                </button>
              </template>
            </div>
            <InlineEditor v-if="editing(item.id) && editing(item.id) !== 'label'" :field="editing(item.id)!" wide />
            <TodoChips v-else-if="item.id !== DRAFT_ID" :todo="item" />
          </li>
        </ul>
      </div>
    </div>

    <template v-if="!todos.rows.length && !todos.groups.length">
      <p v-if="!ws.loaded" class="empty">{{ ui.connected === false ? 'Backend offline. Retrying…' : 'Loading…' }}</p>
      <p v-else-if="todos.workspaceId === null" class="empty">
        {{ ws.items.length ? 'Select a workspace and press l / enter.' : 'Create a workspace first.' }}
      </p>
      <p v-else-if="!todos.loaded" class="empty">{{ ui.connected === false ? 'Backend offline.' : 'Loading…' }}</p>
      <p v-else-if="query" class="empty">No todos match “{{ query }}”.</p>
      <p v-else-if="completed.length" class="empty">All done. Press <kbd>a</kbd> to add another.</p>
      <p v-else class="empty">No todos yet. Press <kbd>a</kbd> to add one.</p>
    </template>

    <template v-if="completed.length">
      <GroupHeader title="Completed today" :count="completed.length" color="var(--green)" :open="completedOpen" @toggle="completedOpen = !completedOpen" />
      <ul v-if="completedOpen" class="rows">
        <li v-for="e in completed" :key="e.id" class="row row--done">
          <div class="main">
            <TodoCheck :label="`Reopen ${e.label}`" done @toggle="cmd.reopen(e.id)" />
            <span class="label">{{ e.label }}</span>
          </div>
          <span class="chips">
            <span class="chip chip--green">Done {{ formatTime(e.at) }}</span>
            <span v-if="e.data.recurrence" class="chip chip--teal">↻ {{ formatRecurrence(e.data.recurrence) }}</span>
          </span>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.tree {
  display: flex;
  flex-direction: column;
  gap: 14px;
  overflow: visible;
}
section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  min-height: 52px;
  padding-right: 12px;
  border-bottom: 1px solid var(--row-line);
  cursor: default;
}
.row:hover {
  background: #202030;
}
.row--cursor,
.row--active {
  background: var(--row-line);
}
.row--active {
  box-shadow: inset 3px 0 0 var(--accent);
}
.main {
  flex: 1 1 240px;
  min-width: 0;
  display: flex;
  align-items: center;
}
.label {
  min-width: 0;
  font-weight: 500;
  overflow-wrap: anywhere;
}
.row--done .label {
  color: var(--dim);
  text-decoration: line-through;
}
.sub {
  flex: none;
  display: flex;
  align-items: center;
  gap: 2px;
  min-height: 32px;
  margin-left: 8px;
  padding: 0 4px;
  background: none;
  border: none;
  border-radius: 4px;
  color: var(--muted);
  font-size: 12px;
}
.sub:hover {
  color: var(--accent);
}
.closed {
  transform: rotate(-90deg);
}
.chips {
  padding: 4px 0;
}
@media (max-width: 699px) {
  .row > .chips {
    padding: 0 0 8px 44px;
  }
  .main {
    flex-basis: 100%;
  }
}
</style>
