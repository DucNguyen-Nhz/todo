// What the app shows about all workspaces at once: open todos, today's completions, the last 7 days.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '../api/client'
import type { Completion, ReportPoint, ReportSummary, Todo } from '../api/types'
import { addDaysISO, isOverdue, todayISO } from '../utils/date'

export const useOverviewStore = defineStore('overview', () => {
  const open = ref<Todo[]>([])
  const completedToday = ref<Completion[]>([])
  const days = ref<ReportPoint[]>([])
  const week = ref<ReportSummary | null>(null)
  const loaded = ref(false)
  /** bumped after every refresh, so views with their own reports can reload too */
  const version = ref(0)
  let seq = 0

  const overdue = computed(() => open.value.filter((t) => isOverdue(t.due)))
  const openByWorkspace = computed(() => {
    const out = new Map<number, number>()
    for (const t of open.value) out.set(t.workspace_id, (out.get(t.workspace_id) ?? 0) + 1)
    return out
  })

  /**
   * Today's completion of a recurring todo, while its next date is still ahead. The todo itself is open
   * again, so without this it would look untouched, and a second click would complete the next date too.
   */
  function doneToday(t: Todo): Completion | undefined {
    if (!t.recurrence || t.done || (t.due !== null && t.due <= todayISO())) return undefined
    return completedToday.value.find((e) => e.todo_id === t.id && e.data.recurring)
  }

  async function refresh() {
    const mine = ++seq
    const to = todayISO()
    const range = { from: addDaysISO(to, -6), to }
    const [todos, done, points, summary] = await Promise.all([
      api.listOpenTodos(),
      api.listCompletions({ from: to, to }),
      api.reportDays(range),
      api.reportSummary(range),
    ])
    if (mine !== seq) return // a newer refresh superseded this one
    open.value = todos
    completedToday.value = done.items
    days.value = points.points
    week.value = summary
    loaded.value = true
    version.value++
  }

  return { open, completedToday, days, week, loaded, version, overdue, openByWorkspace, doneToday, refresh }
})
