// Date groups and the priority matrix (API.md "Date groups", "Priority matrix").
import type { Todo, TodoPatch } from '../api/types'
import { addDaysISO, fromISODate } from './date'

export const URGENCY_LABELS = ['', 'Low', 'Medium', 'High', 'Critical'] as const
export const urgencyLabel = (n: number) => URGENCY_LABELS[Math.min(4, Math.max(1, n))]!

export const DUE_GROUPS = [
  { id: 'overdue', title: 'Overdue', color: 'var(--red)' },
  { id: 'today', title: 'Today', color: 'var(--accent)' },
  { id: 'next7', title: 'Next 7 days', color: 'var(--yellow)' },
  { id: 'later', title: 'Later', color: 'var(--muted)' },
] as const
export type DueGroup = (typeof DUE_GROUPS)[number]['id']

export function dueGroup(due: string | null, today: string): DueGroup {
  if (due === null) return 'later'
  if (due < today) return 'overdue'
  if (due === today) return 'today'
  return due <= addDaysISO(today, 7) ? 'next7' : 'later'
}

/** Due date a todo gets when dropped on a board column. Undefined: not a place to drop. */
export function columnDue(column: DueGroup, today: string): string | null | undefined {
  if (column === 'overdue') return undefined
  if (column === 'later') return null
  return column === 'today' ? today : addDaysISO(today, 1)
}

const URGENT_DAYS = 3
const URGENT_LEVEL = 3

export const QUADRANTS = [
  { id: 'do', title: 'Do now', hint: 'Important · urgent', color: 'var(--red)', important: true, urgent: true },
  { id: 'schedule', title: 'Schedule', hint: 'Important · not urgent', color: 'var(--accent)', important: true, urgent: false },
  { id: 'quick', title: 'Quick wins', hint: 'Not important · urgent', color: 'var(--yellow)', important: false, urgent: true },
  { id: 'drop', title: 'Drop', hint: 'Not important · not urgent', color: 'var(--dim)', important: false, urgent: false },
] as const
export type Quadrant = (typeof QUADRANTS)[number]['id']

export const isDueSoon = (due: string | null, today: string) => due !== null && due <= addDaysISO(today, URGENT_DAYS)

export function quadrantOf(t: Pick<Todo, 'important' | 'urgency' | 'due'>, today: string): Quadrant {
  const urgent = t.urgency >= URGENT_LEVEL || isDueSoon(t.due, today)
  return QUADRANTS.find((q) => q.important === t.important && q.urgent === urgent)!.id
}

/** Changes that move a todo to another box. The due date is never touched, so a todo due soon stays urgent. */
export function dropPatch(t: Pick<Todo, 'important' | 'urgency' | 'due'>, to: Quadrant, today: string): TodoPatch {
  const q = QUADRANTS.find((x) => x.id === to)!
  const patch: TodoPatch = {}
  if (t.important !== q.important) patch.important = q.important
  if (q.urgent && t.urgency < URGENT_LEVEL && !isDueSoon(t.due, today)) patch.urgency = URGENT_LEVEL
  if (!q.urgent && t.urgency >= URGENT_LEVEL) patch.urgency = URGENT_LEVEL - 1
  return patch
}

/** Open todos by due date (none last), then urgency. */
export const byDue = (a: Todo, b: Todo) =>
  (a.due ?? '9999').localeCompare(b.due ?? '9999') || b.urgency - a.urgency || a.position - b.position || a.id - b.id

/** 0, 1, 2, 3–4, 5+ → 0..4 */
export const heatLevel = (n: number) => (n <= 2 ? n : n <= 4 ? 3 : 4)

export const HEATMAP_WEEKS = 26
/** Monday of the first heatmap week; the last one is the current week. */
export function heatmapStart(today: string): string {
  const weekday = (fromISODate(today)!.getDay() + 6) % 7
  return addDaysISO(today, -weekday - 7 * (HEATMAP_WEEKS - 1))
}
