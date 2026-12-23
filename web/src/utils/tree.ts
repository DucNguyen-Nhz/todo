// Generic helpers for building a tree out of a flat, parent_id-linked list.

export interface TreeItem {
  id: number
  parent_id: number | null
  position: number
}

export interface FlatRow<T extends TreeItem> {
  item: T
  depth: number
  hasChildren: boolean
  collapsed: boolean
}

export type Compare<T> = (a: T, b: T) => number

export const byPosition: Compare<TreeItem> = (a, b) => a.position - b.position || a.id - b.id

/**
 * Group items by parent. Items whose parent is not in the list are treated as roots
 * (key `null`) so a partial list never loses rows. Siblings are sorted with `compare`.
 */
export function childrenMap<T extends TreeItem>(items: readonly T[], compare: Compare<T> = byPosition): Map<number | null, T[]> {
  const ids = new Set(items.map((i) => i.id))
  const map = new Map<number | null, T[]>()
  for (const it of items) {
    const key = it.parent_id !== null && ids.has(it.parent_id) ? it.parent_id : null
    let arr = map.get(key)
    if (!arr) map.set(key, (arr = []))
    arr.push(it)
  }
  for (const arr of map.values()) arr.sort(compare)
  return map
}

/**
 * Depth-first flattening into visible rows. Children of ids in `collapsed` are hidden
 * unless `expandAll` is set (used while filtering so matches stay visible).
 */
export function flattenTree<T extends TreeItem>(
  items: readonly T[],
  collapsed: ReadonlySet<number> = new Set(),
  compare: Compare<T> = byPosition,
  expandAll = false,
): FlatRow<T>[] {
  const map = childrenMap(items, compare)
  const out: FlatRow<T>[] = []
  const seen = new Set<number>()
  const visit = (item: T, depth: number) => {
    if (seen.has(item.id)) return // defensive: cycles
    seen.add(item.id)
    const kids = map.get(item.id)
    const hasChildren = !!kids && kids.length > 0
    const isCollapsed = hasChildren && !expandAll && collapsed.has(item.id)
    out.push({ item, depth, hasChildren, collapsed: isCollapsed })
    if (hasChildren && !isCollapsed) for (const k of kids) visit(k, depth + 1)
  }
  for (const root of map.get(null) ?? []) visit(root, 0)
  // Items only reachable through a cycle: surface them as roots instead of dropping them.
  if (seen.size < items.length) {
    const hidden = new Set<number>()
    // Mark descendants of collapsed visited nodes so they stay hidden.
    for (const r of out) if (r.collapsed) for (const d of descendantIds(items, r.item.id)) hidden.add(d)
    for (const it of [...items].sort(compare)) if (!seen.has(it.id) && !hidden.has(it.id)) visit(it, 0)
  }
  return out
}

/** Items matching `pred` plus all of their ancestors, preserving input order. */
export function filterWithAncestors<T extends TreeItem>(items: readonly T[], pred: (item: T) => boolean): T[] {
  const byId = new Map(items.map((i) => [i.id, i]))
  const keep = new Set<number>()
  for (const it of items) {
    if (!pred(it)) continue
    let cur: T | undefined = it
    while (cur && !keep.has(cur.id)) {
      keep.add(cur.id)
      cur = cur.parent_id !== null ? byId.get(cur.parent_id) : undefined
    }
  }
  return items.filter((i) => keep.has(i.id))
}

/** Siblings of `item` (including itself), ordered by position. */
export function siblingsOf<T extends TreeItem>(items: readonly T[], item: T): T[] {
  return items.filter((i) => i.parent_id === item.parent_id).sort(byPosition)
}

export function childrenOf<T extends TreeItem>(items: readonly T[], id: number | null): T[] {
  return items.filter((i) => i.parent_id === id).sort(byPosition)
}

/** Ids of all descendants of `id` (not including `id`). */
export function descendantIds(items: readonly TreeItem[], id: number): number[] {
  const map = new Map<number, number[]>()
  for (const it of items) {
    if (it.parent_id === null) continue
    let arr = map.get(it.parent_id)
    if (!arr) map.set(it.parent_id, (arr = []))
    arr.push(it.id)
  }
  const out: number[] = []
  const stack = [...(map.get(id) ?? [])]
  while (stack.length) {
    const cur = stack.pop()!
    if (out.includes(cur)) continue
    out.push(cur)
    stack.push(...(map.get(cur) ?? []))
  }
  return out
}

