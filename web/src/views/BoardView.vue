<script setup lang="ts">
import { computed } from 'vue'
import HighlightText from '../components/HighlightText.vue'
import QuickAddInput from '../components/QuickAddInput.vue'
import TodoCheck from '../components/TodoCheck.vue'
import TodoFilter from '../components/TodoFilter.vue'
import WorkspaceHeader from '../components/WorkspaceHeader.vue'
import WorkspaceLayout from '../components/WorkspaceLayout.vue'
import type { Todo } from '../api/types'
import { useCardCursor } from '../composables/useCardCursor'
import { useCardDrag } from '../composables/useCardDrag'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useTodosStore } from '../stores/todos'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { formatDue, formatEffort, formatRecurrence } from '../utils/date'
import { columnDue, dueGroup, urgencyLabel, type DueGroup } from '../utils/plan'
import { childrenOf } from '../utils/tree'

const ui = useUiStore()
const ws = useWorkspacesStore()
const todos = useTodosStore()
const overview = useOverviewStore()
const cmd = useCommands()
const { cardId, select } = useCardCursor()

const { dragging, over, onDragStart, endDrag, onDrop } = useCardDrag<DueGroup>(async (t, to) => {
  const due = columnDue(to, ui.today)
  if (due === undefined || dueGroup(t.due, ui.today) === to) return
  if (await cmd.updateTodo(t.id, { due })) ui.toast('success', t.label, due ? `due ${formatDue(due)}` : 'no due date')
})
function onDragOver(ev: DragEvent, column: DueGroup) {
  const allowed = columnDue(column, ui.today) !== undefined
  if (allowed) ev.preventDefault() // marks the column as a drop target
  over.value = allowed ? column : null
}

const DOTS = ['', 'var(--low)', 'var(--yellow)', 'var(--orange)', 'var(--red)']
const doneToday = computed(() => overview.completedToday.filter((e) => e.workspace_id === todos.workspaceId).length)

function empty(column: string): string {
  if (todos.filter) return 'No matches.'
  if (column === 'today') return `Nothing due today.${doneToday.value ? ` ${doneToday.value} done so far.` : ''}`
  return column === 'overdue' ? 'Nothing overdue.' : 'Nothing here.'
}
/** Text after the due date. */
function meta(t: Todo): string {
  const kids = childrenOf(todos.items, t.id)
  const parent = t.parent_id !== null ? todos.items.find((x) => x.id === t.parent_id) : undefined
  return [
    t.effort ? formatEffort(t.effort) : '',
    t.recurrence ? `↻ ${formatRecurrence(t.recurrence)}` : '',
    kids.length ? `${kids.filter((k) => k.done).length}/${kids.length} subtasks` : '',
    parent ? `in ${parent.label}` : '',
  ]
    .filter(Boolean)
    .map((s) => ` · ${s}`)
    .join('')
}
</script>

<template>
  <WorkspaceLayout>
    <WorkspaceHeader><TodoFilter /></WorkspaceHeader>
    <QuickAddInput v-if="ws.opened" :key="ws.opened.id" :workspace="ws.opened" />
    <div id="pane-todos" class="scroll" tabindex="0" data-pane="todos" role="group" aria-label="Board" @focus="ui.setPane('todos')">
      <div class="columns">
        <section v-for="c in todos.board" :key="c.id" class="column" :class="{ 'column--over': over === c.id }" :aria-labelledby="`col-${c.id}`" @dragover="onDragOver($event, c.id)" @drop.prevent="onDrop(c.id)">
          <h2 :id="`col-${c.id}`">
            <span class="dot" :style="{ background: c.color }" aria-hidden="true" />{{ c.title }}<span class="count">{{ c.todos.length }}</span>
          </h2>
          <article
            v-for="t in c.todos"
            :id="cardId(t.id)"
            :key="t.id"
            class="card"
            :class="{ 'card--cursor': t.id === todos.cursorId, 'card--active': t.id === todos.cursorId && ui.pane === 'todos', 'card--dragging': t.id === dragging }"
            :aria-current="t.id === todos.cursorId || undefined"
            draggable="true"
            @dragstart="onDragStart($event, t.id)"
            @dragend="endDrag"
            @click="select(t.id)"
          >
            <div class="top">
              <TodoCheck :label="t.label" :done="!!overview.doneToday(t)" @toggle="cmd.toggleDone(t.id)" />
              <span class="label"><HighlightText :text="t.label" :query="todos.filter.trim()" /></span>
              <span class="dot" :style="{ background: DOTS[t.urgency] }" role="img" :aria-label="`${urgencyLabel(t.urgency)} urgency`" :title="`${urgencyLabel(t.urgency)} urgency`" />
            </div>
            <div class="meta">
              <span v-if="t.due && t.due < ui.today" class="late">Overdue {{ formatDue(t.due) }}</span>
              <span v-else-if="overview.doneToday(t)" class="done">Done today · next {{ formatDue(t.due) }}</span>
              <template v-else>{{ t.due ? formatDue(t.due) : 'No date' }}</template>{{ meta(t) }}
            </div>
          </article>
          <p v-if="!c.todos.length && todos.loaded">{{ empty(c.id) }}</p>
        </section>
      </div>
    </div>
    <footer class="legend">
      <span>Urgency</span>
      <span v-for="n in 4" :key="n" class="level"><span class="dot" :style="{ background: DOTS[n] }" aria-hidden="true" />{{ urgencyLabel(n) }}</span>
      <span class="hint">Drag a card to another column to change its date · click it for details</span>
    </footer>
  </WorkspaceLayout>
</template>

<style scoped>
.scroll {
  flex: 1;
  display: flex; /* stretches the columns, so a card can be dropped anywhere down the page */
  overflow-x: auto;
  outline-offset: 4px;
}
/* the selected card shows the focus */
.scroll:has([aria-current]) {
  outline: none;
}
.columns {
  flex: 1;
  min-width: 760px;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 20px;
  padding: 2px;
}
.column {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
  border-radius: 10px;
}
.column--over {
  background: var(--hover);
  outline: 2px dashed var(--border);
}
h2 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}
.count {
  color: var(--muted);
  font-weight: 400;
}
p {
  margin: 0;
  padding: 4px 2px;
  color: var(--muted);
}
.card {
  gap: 2px;
  padding: 10px 12px;
  border-color: var(--line);
  border-radius: 10px;
  cursor: grab;
}
.card:hover,
.card--cursor {
  border-color: #585b70;
}
.card--active {
  border-color: var(--accent);
}
.card--dragging {
  opacity: 0.5;
}
.top {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-left: -12px;
}
.top .check {
  min-height: 28px;
}
.label {
  flex: 1;
  min-width: 0;
  font-weight: 500;
  overflow-wrap: anywhere;
}
.meta {
  margin-left: 36px;
  color: var(--muted);
  font-size: 12px;
}
.late {
  color: var(--red);
}
.done {
  color: var(--green);
}
.legend {
  position: sticky;
  bottom: 0;
  margin: 0 -24px -24px;
  padding: 12px 24px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 16px;
  background: var(--bg);
  border-top: 1px solid var(--line);
  color: var(--muted);
  font-size: 12px;
}
.level {
  display: flex;
  align-items: center;
  gap: 6px;
}
.hint {
  flex: 1;
  text-align: right;
}
@media (max-width: 699px) {
  .legend {
    margin: 0 -12px -12px;
    padding: 12px;
  }
}
</style>
