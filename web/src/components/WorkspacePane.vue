<script setup lang="ts">
import { computed, nextTick, watch } from 'vue'
import FilterInput from './FilterInput.vue'
import HighlightText from './HighlightText.vue'
import Icon from './Icon.vue'
import InlineEditor from './InlineEditor.vue'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { DRAFT_ID, useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { isGlobalView } from '../utils/view'

const ui = useUiStore()
const ws = useWorkspacesStore()
const overview = useOverviewStore()
const cmd = useCommands()

const focused = computed(() => ui.pane === 'workspaces')
/** Shown while filtering, so an active filter is never invisible. */
const showFilter = computed(() => !!ws.filter || (ui.mode === 'search' && ui.searchPane === 'workspaces'))
const query = computed(() => ws.filter.trim())
const rowId = (id: number) => `ws-row-${id}`

/** Top-level workspaces with children are section headings; a run of childless ones gets an "Other" caption. */
const rows = computed(() => {
  let afterSection = false
  let captioned = false
  return ws.rows.map((r) => {
    const heading = r.depth === 0 && r.hasChildren
    if (heading) {
      afterSection = true
      captioned = false
    }
    const caption = r.depth === 0 && !heading && afterSection && !captioned
    if (caption) captioned = true
    return { ...r, heading, caption }
  })
})

watch(
  () => ws.cursorId,
  (id) => {
    if (id !== null) void nextTick(() => document.getElementById(rowId(id))?.scrollIntoView({ block: 'nearest' }))
  },
)

function select(id: number) {
  if (ui.mode === 'insert' || id === DRAFT_ID) return
  ui.setPane('workspaces')
  void cmd.openWorkspace(id, ui.narrow)
}
function rename(id: number) {
  if (id === DRAFT_ID) return
  ui.setPane('workspaces')
  cmd.startEdit('label', id)
}
function fold(id: number) {
  ui.setPane('workspaces')
  cmd.toggleFold(id)
}
function addWorkspace() {
  if (ui.mode !== 'normal') return
  ui.setPane('workspaces')
  cmd.add(false)
}
const isOpen = (id: number) => id === ws.openId && !isGlobalView(ui.view)
const isEditing = (id: number) => ui.edit?.pane === 'workspaces' && ui.edit.id === id
</script>

<template>
  <nav class="pane" aria-label="Workspaces">
    <div class="head">
      <h2 class="caption">Workspaces</h2>
      <button type="button" aria-label="Add workspace" @click="addWorkspace"><Icon name="plus" :size="16" /></button>
    </div>
    <FilterInput v-if="showFilter" pane="workspaces" class="ws-filter" />
    <ul
      id="pane-workspaces"
      class="tree"
      role="tree"
      tabindex="0"
      data-pane="workspaces"
      aria-label="Workspace tree"
      :aria-activedescendant="ws.cursorId !== null ? rowId(ws.cursorId) : undefined"
      @focus="ui.setPane('workspaces')"
    >
      <template v-for="{ item, depth, hasChildren, collapsed, heading, caption } in rows" :key="item.id">
        <li v-if="caption" class="other" role="presentation">Other</li>
        <li
          :id="rowId(item.id)"
          role="treeitem"
          class="row"
          :class="{ 'row--heading': heading, 'row--open': isOpen(item.id), 'row--cursor': item.id === ws.cursorId && focused }"
          :style="{ paddingLeft: `${12 + Math.max(0, depth - 1) * 16}px` }"
          :aria-level="depth + 1"
          :aria-selected="item.id === ws.cursorId"
          :aria-expanded="hasChildren ? !collapsed : undefined"
          @click="select(item.id)"
          @dblclick.prevent="rename(item.id)"
        >
          <Icon v-if="!heading" :name="item.icon ?? 'folder'" />
          <InlineEditor v-if="isEditing(item.id)" field="label" />
          <span v-else class="label"><HighlightText :text="item.label" :query="ui.searchPane === 'workspaces' ? query : ''" /></span>
          <button
            v-if="hasChildren"
            type="button"
            class="fold"
            tabindex="-1"
            :aria-label="collapsed ? `Expand ${item.label}` : `Collapse ${item.label}`"
            @click.stop="fold(item.id)"
            @dblclick.stop
          >
            <Icon name="chevron" :size="14" :class="{ closed: collapsed }" />
          </button>
          <span v-if="item.id !== DRAFT_ID && (!heading || overview.openByWorkspace.get(item.id))" class="count">
            {{ overview.openByWorkspace.get(item.id) ?? 0 }}<span class="sr-only"> open</span>
          </span>
        </li>
      </template>
    </ul>
    <p v-if="ws.loaded && !ws.items.length && !ws.draft" class="empty">No workspaces yet.<br />Press <kbd>a</kbd> to add one.</p>
    <p v-else-if="ws.loaded && query && !ws.rows.length" class="empty">No matches.</p>
    <p v-else-if="!ws.loaded" class="empty">{{ ui.connected === false ? 'Backend offline.' : 'Loading…' }}</p>
  </nav>
</template>

<style scoped>
.pane {
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.head {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-left: 12px;
}
.head button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  margin: -6px 0;
  background: none;
  border: none;
  color: var(--accent);
}
.ws-filter {
  flex: none;
  width: 100%;
  margin-bottom: 6px;
}
.tree {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 2px;
}
.row {
  flex: none;
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  padding-right: 12px;
  border: 1px solid transparent;
  border-radius: 8px;
  cursor: pointer;
  user-select: none;
}
.row:hover {
  background: var(--hover);
}
.row--heading,
.other {
  color: var(--muted);
  font-size: 12px;
}
.row--heading {
  min-height: 32px;
}
.other {
  padding: 8px 12px 0;
  line-height: 24px;
}
.row--open {
  background: var(--cursor);
  color: var(--accent);
  font-weight: 600;
}
.row--cursor {
  border-color: var(--accent);
}
.label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.count {
  color: var(--muted);
  font-weight: 400;
}
.fold {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  background: none;
  border: none;
  color: var(--muted);
}
.fold:hover {
  color: var(--accent);
}
.closed {
  transform: rotate(-90deg);
}
</style>