/** Labels of ancestors from root down to (and including) `id`. */
export function pathOf<T extends TreeItem & { label: string }>(items: readonly T[], id: number | null): string[] {
  const byId = new Map(items.map((i) => [i.id, i]))
  const out: string[] = []
  const seen = new Set<number>()
  let cur = id !== null ? byId.get(id) : undefined
  while (cur && !seen.has(cur.id)) {
    seen.add(cur.id)
    out.unshift(cur.label)
    cur = cur.parent_id !== null ? byId.get(cur.parent_id) : undefined
  }
  return out
}

/** True if moving `id` under `newParent` would make it its own ancestor. */
export function wouldCreateCycle(items: readonly TreeItem[], id: number, newParent: number | null): boolean {
  if (newParent === null) return false
  if (newParent === id) return true
  return descendantIds(items, id).includes(newParent)
}

/**
 * Computes the move for indent (`>`): become the last child of the previous sibling.
 * Returns null if there is no previous sibling.
 */
export function indentTarget<T extends TreeItem>(items: readonly T[], item: T): { parent_id: number; position: number } | null {
  const sibs = siblingsOf(items, item)
  const idx = sibs.findIndex((s) => s.id === item.id)
  if (idx <= 0) return null
  const prev = sibs[idx - 1]!
  return { parent_id: prev.id, position: childrenOf(items, prev.id).length }
}

/**
 * Computes the move for dedent (`<`): become the sibling right after the current parent.
 * Returns null for top-level items.
 */
export function dedentTarget<T extends TreeItem>(items: readonly T[], item: T): { parent_id: number | null; position: number } | null {
  if (item.parent_id === null) return null
  const parent = items.find((i) => i.id === item.parent_id)
  if (!parent) return null
  return { parent_id: parent.parent_id, position: parent.position + 1 }
}

/** Target for J/K (delta +1 / -1) among siblings, or null at the edge. */
export function shiftTarget<T extends TreeItem>(items: readonly T[], item: T, delta: number): { parent_id: number | null; position: number } | null {
  const sibs = siblingsOf(items, item)
  const idx = sibs.findIndex((s) => s.id === item.id)
  const next = idx + delta
  if (idx < 0 || next < 0 || next >= sibs.length) return null
  // The neighbour's own position: finished todos that are not shown leave gaps.
  return { parent_id: item.parent_id, position: sibs[next]!.position }
}

// ---- todo sorting (client-side mirror of the server's `sort` param) ----

export interface SortableTodo extends TreeItem {
  label: string
  due: string | null
  urgency: number
  created_at: string
}

export type TodoSortKey = 'position' | 'due' | 'urgency' | 'label' | 'created'

export function todoComparator<T extends SortableTodo>(key: TodoSortKey): Compare<T> {
  switch (key) {
    case 'due':
      return (a, b) => {
        if (a.due === b.due) return byPosition(a, b)
        if (a.due === null) return 1
        if (b.due === null) return -1
        return a.due < b.due ? -1 : 1
      }
    case 'urgency':
      return (a, b) => b.urgency - a.urgency || byPosition(a, b)
    case 'label':
      return (a, b) => a.label.localeCompare(b.label, undefined, { sensitivity: 'base' }) || byPosition(a, b)
    case 'created':
      return (a, b) => (a.created_at < b.created_at ? -1 : a.created_at > b.created_at ? 1 : byPosition(a, b))
    default:
      return byPosition
  }
}

/** Splits `text` around case-insensitive occurrences of `query` for highlighting. */
export function highlightParts(text: string, query: string): { text: string; match: boolean }[] {
  if (!query) return [{ text, match: false }]
  const lower = text.toLowerCase()
  const q = query.toLowerCase()
  const parts: { text: string; match: boolean }[] = []
  let i = 0
  while (i <= text.length) {
    const j = lower.indexOf(q, i)
    if (j < 0) break
    if (j > i) parts.push({ text: text.slice(i, j), match: false })
    parts.push({ text: text.slice(j, j + q.length), match: true })
    i = j + q.length
  }
  if (i < text.length) parts.push({ text: text.slice(i), match: false })
  return parts.length ? parts : [{ text, match: false }]
}
