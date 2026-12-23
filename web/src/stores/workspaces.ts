import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { api } from '../api/client'
import type { Workspace } from '../api/types'
import { load, save } from '../utils/storage'
import { filterWithAncestors, flattenTree, pathOf, type FlatRow } from '../utils/tree'
import { DRAFT_ID, useUiStore } from './ui'

export interface Draft {
  parent_id: number | null
  /** row id after which the draft is shown (null = top of list) */
  afterId: number | null
  depth: number
  /** desired sibling position after creation (null = append) */
  position: number | null
}

const K_OPEN = 'todo.ws.open'
const K_COLLAPSED = 'todo.ws.collapsed'

export const useWorkspacesStore = defineStore('workspaces', () => {
  const items = ref<Workspace[]>([])
  const loaded = ref(false)
  const cursorId = ref<number | null>(null)
  const openId = ref<number | null>(load<number | null>(K_OPEN, null))
  const collapsed = ref<Set<number>>(new Set(load<number[]>(K_COLLAPSED, [])))
  const filter = ref('')
  const draft = ref<Draft | null>(null)
  let lastIndex = 0

  watch(openId, (v) => save(K_OPEN, v))
  watch(collapsed, (v) => save(K_COLLAPSED, [...v]))

  const matches = computed(() => {
    const q = filter.value.trim().toLowerCase()
    return q ? items.value.filter((w) => w.label.toLowerCase().includes(q)) : items.value
  })

  const rows = computed<FlatRow<Workspace>[]>(() => {
    const q = filter.value.trim()
    const visible = q ? filterWithAncestors(items.value, (w) => w.label.toLowerCase().includes(q.toLowerCase())) : items.value
    const out = flattenTree(visible, collapsed.value, undefined, !!q)
    const d = draft.value
    if (d) {
      const fake: Workspace = { id: DRAFT_ID, label: '', parent_id: d.parent_id, icon: null, position: 0, created_at: '' }
      const at = d.afterId === null ? 0 : out.findIndex((r) => r.item.id === d.afterId) + 1
      out.splice(at, 0, { item: fake, depth: d.depth, hasChildren: false, collapsed: false })
    }
    return out
  })

  const cursorIndex = computed(() => rows.value.findIndex((r) => r.item.id === cursorId.value))
  const current = computed(() => items.value.find((w) => w.id === cursorId.value) ?? null)
  const opened = computed(() => items.value.find((w) => w.id === openId.value) ?? null)
  const ui = useUiStore()
  const quickAddTarget = computed(() => items.value.find((w) => w.id === ui.quickAddTo) ?? opened.value)
  const openPath = computed(() => pathOf(items.value, openId.value))

  function setCursor(id: number | null) {
    cursorId.value = id
    const idx = rows.value.findIndex((r) => r.item.id === id)
    if (idx >= 0) lastIndex = idx
  }

  /** Keep the cursor on a visible row (same id if possible, else nearest index). */
  function syncCursor() {
    const r = rows.value
    if (!r.length) {
      cursorId.value = null
      return
    }
    const idx = r.findIndex((x) => x.item.id === cursorId.value)
    if (idx >= 0) {
      lastIndex = idx
      return
    }
    cursorId.value = r[Math.min(lastIndex, r.length - 1)]!.item.id
  }
  watch(rows, syncCursor)

  function moveCursor(delta: number) {
    const r = rows.value
    if (!r.length) return
    const idx = Math.max(0, cursorIndex.value)
    setCursor(r[Math.min(r.length - 1, Math.max(0, idx + delta))]!.item.id)
  }

  async function fetch() {
    const list = await api.listWorkspaces()
    items.value = list
    loaded.value = true
    // forget state for ids that no longer exist
    const ids = new Set(list.map((w) => w.id))
    if (openId.value !== null && !ids.has(openId.value)) openId.value = null
    if ([...collapsed.value].some((id) => !ids.has(id))) collapsed.value = new Set([...collapsed.value].filter((id) => ids.has(id)))
    if (cursorId.value === null && openId.value !== null) cursorId.value = openId.value
    syncCursor()
    return list
  }

  function setCollapsed(id: number, value: boolean) {
    const s = new Set(collapsed.value)
    if (value) s.add(id)
    else s.delete(id)
    collapsed.value = s
  }

  function upsert(w: Workspace) {
    const i = items.value.findIndex((x) => x.id === w.id)
    if (i >= 0) items.value.splice(i, 1, w)
    else items.value.push(w)
  }

  function remove(ids: number[]) {
    const s = new Set(ids)
    items.value = items.value.filter((w) => !s.has(w.id))
  }

  return {
    items,
    loaded,
    cursorId,
    openId,
    collapsed,
    filter,
    draft,
    matches,
    rows,
    cursorIndex,
    current,
    opened,
    quickAddTarget,
    openPath,
    setCursor,
    syncCursor,
    moveCursor,
    fetch,
    setCollapsed,
    upsert,
    remove,
  }
})
