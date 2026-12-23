<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import DetailField from './DetailField.vue'
import TodoCheck from './TodoCheck.vue'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useTodosStore } from '../stores/todos'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { formatEffort, formatLongDate, formatRecurrence, fromISODate, parseDue, parseEffort, parseRecurrence } from '../utils/date'
import { childrenOf } from '../utils/tree'

const ui = useUiStore()
const ws = useWorkspacesStore()
const todos = useTodosStore()
const overview = useOverviewStore()
const cmd = useCommands()

const todo = computed(() => todos.current)
const kids = computed(() => (todo.value ? childrenOf(todos.items, todo.value.id) : []))
const LEVELS = [
  { n: 1, label: 'Low', tone: 'var(--text)', bg: 'var(--cursor)' },
  { n: 2, label: 'Medium', tone: 'var(--yellow)', bg: 'var(--yellow-bg)' },
  { n: 3, label: 'High', tone: 'var(--orange)', bg: 'var(--orange-bg)' },
  { n: 4, label: 'Critical', tone: 'var(--red)', bg: 'var(--red-bg)' },
]

const subtask = ref<string | null>(null)
const subtaskInput = ref<HTMLInputElement | null>(null)
watch(
  () => todo.value?.id,
  () => (subtask.value = null),
)
function startSubtask() {
  subtask.value = ''
  void nextTick(() => subtaskInput.value?.focus())
}
async function addSubtask() {
  const label = subtask.value?.trim()
  const t = todo.value
  if (!label || !t) return
  if (await cmd.createTodo(t.workspace_id, { label }, t.id)) subtask.value = ''
}

function saveNotes(ev: Event) {
  if (todo.value) void cmd.updateTodo(todo.value.id, { notes: (ev.target as HTMLTextAreaElement).value })
}
function close() {
  ui.setDetails(false)
  cmd.focusPane('todos')
}
function remove() {
  ui.setPane('todos')
  cmd.remove()
}
</script>

<template>
  <aside class="details" aria-label="Todo details">
    <div class="head">
      <span class="caption">Details</span>
      <button type="button" class="close" aria-label="Close details" @click="close">✕</button>
    </div>
    <!-- keyed: a field's unsaved text never carries over to the next todo -->
    <div v-if="todo" :key="todo.id" class="content">
      <h2>{{ todo.label }}</h2>

      <div class="fields">
        <label for="detail-due">Due</label>
        <DetailField
          id="detail-due"
          :text="todo.due ?? ''"
          :display="todo.due ? formatLongDate(fromISODate(todo.due)!) : 'No date'"
          hint="tomorrow, +3d, 2026-12-31"
          :parse="parseDue"
          :save="(due) => cmd.updateTodo(todo!.id, { due })"
        />
        <span id="detail-urgency">Urgency</span>
        <div class="levels" role="group" aria-labelledby="detail-urgency">
          <button
            v-for="l in LEVELS"
            :key="l.n"
            type="button"
            :aria-pressed="todo.urgency === l.n"
            :style="{ '--tone': l.tone, '--tone-bg': l.bg }"
            @click="cmd.updateTodo(todo.id, { urgency: l.n })"
          >
            {{ l.label }}
          </button>
        </div>
        <label for="detail-effort">Effort</label>
        <DetailField
          id="detail-effort"
          :text="formatEffort(todo.effort)"
          :display="formatEffort(todo.effort) || 'None'"
          hint="30m, 1h, 1h30m"
          :parse="parseEffort"
          :save="(effort) => cmd.updateTodo(todo!.id, { effort })"
        />
        <label for="detail-repeat">Repeat</label>
        <DetailField
          id="detail-repeat"
          :text="todo.recurrence ? formatRecurrence(todo.recurrence) : ''"
          :display="todo.recurrence ? formatRecurrence(todo.recurrence) : 'Does not repeat'"
          hint="weekly, every 3 days"
          :parse="parseRecurrence"
          :save="(recurrence) => cmd.updateTodo(todo!.id, { recurrence })"
        />
        <span>Workspace</span>
        <span class="path">{{ ws.openPath.join(' / ') }}</span>
      </div>

      <section class="subtasks" aria-labelledby="detail-subtasks">
        <h3 id="detail-subtasks" class="caption">
          Subtasks<template v-if="kids.length"> · {{ kids.filter((k) => k.done).length }}/{{ kids.length }}</template>
        </h3>
        <div v-for="k in kids" :key="k.id" class="subtask" :class="{ done: k.done }">
          <TodoCheck :label="k.label" :done="k.done || !!overview.doneToday(k)" @toggle="cmd.toggleDone(k.id)" /><span>{{ k.label }}</span>
        </div>
        <input
          v-if="subtask !== null"
          ref="subtaskInput"
          v-model="subtask"
          class="new-subtask"
          aria-label="New subtask"
          placeholder="New subtask, Enter to add"
          @keydown.enter.prevent="addSubtask"
          @keydown.esc.stop.prevent="subtask = null"
        />
        <button v-else type="button" class="link-btn add" @click="startSubtask">+ Add subtask</button>
      </section>

      <div class="notes">
        <label for="detail-notes" class="caption">Notes</label>
        <textarea id="detail-notes" rows="3" placeholder="Add notes" :value="todo.notes" @change="saveNotes" />
      </div>

      <div class="foot">
        <button type="button" class="done-btn" @click="cmd.toggleDone(todo.id)">{{ todo.done ? '↺ Reopen' : overview.doneToday(todo) ? '↺ Undo today' : '✓ Mark done' }}</button>
        <button type="button" class="delete-btn" @click="remove">Delete</button>
      </div>
    </div>
    <p v-else class="empty">Select a todo to see its details.</p>
  </aside>
