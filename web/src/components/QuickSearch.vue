<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import HighlightText from './HighlightText.vue'
import Icon, { type IconName } from './Icon.vue'
import TodoChips from './TodoChips.vue'
import type { Todo } from '../api/types'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { shortcut } from '../utils/platform'
import { parseQuickAdd } from '../utils/quickAdd'
import { pathOf } from '../utils/tree'

const emit = defineEmits<{ close: [] }>()
const ui = useUiStore()
const ws = useWorkspacesStore()
const overview = useOverviewStore()
const cmd = useCommands()

const SCOPES = ['all', 'todos', 'workspaces', 'actions'] as const
type Scope = (typeof SCOPES)[number]
interface Result {
  key: string
  scope: Exclude<Scope, 'all'>
  icon: IconName
  title: string
  detail: string
  todo?: Todo
  run: () => unknown
}
const PER_GROUP = 6 // shown per group in "All"; a single scope shows up to MAX
const MAX = 50

const text = ref('')
const scope = ref<Scope>('all')
const index = ref(0)
const input = ref<HTMLInputElement | null>(null)
onMounted(() => input.value?.focus())

const query = computed(() => text.value.trim())
const matches = (label: string) => label.toLowerCase().includes(query.value.toLowerCase())
const path = (id: number) => pathOf(ws.items, id).join(' / ')

const found = computed<Record<Exclude<Scope, 'all'>, Result[]>>(() => {
  const actions: Result[] = [
    { key: 'summary', icon: 'summary' as const, title: 'Open summary', detail: 'View', run: () => cmd.showView('summary') },
    { key: 'tracker', icon: 'tracker' as const, title: 'Open tracker', detail: 'View', run: () => cmd.showView('tracker') },
    { key: 'list', icon: 'list' as const, title: 'Show list', detail: 'View', run: () => cmd.showView('list') },
    { key: 'board', icon: 'board' as const, title: 'Show board', detail: 'View', run: () => cmd.showView('board') },
    { key: 'matrix', icon: 'matrix' as const, title: 'Show matrix', detail: 'View', run: () => cmd.showView('matrix') },
    { key: 'help', icon: 'list' as const, title: 'Keyboard shortcuts', detail: 'Help', run: () => cmd.toggleHelp(true) },
  ].filter((a) => matches(a.title)).map((a) => ({ ...a, scope: 'actions' as const }))
  const dest = ws.quickAddTarget
  if (query.value && dest) {
    actions.unshift({
      key: 'create',
      scope: 'actions',
      icon: 'plus',
      title: `Create todo “${query.value}” in ${dest.label}`,
      detail: `Quick add · ${path(dest.id)}`,
      run: async () => {
        if (await cmd.createTodo(dest.id, parseQuickAdd(query.value))) ui.toast('success', `✓ Added to ${dest.label}`)
      },
    })
  }
  return {
    todos: overview.open
      .filter((t) => matches(t.label))
      .map((t) => ({ key: `t${t.id}`, scope: 'todos', icon: 'todo', title: t.label, detail: path(t.workspace_id), todo: t, run: () => cmd.openTodo(t) })),
    workspaces: ws.items
      .filter((w) => matches(w.label))
      .map((w) => ({ key: `w${w.id}`, scope: 'workspaces', icon: w.icon ?? 'folder', title: w.label, detail: path(w.id), run: () => cmd.openWorkspace(w.id, true) })),
    actions,
  }
})
const counts = computed(() => {
  const { todos, workspaces, actions } = found.value
  return { all: todos.length + workspaces.length + actions.length, todos: todos.length, workspaces: workspaces.length, actions: actions.length }
})
const groups = computed(() =>
  SCOPES.slice(1)
    .filter((s) => scope.value === 'all' || scope.value === s)
    .map((s) => ({ scope: s, total: counts.value[s], results: found.value[s as Result['scope']].slice(0, scope.value === 'all' ? PER_GROUP : MAX) }))
    .filter((g) => g.results.length),
)
const results = computed(() => groups.value.flatMap((g) => g.results))
const selected = computed(() => results.value[index.value])

watch([query, scope], () => (index.value = 0))
watch(results, (r) => (index.value = Math.max(0, Math.min(index.value, r.length - 1))))
watch(index, () => void nextTick(() => document.querySelector('.result[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' })))

