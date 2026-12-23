// All user actions, shared by the keymap and by mouse/button handlers.
import { nextTick } from 'vue'
import { api, ApiError, API_HOST } from '../api/client'
import type { SortKey, Todo, TodoPatch, WorkspaceIcon } from '../api/types'
import { formatDue, formatEffort, parseDue, parseEffort, parseRecurrence } from '../utils/date'
import type { QuickAdd } from '../utils/quickAdd'
import { dedentTarget, descendantIds, indentTarget, shiftTarget, type FlatRow, type TreeItem } from '../utils/tree'
import { isGlobalView, type View } from '../utils/view'
import { useOverviewStore } from '../stores/overview'
import { useTodosStore } from '../stores/todos'
import { DRAFT_ID, useUiStore, type EditField, type Pane } from '../stores/ui'
import { useWorkspacesStore, type Draft } from '../stores/workspaces'

let cursorBeforeDraft: number | null = null
/** Mutations run one after another so rapid key repeats (J J, + +) see fresh state. */
let chain: Promise<unknown> = Promise.resolve()
function serial<T>(fn: () => Promise<T>): Promise<T> {
  const next = chain.then(fn, fn)
  chain = next.catch(() => undefined)
  return next
}

export function useCommands() {
  const ui = useUiStore()
  const ws = useWorkspacesStore()
  const todos = useTodosStore()
  const overview = useOverviewStore()

  // ---------- plumbing ----------

  function handleError(e: unknown) {
    if (e instanceof ApiError) {
      if (e.unreachable) {
        ui.connected = false
        ui.toast('error', '✗ API unreachable', `${API_HOST} · changes not saved`)
        return
      }
      ui.connected = true
      ui.toast('error', `✗ ${e.message}`, e.code)
      return
    }
    console.error(e)
    ui.toast('error', `✗ ${e instanceof Error ? e.message : String(e)}`)
  }

  /** Run an API action; never throws. Returns undefined on failure. */
  async function run<T>(fn: () => Promise<T>, opts: { resync?: boolean; quiet?: boolean } = {}): Promise<T | undefined> {
    try {
      const r = await fn()
      ui.connected = true
      return r
    } catch (e) {
      if (!(opts.quiet && e instanceof ApiError && e.unreachable)) handleError(e)
      else ui.connected = false
      if (opts.resync && !(e instanceof ApiError && e.unreachable)) void refreshAll({ quiet: true })
      return undefined
    }
  }

  async function refreshAll(opts: { quiet?: boolean } = {}) {
    const list = await run(() => ws.fetch(), opts)
    if (!list) return
    if (ws.openId === null && list.length) {
      const first = [...list].filter((w) => w.parent_id === null).sort((a, b) => a.position - b.position)[0] ?? list[0]!
      ws.openId = first.id
      ws.setCursor(first.id)
    }
    await run(() => todos.fetch(ws.openId), opts)
    await run(() => overview.refresh(), opts)
  }

  /** After a todo changed: counts, today's completions and reports follow. */
  function changed() {
    void run(() => overview.refresh(), { quiet: true })
  }

  function focusPane(p: Pane = ui.pane) {
    ui.setPane(p)
    void nextTick(() => (document.getElementById(`pane-${p}`) ?? document.querySelector('main'))?.focus({ preventScroll: true }))
  }

  function paneRows(): FlatRow<TreeItem>[] {
    return ui.pane === 'todos' ? todos.rows : ws.rows
  }
  function currentRow(): FlatRow<TreeItem> | undefined {
    const rows = paneRows()
    const id = ui.pane === 'todos' ? todos.cursorId : ws.cursorId
    return rows.find((r) => r.item.id === id)
  }
  function setCursor(id: number | null) {
    if (ui.pane === 'todos') todos.setCursor(id)
    else ws.setCursor(id)
  }
  function setCollapsed(id: number, v: boolean) {
    if (ui.pane === 'todos') todos.setCollapsed(id, v)
    else ws.setCollapsed(id, v)
  }

  // ---------- navigation ----------

  function moveCursor(delta: number) {
    if (ui.pane === 'todos') todos.moveCursor(delta)
    else ws.moveCursor(delta)
  }
  function top() {
    const r = paneRows()
    if (r.length) setCursor(r[0]!.item.id)
  }
  function bottom() {
    const r = paneRows()
    if (r.length) setCursor(r[r.length - 1]!.item.id)
  }

  function collapse() {
    const row = currentRow()
    if (!row) return
    if (row.hasChildren && !row.collapsed) setCollapsed(row.item.id, true)
    else if (row.item.parent_id !== null && paneRows().some((r) => r.item.id === row.item.parent_id)) setCursor(row.item.parent_id)
  }
  function expand() {
    const row = currentRow()
    if (row?.hasChildren && row.collapsed) setCollapsed(row.item.id, false)
  }
  function toggleFold(id?: number) {
    if (id !== undefined) setCursor(id)
    const row = currentRow()
    if (row?.hasChildren) setCollapsed(row.item.id, !row.collapsed)
  }

  function switchPane() {
    focusPane(ui.pane === 'todos' ? 'workspaces' : 'todos')
  }

  /** Switch view, cancelling an open edit: its editor leaves the screen with the old view. */
  function showView(v: View) {
    if (ui.edit?.busy) {
      ui.setView(ui.view) // a save is in flight: stay, and undo a changed URL
      return
    }
    if (ui.mode === 'insert') cancelEdit()
    ui.mode = 'normal'
    ui.setView(v)
    todos.syncCursor()
    focusPane('todos')
  }

  async function openWorkspace(id: number | null = ws.cursorId, focusTodos = false) {
    if (id === null) return
    ws.openId = id
    ui.quickAddTo = null // quick add follows the open workspace
    ws.setCursor(id)
    if (isGlobalView(ui.view)) ui.setView('list')
    if (focusTodos) focusPane('todos')
    await run(() => todos.fetch(id))
  }

  /** Show a todo of any workspace in the list. */
  async function openTodo(t: Todo) {
    showView('list')
    await openWorkspace(t.workspace_id)
    todos.filter = ''
    todos.reveal(t.id)
    if (!ui.narrow) ui.setDetails(true)
    focusPane('todos')
  }

  // ---------- editing ----------

  function lastVisibleDescendant(rows: FlatRow<TreeItem>[], idx: number): number {
    const depth = rows[idx]!.depth
    let j = idx
    while (j + 1 < rows.length && rows[j + 1]!.depth > depth) j++
    return rows[j]!.item.id
  }

  function add(child: boolean) {
    if (ui.pane === 'todos' && todos.workspaceId === null) {
      ui.toast('info', 'Open a workspace first', 'select one on the left and press l / enter')
      return
    }
    const store = ui.pane === 'todos' ? todos : ws
    store.filter = ''
    const rows = paneRows()
    const row = currentRow()
    let draft: Draft
    if (child) {
      if (!row) return add(false)
      setCollapsed(row.item.id, false)
      const fresh = paneRows()
      const idx = fresh.findIndex((r) => r.item.id === row.item.id)
      draft = { parent_id: row.item.id, afterId: lastVisibleDescendant(fresh, idx), depth: row.depth + 1, position: null }
    } else if (row) {
      const idx = rows.indexOf(row)
      draft = { parent_id: row.item.parent_id, afterId: lastVisibleDescendant(rows, idx), depth: row.depth, position: row.item.position + 1 }
    } else {
      const last = rows[rows.length - 1]
      draft = { parent_id: null, afterId: last ? last.item.id : null, depth: 0, position: null }
    }
    cursorBeforeDraft = store.cursorId
    store.draft = draft
    store.setCursor(DRAFT_ID)
    ui.edit = { pane: ui.pane, id: DRAFT_ID, field: 'label', value: '', busy: false }
    ui.mode = 'insert'
  }

  function toggleQuickAdd(open: boolean) {
    if (open && (ui.overlayOpen || ui.mode === 'insert')) return
    ui.mode = 'normal'
    ui.quickAddOpen = open
    if (!open) focusPane()
  }

  /** Save quick-add text to a workspace. Returns whether it was saved. */
  async function createTodo(workspaceId: number, fields: QuickAdd, parentId: number | null = null): Promise<boolean> {
    const created = await run(() => api.createTodo({ workspace_id: workspaceId, parent_id: parentId, ...fields }))
    if (!created) return false
    if (workspaceId === todos.workspaceId) {
      await run(() => todos.fetch())
      if (parentId === null) todos.reveal(created.id)
    }
    changed()
    return true
  }

  function startEdit(field: EditField, id?: number) {
    if (id !== undefined) setCursor(id)
    if (ui.pane === 'workspaces') {
      if (field !== 'label') return
      const w = ws.current
      if (!w) return
      ui.edit = { pane: 'workspaces', id: w.id, field, value: w.label, busy: false }
    } else {
      const t = todos.current
      if (!t) return
      const value =
        field === 'label' ? t.label : field === 'due' ? (t.due ?? '') : field === 'effort' ? formatEffort(t.effort) : (t.recurrence ?? '')
      ui.edit = { pane: 'todos', id: t.id, field, value, busy: false }
    }
    ui.mode = 'insert'
  }

  function endEdit() {
    const e = ui.edit
    ui.edit = null
    ui.mode = 'normal'
    if (e?.id === DRAFT_ID) {
      const store = e.pane === 'todos' ? todos : ws
      store.draft = null
      return store
    }
    return null
  }

  function cancelEdit() {
    const store = endEdit()
    if (store) store.setCursor(cursorBeforeDraft)
    focusPane()
  }

  async function commitEdit() {
    const e = ui.edit
    if (!e || e.busy) return
    const raw = e.value

    // validate
    let patch: Partial<Todo> = {}
    if (e.field === 'label') {
      const label = raw.trim()
      if (!label) {
        if (e.id === DRAFT_ID) return cancelEdit()
        ui.toast('error', '✗ label cannot be empty')
        return
      }
      patch = { label }
    } else {
      const parsed = e.field === 'due' ? parseDue(raw) : e.field === 'effort' ? parseEffort(raw) : parseRecurrence(raw)
      if (!parsed.ok) {
        ui.toast('error', `✗ ${parsed.error}`)
        return
      }
      patch = { [e.field]: parsed.value }
    }

    e.busy = true
    let ok: unknown
    if (e.pane === 'todos') {
      ok = await run(async () => {
        if (e.id === DRAFT_ID) {
          const d = todos.draft!
          const created = await api.createTodo({ workspace_id: todos.workspaceId!, label: patch.label!, parent_id: d.parent_id })
          if (d.position !== null && created.position !== d.position) {
            await api.moveTodo(created.id, { parent_id: d.parent_id, position: d.position })
          }
          try {
            await todos.fetch()
          } finally {
            endEdit()
            if (!todos.items.some((t) => t.id === created.id)) todos.upsert(created)
            todos.reveal(created.id)
          }
          changed()
          return created
        }
        const updated = await api.updateTodo(e.id, patch)
        todos.upsert(updated)
        changed()
        endEdit()
        return updated
      })
    } else {
      ok = await run(async () => {
        if (e.id === DRAFT_ID) {
          const d = ws.draft!
          const created = await api.createWorkspace({ label: patch.label!, parent_id: d.parent_id })
          if (d.position !== null && created.position !== d.position) {
            await api.moveWorkspace(created.id, { parent_id: d.parent_id, position: d.position })
          }
          try {
            await ws.fetch()
          } finally {
            endEdit()
            if (!ws.items.some((w) => w.id === created.id)) ws.upsert(created)
            ws.setCursor(created.id)
          }
          if (ws.openId === null) await openWorkspace(created.id)
          return created
        }
        const updated = await api.updateWorkspace(e.id, { label: patch.label! })
        ws.upsert(updated)
        endEdit()
        return updated
      })
    }
    if (ok === undefined) {
      // keep the editor open so the text is not lost
      if (ui.edit === e) e.busy = false
      return
    }
    focusPane()
  }

  // ---------- item actions ----------

  function remove() {
    if (ui.pane === 'todos') {
      const t = todos.current
      if (!t) return
      const desc = descendantIds(todos.items, t.id)
      const n = desc.length
      ui.confirm = {
        title: `Delete "${t.label}"${n ? ` and ${n} subtask${n === 1 ? '' : 's'}` : ''}?`,
        onYes: async () => {
          await api.deleteTodo(t.id)
          todos.remove([t.id, ...desc])
          changed()
        },
      }
    } else {
      const w = ws.current
      if (!w) return
      const desc = descendantIds(ws.items, w.id)
      const n = desc.length
      ui.confirm = {
        title: `Delete workspace "${w.label}"${n ? ` and ${n} sub-workspace${n === 1 ? '' : 's'}` : ''}?`,
        detail: 'All of its todos are deleted too.',
        onYes: async () => {
          await api.deleteWorkspace(w.id)
          const gone = [w.id, ...desc]
          ws.remove(gone)
          changed()
          if (ws.openId !== null && gone.includes(ws.openId)) {
            ws.openId = null
            await todos.fetch(null)
          }
        },
      }
    }
  }

  async function confirmYes() {
    const c = ui.confirm
    if (!c) return
    ui.confirm = null
    await run(async () => c.onYes(), { resync: true })
    focusPane()
  }
  function confirmNo() {
    ui.confirm = null
    focusPane()
  }

  function sayNextDue(t: Todo) {
    ui.toast('success', `✓ ${t.label} done for today`, `next ${formatDue(t.due)}`)
  }

  async function toggleDone(id?: number) {
    if (ui.pane !== 'todos' && id === undefined) return
    if (id !== undefined) ui.setPane('todos')
    const target = id ?? todos.cursorId
    if (target === null) return
    await serial(async () => {
      const t = todos.items.find((x) => x.id === target)
      const today = t && overview.doneToday(t)
      if (today) return undo(today.id)
      const res = await run(() => todos.toggle(target))
      if (!res) return
      if (res.before.recurrence && !res.before.done && !res.after.done) await repeated(res.after)
      else changed()
    })
  }

  /** After a recurring completion. Waits for the refresh, so that the next click undoes instead of completing again. */
  async function repeated(t: Todo) {
    sayNextDue(t)
    await run(() => overview.refresh(), { quiet: true })
  }

  /** Complete a todo that may belong to another workspace (summary, search). */
  async function complete(t: Todo) {
    if (t.workspace_id === todos.workspaceId) return toggleDone(t.id)
    await serial(async () => {
      const today = overview.doneToday(overview.open.find((x) => x.id === t.id) ?? t)
      if (today) return undo(today.id)
      const after = await run(() => api.toggleTodo(t.id))
      if (!after) return
      if (!after.done) return repeated(after)
      ui.toast('success', `✓ ${after.label}`)
      changed()
    })
  }

  /** Undo a completion. Without an id: the latest one of today. */
  async function reopen(eventId: number | undefined = overview.completedToday[0]?.id) {
    if (eventId === undefined) {
      ui.toast('info', 'Nothing finished today')
      return
    }
    await serial(() => undo(eventId))
  }

  async function undo(eventId: number) {
    const t = await run(() => api.reopen(eventId))
    if (!t) return
    ui.toast('info', `↺ ${t.label} reopened`, t.due ? `due ${formatDue(t.due)}` : undefined)
    if (t.workspace_id === todos.workspaceId) await run(() => todos.fetch())
    await run(() => overview.refresh(), { quiet: true })
  }

  async function updateTodo(id: number, fields: TodoPatch): Promise<boolean> {
    if (!Object.keys(fields).length) return true
    const ok = await serial(() => run(() => todos.patch(id, fields).then(() => true)))
    if (ok) changed()
    return !!ok
  }

  function toggleImportant(id: number | null = todos.cursorId) {
    const t = todos.items.find((x) => x.id === id)
    if (t) void updateTodo(t.id, { important: !t.important })
  }

  async function urgency(delta: number) {
    if (ui.pane !== 'todos') return
    const id = todos.cursorId
    await serial(async () => {
      const t = todos.items.find((x) => x.id === id)
      if (!t) return
      const next = Math.min(4, Math.max(1, t.urgency + delta))
      if (next !== t.urgency) await run(() => todos.patch(t.id, { urgency: next }))
    })
    changed()
  }

  async function setIcon(id: number, icon: WorkspaceIcon) {
    const w = await run(() => api.updateWorkspace(id, { icon }))
    if (w) ws.upsert(w)
  }

  async function move(kind: 'shift-down' | 'shift-up' | 'indent' | 'dedent') {
    const isTodos = ui.pane === 'todos'
    const id = isTodos ? todos.cursorId : ws.cursorId
    await serial(() => doMove(kind, isTodos, id))
  }

  async function doMove(kind: 'shift-down' | 'shift-up' | 'indent' | 'dedent', isTodos: boolean, id: number | null) {
    const item: TreeItem | undefined = isTodos ? todos.items.find((t) => t.id === id) : ws.items.find((w) => w.id === id)
    if (!item) return
    if (isTodos && (kind === 'shift-down' || kind === 'shift-up') && todos.sort !== 'position') {
      ui.toast('info', 'Reordering needs sort: position', 'press s to cycle sort')
      return
    }
    const items: TreeItem[] = isTodos ? todos.movableItems(item.id) : ws.items
    const target =
      kind === 'indent'
        ? indentTarget(items, item)
        : kind === 'dedent'
          ? dedentTarget(items, item)
          : shiftTarget(items, item, kind === 'shift-down' ? 1 : -1)
    if (!target) return
    if (kind === 'indent') {
      if (isTodos) todos.setCollapsed(target.parent_id!, false)
      else ws.setCollapsed(target.parent_id!, false)
    }
    await run(
      async () => {
        if (isTodos) {
          await api.moveTodo(item.id, target)
          await todos.fetch()
        } else {
          await api.moveWorkspace(item.id, target)
          await ws.fetch()
        }
      },
      { resync: true },
    )
  }

  // ---------- search / sort / overlays ----------

  function startSearch() {
    ui.searchPane = ui.pane
    ui.mode = 'search'
    void nextTick(() => document.getElementById(`filter-${ui.searchPane}`)?.focus())
  }
  function keepSearch() {
    ui.mode = 'normal'
    focusPane(ui.searchPane)
  }
  function clearSearch() {
    if (ui.searchPane === 'todos') todos.filter = ''
    else ws.filter = ''
    ui.mode = 'normal'
    focusPane(ui.searchPane)
  }

  async function setSort(key: SortKey) {
    todos.sort = key
    focusPane('todos')
    if (todos.workspaceId !== null) await run(() => todos.fetch())
  }
  async function cycleSort() {
    todos.cycleSort()
    if (todos.workspaceId !== null) await run(() => todos.fetch())
  }

  function openQuickSearch() {
    if (ui.overlayOpen || ui.mode === 'insert') return
    ui.mode = 'normal'
    ui.quickSearchOpen = true
  }
  function closeQuickSearch() {
    ui.quickSearchOpen = false
    focusPane()
  }

  function toggleHelp(open = !ui.helpOpen) {
    ui.helpOpen = open
    if (!open) focusPane()
  }

  return {
    refreshAll,
    focusPane,
    moveCursor,
    top,
    bottom,
    collapse,
    expand,
    toggleFold,
    switchPane,
    showView,
    openWorkspace,
    add,
    openTodo,
    toggleQuickAdd,
    createTodo,
    complete,
    reopen,
    updateTodo,
    toggleImportant,
    setIcon,
    setSort,
    startEdit,
    cancelEdit,
    commitEdit,
    remove,
    confirmYes,
    confirmNo,
    toggleDone,
    urgency,
    move,
    startSearch,
    keepSearch,
    clearSearch,
    cycleSort,
    openQuickSearch,
    closeQuickSearch,
    toggleHelp,
  }
}

export type Commands = ReturnType<typeof useCommands>
