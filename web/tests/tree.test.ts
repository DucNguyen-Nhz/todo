import { describe, expect, it } from 'vitest'
import {
  childrenMap,
  dedentTarget,
  descendantIds,
  filterWithAncestors,
  flattenTree,
  highlightParts,
  indentTarget,
  pathOf,
  shiftTarget,
  todoComparator,
  wouldCreateCycle,
} from '../src/utils/tree'

interface T {
  id: number
  parent_id: number | null
  position: number
  label: string
  due: string | null
  urgency: number
  created_at: string
}

const t = (id: number, parent_id: number | null, position: number, extra: Partial<T> = {}): T => ({
  id,
  parent_id,
  position,
  label: `t${id}`,
  due: null,
  urgency: 1,
  created_at: `2026-01-${String(id).padStart(2, '0')}T00:00:00Z`,
  ...extra,
})

// 1
// ├─ 3
// │  └─ 5
// └─ 4
// 2
const items: T[] = [t(4, 1, 1), t(2, null, 1), t(5, 3, 0), t(1, null, 0), t(3, 1, 0)]

describe('flattenTree', () => {
  it('orders depth-first by position with depth', () => {
    const rows = flattenTree(items)
    expect(rows.map((r) => [r.item.id, r.depth])).toEqual([
      [1, 0],
      [3, 1],
      [5, 2],
      [4, 1],
      [2, 0],
    ])
    expect(rows.find((r) => r.item.id === 1)!.hasChildren).toBe(true)
    expect(rows.find((r) => r.item.id === 2)!.hasChildren).toBe(false)
  })

  it('hides children of collapsed nodes', () => {
    const rows = flattenTree(items, new Set([3]))
    expect(rows.map((r) => r.item.id)).toEqual([1, 3, 4, 2])
    expect(rows[1]!.collapsed).toBe(true)
    expect(flattenTree(items, new Set([1])).map((r) => r.item.id)).toEqual([1, 2])
  })

  it('expandAll ignores collapsed set', () => {
    expect(flattenTree(items, new Set([1]), undefined, true).map((r) => r.item.id)).toEqual([1, 3, 5, 4, 2])
  })

  it('collapsed flag only set for nodes with children', () => {
    const rows = flattenTree(items, new Set([2]))
    expect(rows.find((r) => r.item.id === 2)!.collapsed).toBe(false)
  })

  it('treats orphans as roots', () => {
    const rows = flattenTree([t(9, 42, 0), t(1, null, 0)])
    expect(rows.map((r) => [r.item.id, r.depth])).toEqual([
      [1, 0],
      [9, 0],
    ])
  })

  it('survives cycles', () => {
    const rows = flattenTree([t(1, 2, 0), t(2, 1, 0), t(3, null, 0)])
    expect(rows.map((r) => r.item.id)).toEqual([3, 1, 2])
  })

  it('uses custom comparator among siblings', () => {
    const list = [t(1, null, 0, { urgency: 1 }), t(2, null, 1, { urgency: 4 }), t(3, 2, 0, { urgency: 1 }), t(4, 2, 1, { urgency: 3 })]
    const rows = flattenTree(list, new Set(), todoComparator<T>('urgency'))
    expect(rows.map((r) => r.item.id)).toEqual([2, 4, 3, 1])
  })
})

describe('childrenMap', () => {
  it('groups by parent', () => {
    const m = childrenMap(items)
    expect(m.get(null)!.map((i) => i.id)).toEqual([1, 2])
    expect(m.get(1)!.map((i) => i.id)).toEqual([3, 4])
  })
})

describe('filterWithAncestors', () => {
  it('keeps matches and their ancestors', () => {
    const res = filterWithAncestors(items, (i) => i.id === 5)
    expect(res.map((i) => i.id).sort()).toEqual([1, 3, 5])
  })
  it('returns empty for no matches', () => {
    expect(filterWithAncestors(items, () => false)).toEqual([])
  })
})

describe('descendants / cycles / path', () => {
  it('descendantIds', () => {
    expect(descendantIds(items, 1).sort()).toEqual([3, 4, 5])
    expect(descendantIds(items, 2)).toEqual([])
  })
  it('wouldCreateCycle', () => {
    expect(wouldCreateCycle(items, 1, 5)).toBe(true)
    expect(wouldCreateCycle(items, 1, 1)).toBe(true)
    expect(wouldCreateCycle(items, 5, 2)).toBe(false)
    expect(wouldCreateCycle(items, 5, null)).toBe(false)
  })
  it('pathOf', () => {
    expect(pathOf(items, 5)).toEqual(['t1', 't3', 't5'])
    expect(pathOf(items, null)).toEqual([])
  })
})

describe('move targets', () => {
  const byId = (id: number) => items.find((i) => i.id === id)!
  it('indent under previous sibling as last child', () => {
    expect(indentTarget(items, byId(4))).toEqual({ parent_id: 3, position: 1 })
    expect(indentTarget(items, byId(2))).toEqual({ parent_id: 1, position: 2 })
    expect(indentTarget(items, byId(1))).toBeNull()
  })
  it('dedent after parent', () => {
    expect(dedentTarget(items, byId(5))).toEqual({ parent_id: 1, position: 1 })
    expect(dedentTarget(items, byId(3))).toEqual({ parent_id: null, position: 1 })
    expect(dedentTarget(items, byId(1))).toBeNull()
  })
  it('shift among siblings', () => {
    expect(shiftTarget(items, byId(3), 1)).toEqual({ parent_id: 1, position: 1 })
    expect(shiftTarget(items, byId(3), -1)).toBeNull()
    expect(shiftTarget(items, byId(4), 1)).toBeNull()
  })
})

describe('todoComparator', () => {
  const a = t(1, null, 2, { due: '2026-12-20', urgency: 2, label: 'banana' })
  const b = t(2, null, 0, { due: null, urgency: 4, label: 'Apple' })
  const c = t(3, null, 1, { due: '2026-12-14', urgency: 1, label: 'cherry' })
  const sort = (k: Parameters<typeof todoComparator>[0]) => [a, b, c].sort(todoComparator<T>(k)).map((x) => x.id)
  it('position', () => expect(sort('position')).toEqual([2, 3, 1]))
  it('due nulls last', () => expect(sort('due')).toEqual([3, 1, 2]))
  it('urgency high to low', () => expect(sort('urgency')).toEqual([2, 1, 3]))
  it('label case-insensitive', () => expect(sort('label')).toEqual([2, 1, 3]))
  it('created', () => expect(sort('created')).toEqual([1, 2, 3]))
})

describe('highlightParts', () => {
  it('splits on case-insensitive matches', () => {
    expect(highlightParts('Pay pal', 'pa')).toEqual([
      { text: 'Pa', match: true },
      { text: 'y ', match: false },
      { text: 'pa', match: true },
      { text: 'l', match: false },
    ])
  })
  it('no query / no match', () => {
    expect(highlightParts('abc', '')).toEqual([{ text: 'abc', match: false }])
    expect(highlightParts('abc', 'z')).toEqual([{ text: 'abc', match: false }])
  })
})
