<script setup lang="ts">
import Icon from '../components/Icon.vue'
import TodoCheck from '../components/TodoCheck.vue'
import TodoChips from '../components/TodoChips.vue'
import WorkspaceHeader from '../components/WorkspaceHeader.vue'
import WorkspaceLayout from '../components/WorkspaceLayout.vue'
import { useCardCursor } from '../composables/useCardCursor'
import { useCardDrag } from '../composables/useCardDrag'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useTodosStore } from '../stores/todos'
import { useUiStore } from '../stores/ui'
import { formatDue } from '../utils/date'
import { dropPatch, quadrantOf, type Quadrant } from '../utils/plan'

const ui = useUiStore()
const todos = useTodosStore()
const overview = useOverviewStore()
const cmd = useCommands()
const { cardId, select } = useCardCursor()

const { dragging, over, onDragStart, endDrag, onDrop } = useCardDrag<Quadrant>(async (t, to) => {
  if (quadrantOf(t, ui.today) === to) return
  const patch = dropPatch(t, to, ui.today)
  if (!(await cmd.updateTodo(t.id, patch))) return
  if (quadrantOf({ ...t, ...patch }, ui.today) !== to) ui.toast('info', `${t.label} is still urgent`, `due ${formatDue(t.due)}; change the date to move it`)
})
</script>

<template>
  <WorkspaceLayout>
    <WorkspaceHeader
      suffix=" · priority matrix"
      text="Urgent means due within 3 days or High and above. Star a todo to mark it important. Drag a todo to another box to move it."
    >
      <span class="key-hint"><Icon name="important" :size="16" filled />Important · toggle with <kbd class="key">M</kbd></span>
    </WorkspaceHeader>
    <div id="pane-todos" class="matrix" tabindex="0" data-pane="todos" role="group" aria-label="Priority matrix" @focus="ui.setPane('todos')">
      <span class="axis axis--urgent" aria-hidden="true">Urgent</span>
      <span class="axis axis--not-urgent" aria-hidden="true">Not urgent</span>
      <span class="axis axis--important" aria-hidden="true">Important</span>
      <span class="axis axis--not-important" aria-hidden="true">Not important</span>
      <span class="rule rule--v" aria-hidden="true" /><span class="rule rule--h" aria-hidden="true" />
      <section
        v-for="q in todos.matrix"
        :key="q.id"
        class="quadrant"
        :class="[`quadrant--${q.id}`, { 'quadrant--over': over === q.id }]"
        :style="{ '--tone': q.color }"
        :aria-labelledby="`quad-${q.id}`"
        @dragover.prevent="over = q.id"
        @drop.prevent="onDrop(q.id)"
      >
        <div class="title"><h2 :id="`quad-${q.id}`">{{ q.title }}</h2><span class="hint">{{ q.todos.length }}</span></div>
        <span class="hint">{{ q.hint }}</span>
        <article
          v-for="t in q.todos"
          :id="cardId(t.id)"
          :key="t.id"
          class="todo"
          :class="{ 'todo--cursor': t.id === todos.cursorId, 'todo--dragging': t.id === dragging }"
          :aria-current="t.id === todos.cursorId || undefined"
          draggable="true"
          @dragstart="onDragStart($event, t.id)"
          @dragend="endDrag"
          @click="select(t.id)"
        >
          <div class="top">
            <TodoCheck :label="t.label" :done="!!overview.doneToday(t)" @toggle="cmd.toggleDone(t.id)" />
            <span class="label">{{ t.label }}</span>
            <button type="button" class="star" :aria-pressed="t.important" :aria-label="`Important: ${t.label}`" @click.stop="cmd.toggleImportant(t.id)">
              <Icon name="important" :size="16" :filled="t.important" />
            </button>
          </div>
          <TodoChips :todo="t" />
        </article>
        <p v-if="!q.todos.length && todos.loaded">
          {{ q.id === 'drop' ? 'Nothing here. Low-importance todos with no near due date land here.' : 'Nothing here.' }}
        </p>
      </section>
    </div>
  </WorkspaceLayout>
</template>

<style scoped>
.matrix {
  flex: 1;
  display: grid;
  grid-template-columns: 20px minmax(0, 1fr) 2px minmax(0, 1fr);
  grid-template-rows: auto minmax(240px, auto) 2px minmax(240px, auto);
  align-content: start;
  gap: 16px;
  outline-offset: 4px;
  max-width: 1100px;
}
.axis {
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-align: center;
  text-transform: uppercase;
}
.axis--urgent {
  grid-area: 1 / 2;
  color: var(--red);
}
.axis--not-urgent {
  grid-area: 1 / 4;
}
.axis--important,
.axis--not-important {
  writing-mode: vertical-rl;
  transform: rotate(180deg);
}
.axis--important {
  grid-area: 2 / 1;
  color: var(--accent);
}
.axis--not-important {
  grid-area: 4 / 1;
}
.quadrant {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 12px;
  background: var(--overlay);
  border: 1px solid var(--cursor);
  border-top: 3px solid var(--tone);
}
.quadrant--do {
  grid-area: 2 / 2;
}
.quadrant--schedule {
  grid-area: 2 / 4;
}
.quadrant--quick {
  grid-area: 4 / 2;
}
.quadrant--drop {
  grid-area: 4 / 4;
  border-style: dashed;
  border-color: var(--border);
  border-top: 3px solid var(--tone);
}
/* the selected card shows the focus */
.matrix:has([aria-current]) {
  outline: none;
}
.quadrant--over {
  background: var(--hover);
}
.rule {
  background: var(--row-line);
  border-radius: 2px;
}
.rule--v {
  grid-area: 2 / 3 / 5 / 4;
}
.rule--h {
  grid-area: 3 / 2 / 4 / 5;
}
.title {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
}
.todo {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px 12px;
  background: var(--bg);
  border: 1px solid var(--cursor);
  cursor: grab;
}
.todo:hover {
  border-color: #585b70;
}
.todo--cursor,
.todo--cursor:hover {
  border-color: var(--accent);
  box-shadow: 0 0 0 1px var(--accent);
}
.todo--dragging {
  opacity: 0.5;
}
.top {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 0 -12px;
}
.top .check {
  min-height: 24px;
}
.label {
  flex: 1;
  min-width: 0;
  font-weight: 500;
  overflow-wrap: anywhere;
}
.star {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 24px;
  background: none;
  border: none;
  color: var(--muted);
}
.star[aria-pressed='true'],
.star:hover,
.key-hint .icon {
  color: var(--yellow);
}
.key-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  color: var(--muted);
}
p {
  margin: 0;
  padding: 18px 12px;
  color: var(--muted);
  text-align: center;
}
h2 {
  margin: 0;
  font-size: 15px;
  line-height: 22px;
  color: var(--tone);
}
.hint {
  color: var(--muted);
  font-size: 12px;
}
@media (max-width: 699px) {
  .matrix {
    display: flex;
    flex-direction: column;
  }
  .axis,
  .rule {
    display: none;
  }
  .quadrant {
    min-height: 160px;
  }
}
</style>