</template>

<style scoped>
.details,
.content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.details {
  padding: 20px;
  overflow-y: auto;
  background: var(--overlay);
  border-left: 1px solid var(--cursor);
}
.content {
  flex: 1;
}
.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
h2 {
  margin: 0;
  font-size: 18px;
  line-height: 26px;
  overflow-wrap: anywhere;
}
.close {
  width: 44px;
  height: 44px;
  margin: -10px -10px -10px 0;
  background: none;
  border: none;
  color: var(--muted);
}
.close:hover {
  color: var(--text);
}
.fields {
  display: grid;
  grid-template-columns: 76px minmax(0, 1fr);
  gap: 8px 12px;
  align-items: center;
  color: var(--muted);
}
.fields > :nth-child(even) {
  color: var(--text);
}
.levels {
  display: flex;
  gap: 4px;
}
.levels button {
  flex: 1 1 auto;
  min-height: 44px;
  padding: 0 4px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--muted);
}
.levels button:hover {
  color: var(--text);
}
.levels button[aria-pressed='true'] {
  background: var(--tone-bg);
  border-color: var(--tone);
  color: var(--tone);
  font-weight: 600;
}
.path {
  overflow-wrap: anywhere;
}
.subtasks,
.notes {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.subtask {
  display: flex;
  align-items: center;
  margin-left: -13px;
  overflow-wrap: anywhere;
}
.subtask.done span {
  color: var(--dim);
  text-decoration: line-through;
}
.subtask.done :deep(.box) {
  color: var(--bg);
  text-decoration: none;
}
.add {
  align-self: flex-start;
  min-height: 44px;
  padding: 0;
}
.new-subtask,
textarea {
  width: 100%;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.new-subtask {
  min-height: 44px;
  padding: 0 12px;
}
.notes {
  gap: 6px;
}
textarea {
  padding: 10px 12px;
  resize: vertical;
}
::placeholder {
  color: var(--muted);
}
.foot {
  margin-top: auto;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.foot button {
  min-height: 44px;
  padding: 0 14px;
  border-radius: 8px;
}
.done-btn {
  flex: 1;
  background: var(--green);
  border: none;
  color: var(--bg);
  font-weight: 600;
}
.delete-btn {
  background: none;
  border: 1px solid var(--border);
  color: var(--red);
}
.foot button:hover {
  filter: brightness(1.15);
}
</style>
