import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { api } from '../api/client'
import type { SortKey, Todo, TodoPatch } from '../api/types'
import { SORT_KEYS } from '../api/types'
import { load, save } from '../utils/storage'
import { localMidnight } from '../utils/date'
import { byDue, DUE_GROUPS, dueGroup, QUADRANTS, quadrantOf, type DueGroup } from '../utils/plan'
import { descendantIds, filterWithAncestors, flattenTree, todoComparator, type FlatRow } from '../utils/tree'
import { DRAFT_ID, useUiStore } from './ui'
import type { Draft } from './workspaces'

const K_SORT = 'todo.sort'
const K_COLLAPSED = 'todo.collapsed'

export interface TodoGroup {
  id: DueGroup
  title: string
  color: string
  closed: boolean
  /** open todos in the group, subtasks included */
  count: number
  rows: FlatRow<Todo>[]
}

export const useTodosStore = defineStore('todos', () => {
  const ui = useUiStore()
  const workspaceId = ref<number | null>(null)
  const items = ref<Todo[]>([])
  const loading = ref(false)
  const loaded = ref(false)
  const cursorId = ref<number | null>(null)
  const collapsed = ref<Set<number>>(new Set(load<number[]>(K_COLLAPSED, [])))
  const sort = ref<SortKey>(SORT_KEYS.includes(load<SortKey>(K_SORT, 'position')) ? load<SortKey>(K_SORT, 'position') : 'position')
  const filter = ref('')
  const draft = ref<Draft | null>(null)
  const closedGroups = ref<Set<string>>(new Set())
  let lastIndex = 0
  let fetchSeq = 0

  watch(sort, (v) => save(K_SORT, v))
  watch(collapsed, (v) => save(K_COLLAPSED, [...v]))

  const query = computed(() => filter.value.trim().toLowerCase())
  const matchCount = computed(() => (query.value ? items.value.filter((t) => t.label.toLowerCase().includes(query.value)).length : items.value.length))

  const open = computed(() => items.value.filter((t) => !t.done))
  const openMatches = computed(() => open.value.filter((t) => t.label.toLowerCase().includes(query.value)))

  /** The list view: whole trees, grouped by the due date of their top-level todo. */
  const groups = computed<TodoGroup[]>(() => {
    const q = query.value
    const visible = q ? filterWithAncestors(items.value, (t) => t.label.toLowerCase().includes(q)) : items.value
    const flat = flattenTree(visible, collapsed.value, todoComparator<Todo>(sort.value), !!q)
    const out: TodoGroup[] = DUE_GROUPS.map((g) => ({ ...g, closed: !q && closedGroups.value.has(g.id), count: 0, rows: [] }))
    let group: TodoGroup | null = null
    for (const row of flat) {
      if (row.depth === 0) {
        const tree = [row.item.id, ...descendantIds(items.value, row.item.id)]
        const left = open.value.filter((t) => tree.includes(t.id)).length
        // Finished trees are under "Completed today".
        group = left ? out.find((g) => g.id === dueGroup(row.item.due, ui.today))! : null
        if (group) group.count += left
      }
      group?.rows.push(row)
    }
    const d = draft.value
    if (d && workspaceId.value !== null) {
      const now = new Date().toISOString()
      const fake: Todo = {
        id: DRAFT_ID,
        workspace_id: workspaceId.value,
        parent_id: d.parent_id,
        label: '',
        done: false,
        due: null,
        urgency: 1,
        important: false,
        effort: null,
        recurrence: null,
        notes: '',
        completed_at: null,
        position: 0,
        created_at: now,
        updated_at: now,
      }
      const at = out.find((g) => g.rows.some((r) => r.item.id === d.afterId)) ?? out.find((g) => g.id === 'later')!
      at.closed = false
      at.rows.splice(at.rows.findIndex((r) => r.item.id === d.afterId) + 1, 0, { item: fake, depth: d.depth, hasChildren: false, collapsed: false })
    }
    return out.filter((g) => g.rows.length)
  })
  const rows = computed<FlatRow<Todo>[]>(() => groups.value.flatMap((g) => (g.closed ? [] : g.rows)))

  const board = computed(() =>
    DUE_GROUPS.map((g) => ({ ...g, todos: openMatches.value.filter((t) => dueGroup(t.due, ui.today) === g.id).sort(byDue) })),
  )
  const matrix = computed(() => QUADRANTS.map((q) => ({ ...q, todos: open.value.filter((t) => quadrantOf(t, ui.today) === q.id).sort(byDue) })))

  /** Ids the cursor walks through in the current view. */
  const cursorIds = computed<number[]>(() => {
    if (ui.view === 'board') return board.value.flatMap((c) => c.todos.map((t) => t.id))
    if (ui.view === 'matrix') return matrix.value.flatMap((c) => c.todos.map((t) => t.id))
    return rows.value.map((r) => r.item.id)
  })

  const cursorIndex = computed(() => cursorIds.value.indexOf(cursorId.value ?? 0))
  const current = computed(() => items.value.find((t) => t.id === cursorId.value) ?? null)
  const doneCount = computed(() => items.value.filter((t) => t.done).length)

  function setCursor(id: number | null) {
    cursorId.value = id
    const idx = cursorIds.value.indexOf(id ?? 0)
    if (idx >= 0) lastIndex = idx
  }

  function syncCursor() {
    const ids = cursorIds.value
    const idx = ids.indexOf(cursorId.value ?? 0)
    if (idx >= 0) lastIndex = idx
    else cursorId.value = ids[Math.min(lastIndex, ids.length - 1)] ?? null
  }
  watch(cursorIds, syncCursor)

  function moveCursor(delta: number) {
    const ids = cursorIds.value
    if (ids.length) setCursor(ids[Math.min(ids.length - 1, Math.max(0, cursorIndex.value + delta))]!)
  }

  function toggleGroup(id: string) {
    const s = new Set(closedGroups.value)
    if (!s.delete(id)) s.add(id)
    closedGroups.value = s
  }

  /** Make `id` visible in the list: unfold its ancestors and open its group. */
  function reveal(id: number) {
    let t = items.value.find((x) => x.id === id)
    while (t?.parent_id) {
      setCollapsed(t.parent_id, false)
      t = items.value.find((x) => x.id === t!.parent_id)
    }
    if (t && closedGroups.value.has(dueGroup(t.due, ui.today))) toggleGroup(dueGroup(t.due, ui.today))
    setCursor(id)
  }

  /** `items` without the top-level todos of other groups, so moves only consider neighbours on screen. */
  function movableItems(id: number): Todo[] {
    const roots = new Set(groups.value.find((g) => g.rows.some((r) => r.item.id === id))?.rows.map((r) => r.item.id))
    return items.value.filter((t) => t.parent_id !== null || roots.has(t.id))
  }

  /** Load todos for a workspace; the cursor stays on the same id when it still exists. */
  async function fetch(wsId: number | null = workspaceId.value) {
    const switching = wsId !== workspaceId.value
    workspaceId.value = wsId
    if (switching) {
      items.value = []
      loaded.value = false
      cursorId.value = null
      lastIndex = 0
      draft.value = null
      filter.value = ''
    }
    if (wsId === null) {
      items.value = []
      loaded.value = true
      return
    }
    const seq = ++fetchSeq
    loading.value = true
    try {
      const list = await api.listTodos(wsId, { sort: sort.value, done_since: localMidnight(ui.today) })
      if (seq !== fetchSeq) return // a newer request superseded this one
      items.value = list
      loaded.value = true
      syncCursor()
    } finally {
      if (seq === fetchSeq) loading.value = false
    }
  }

  function setCollapsed(id: number, value: boolean) {
    const s = new Set(collapsed.value)
    if (value) s.add(id)
    else s.delete(id)
    collapsed.value = s
  }

  function upsert(t: Todo) {
    if (t.workspace_id !== workspaceId.value) return
    const i = items.value.findIndex((x) => x.id === t.id)
    if (i >= 0) items.value.splice(i, 1, t)
    else items.value.push(t)
  }

  function remove(ids: number[]) {
    const s = new Set(ids)
    items.value = items.value.filter((t) => !s.has(t.id))
  }

  /**
   * Optimistic toggle. Non-recurring todos flip immediately and roll back on failure;
   * recurring ones wait for the server (it advances `due` instead of completing).
   */
  async function toggle(id: number): Promise<{ before: Todo; after: Todo }> {
    const before = items.value.find((t) => t.id === id)
    if (!before) throw new Error(`todo ${id} not loaded`)
    const optimistic = before.done || !before.recurrence
    if (optimistic) upsert({ ...before, done: !before.done, completed_at: before.done ? null : new Date().toISOString() })
    try {
      const after = await api.toggleTodo(id)
      upsert(after)
      return { before, after }
    } catch (e) {
      if (optimistic) {
        const cur = items.value.find((t) => t.id === id)
        if (cur) upsert({ ...cur, done: before.done, completed_at: before.completed_at })
      }
      throw e
    }
  }

  /** Optimistic change with rollback of the changed fields. */
  async function patch(id: number, fields: TodoPatch) {
    const before = items.value.find((t) => t.id === id)
    if (!before) return
    upsert({ ...before, ...fields })
    try {
      upsert(await api.updateTodo(id, fields))
    } catch (e) {
      const cur = items.value.find((t) => t.id === id)
      if (cur) upsert({ ...cur, ...Object.fromEntries(Object.keys(fields).map((k) => [k, before[k as keyof Todo]])) })
      throw e
    }
  }

  function cycleSort() {
    const i = SORT_KEYS.indexOf(sort.value)
    sort.value = SORT_KEYS[(i + 1) % SORT_KEYS.length]!
  }

  return {
    workspaceId,
    items,
    loading,
    loaded,
    cursorId,
    collapsed,
    sort,
    filter,
    draft,
    matchCount,
    open,
    groups,
    rows,
    board,
    matrix,
    cursorIndex,
    current,
    doneCount,
    setCursor,
    syncCursor,
    moveCursor,
    fetch,
    setCollapsed,
    upsert,
    remove,
    toggle,
    patch,
    toggleGroup,
    reveal,
    movableItems,
    cycleSort,
  }
})