function open(r: Result | undefined) {
  if (!r) return
  emit('close')
  void r.run()
}
function onKeydown(ev: KeyboardEvent) {
  if (ev.isComposing) return
  const n = results.value.length
  if (ev.key === 'ArrowDown') index.value = n ? (index.value + 1) % n : 0
  else if (ev.key === 'ArrowUp') index.value = n ? (index.value + n - 1) % n : 0
  else if (ev.key === 'Tab') scope.value = SCOPES[(SCOPES.indexOf(scope.value) + (ev.shiftKey ? SCOPES.length - 1 : 1)) % SCOPES.length]!
  else if (ev.key === 'Enter') {
    // On a todo, ⌘↵ completes it and keeps the search open; elsewhere it runs the row like ↵.
    const todo = selected.value?.todo
    if (todo && (ev.metaKey || ev.ctrlKey)) void cmd.complete(todo)
    else open(selected.value)
  } else return
  ev.preventDefault()
}
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="panel" role="dialog" aria-modal="true" aria-label="Quick search" @keydown="onKeydown">
      <div class="query">
        <Icon name="search" :size="20" />
        <input
          ref="input"
          v-model="text"
          type="text"
          role="combobox"
          aria-expanded="true"
          aria-controls="search-results"
          :aria-activedescendant="selected ? `search-${selected.key}` : undefined"
          aria-label="Search todos, workspaces and actions"
          placeholder="Search todos, workspaces, actions…"
          autocomplete="off"
          spellcheck="false"
        />
        <button type="button" class="key" tabindex="-1" aria-label="Close search" @click="emit('close')">Esc</button>
      </div>
      <div class="scopes" role="group" aria-label="Scope">
        <button v-for="s in SCOPES" :key="s" type="button" tabindex="-1" :aria-pressed="scope === s" @mousedown.prevent @click="scope = s">
          {{ s[0]!.toUpperCase() + s.slice(1) }} <span>{{ counts[s] }}</span>
        </button>
      </div>
      <div id="search-results" class="results" role="listbox" aria-label="Results">
        <div v-for="g in groups" :key="g.scope" role="group" :aria-label="g.scope">
          <div class="caption" aria-hidden="true">{{ g.scope }} · {{ g.total }}</div>
          <div
            v-for="r in g.results"
            :id="`search-${r.key}`"
            :key="r.key"
            class="result"
            role="option"
            :aria-selected="r === selected"
            @mousedown.prevent
            @click="open(r)"
          >
            <span class="tile"><Icon :name="r.icon" :size="16" /></span>
            <div class="text">
              <div class="title"><template v-if="r.key === 'create'">{{ r.title }}</template><HighlightText v-else :text="r.title" :query="query" /></div>
              <div class="detail">{{ r.detail }}</div>
            </div>
            <TodoChips v-if="r.todo" :todo="r.todo" short />
            <span v-if="r === selected" class="detail enter">{{ r.todo || r.scope === 'workspaces' ? 'Open' : 'Run' }} <kbd class="key">↵</kbd></span>
          </div>
        </div>
        <p v-if="!results.length" class="empty">No matches.</p>
      </div>
      <div class="foot">
        <span><kbd class="key">↑</kbd> <kbd class="key">↓</kbd> navigate</span>
        <span><kbd class="key">↵</kbd> open</span>
        <span><kbd class="key">{{ shortcut('↵') }}</kbd> mark done</span>
        <span><kbd class="key">Tab</kbd> switch scope</span>
        <span class="total" aria-live="polite">{{ counts[scope] }} {{ counts[scope] === 1 ? 'result' : 'results' }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 20;
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: min(96px, 10vh) 24px 24px;
  background: rgb(17 17 27 / 0.66);
}
.panel {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 680px;
  max-height: 100%;
  overflow: hidden;
  background: var(--overlay);
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: 0 24px 60px rgb(0 0 0 / 0.5);
}
.query {
  flex: none;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 16px;
  border-bottom: 1px solid var(--cursor);
  color: var(--accent);
}
.query input {
  flex: 1;
  min-width: 0;
  min-height: 56px;
  background: none;
  border: none;
  outline: none;
  color: var(--text);
  font-size: 16px;
}
.query input::placeholder {
  color: var(--muted);
}
.query .key {
  background: none;
}
.scopes {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  padding: 6px 12px;
  border-bottom: 1px solid var(--cursor);
}
.scopes button {
  min-height: 44px;
  padding: 0 12px;
  background: none;
  border: none;
  border-radius: 8px;
  color: var(--muted);
}
.scopes button:hover {
  color: var(--text);
}
.scopes button[aria-pressed='true'] {
  background: var(--cursor);
  color: var(--accent);
  font-weight: 600;
}
.scopes span {
  color: var(--muted);
  font-weight: 400;
}
.results {
  min-height: 0;
  padding-bottom: 6px;
  overflow-y: auto;
}
.results .caption {
  padding: 10px 16px 2px;
}
.result {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 52px;
  padding: 4px 16px;
  cursor: pointer;
}
.result:hover {
  background: #202030;
}
.result[aria-selected='true'] {
  background: var(--row-line);
  box-shadow: inset 3px 0 0 var(--accent);
}
.tile {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: var(--cursor);
  color: var(--accent);
}
.text {
  flex: 1;
  min-width: 0;
}
.title {
  font-weight: 500;
  overflow-wrap: anywhere;
}
.title :deep(mark) {
  color: var(--accent);
  font-weight: 700;
  text-decoration: none;
}
.detail {
  color: var(--muted);
  font-size: 12px;
}
.enter {
  flex: none;
}
.result .chips {
  justify-content: flex-end;
}
.foot {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 16px;
  padding: 10px 16px;
  border-top: 1px solid var(--cursor);
  color: var(--muted);
  font-size: 12px;
}
.total {
  flex: 1;
  text-align: right;
}
@media (max-width: 699px) {
  .result .chips,
  .enter {
    display: none;
  }
}
</style>
