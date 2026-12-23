<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ActivityHeatmap from '../components/ActivityHeatmap.vue'
import StatCard from '../components/StatCard.vue'
import ViewHeader from '../components/ViewHeader.vue'
import WorkspaceBars from '../components/WorkspaceBars.vue'
import { api } from '../api/client'
import type { Completion, ReportPoint, ReportRange, ReportSummary, ReportWorkspace } from '../api/types'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { addDaysISO, daysBetween, formatEffort, formatRecurrence, formatTime, fromISODate, toISODate } from '../utils/date'
import { heatmapStart } from '../utils/plan'

const ui = useUiStore()
const ws = useWorkspacesStore()
const overview = useOverviewStore()
const cmd = useCommands()

const RANGES = [
  { id: '7', label: '7 days', caption: 'last 7 days', days: 7 },
  { id: '30', label: '30 days', caption: 'last 30 days', days: 30 },
  { id: 'all', label: 'All time', caption: 'all time', days: null },
]
const range = ref(RANGES[0]!)
const oneWorkspace = ref(false)

const summary = ref<ReportSummary | null>(null)
const log = ref<Completion[]>([])
const nextCursor = ref<string | null>(null)
const days = ref<ReportPoint[]>([])
const workspaces = ref<ReportWorkspace[]>([])
const failed = ref(false)
let seq = 0

const scope = computed(() => (oneWorkspace.value && ws.openId !== null ? { workspace_id: ws.openId } : {}))
const query = computed<ReportRange>(() => ({
  from: range.value.days === null ? '1970-01-01' : addDaysISO(ui.today, 1 - range.value.days),
  to: ui.today,
  ...scope.value,
}))

async function load() {
  const mine = ++seq
  const q = query.value
  try {
    const [s, page, heat, rows] = await Promise.all([
      api.reportSummary(q),
      api.listCompletions(q),
      api.reportDays({ from: heatmapStart(ui.today), to: ui.today, ...scope.value }),
      api.reportWorkspaces(q),
    ])
    if (mine !== seq) return
    summary.value = s
    log.value = page.items
    nextCursor.value = page.next_cursor
    days.value = heat.points
    workspaces.value = rows
    failed.value = false
  } catch {
    if (mine === seq) failed.value = true
  }
}
watch([query, () => overview.version], load, { immediate: true })

const loadingMore = ref(false)
async function loadMore() {
  if (!nextCursor.value || loadingMore.value) return
  const mine = seq
  loadingMore.value = true
  try {
    const page = await api.listCompletions(query.value, nextCursor.value)
    if (mine !== seq) return
    log.value.push(...page.items)
    nextCursor.value = page.next_cursor
  } catch {
    ui.toast('error', '✗ Could not load more')
  } finally {
    loadingMore.value = false
  }
}

const dayOf = (e: Completion) => toISODate(new Date(e.at))
const byDay = computed(() => {
  const out: { day: string; entries: Completion[] }[] = []
  for (const e of log.value) {
    const day = dayOf(e)
    if (out.at(-1)?.day !== day) out.push({ day, entries: [] })
    out.at(-1)!.entries.push(e)
  }
  return out
})
function dayTitle(day: string): string {
  const d = fromISODate(day)!
  const name = d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', ...(day.slice(0, 4) !== ui.today.slice(0, 4) && { year: 'numeric' }) })
  const ago = daysBetween(day, ui.today)
  return (ago === 0 ? 'Today · ' : ago === 1 ? 'Yesterday · ' : '') + name.replace(',', '')
}
function lateText(e: Completion): string {
  const n = e.data.due ? daysBetween(e.data.due, dayOf(e)) : 0
  return `${n} ${n === 1 ? 'day' : 'days'} late`
}
const streak = computed(() => summary.value?.current_streak_days ?? 0)
const nameOf = (id: number) => ws.items.find((w) => w.id === id)?.label ?? 'Deleted workspace'
</script>

<template>
  <div class="view">
    <ViewHeader icon="tracker" title="Tracker" subtitle="Everything you have finished">
      <div class="segmented" role="group" aria-label="Workspaces">
        <button type="button" :aria-pressed="!oneWorkspace" @click="oneWorkspace = false">All workspaces</button>
        <button v-if="ws.opened" type="button" :aria-pressed="oneWorkspace" @click="oneWorkspace = true">{{ ws.openPath.join(' / ') }}</button>
      </div>
      <div class="segmented" role="group" aria-label="Time range">
        <button v-for="r in RANGES" :key="r.id" type="button" :aria-pressed="r.id === range.id" @click="range = r">{{ r.label }}</button>
      </div>
    </ViewHeader>

    <p v-if="failed" class="failed" role="alert">Could not load the tracker. <button type="button" class="link-btn" @click="load">Retry</button></p>
    <p v-else-if="!summary" class="empty">Loading…</p>
    <template v-if="summary">
      <div class="stats">
        <StatCard title="Done" :value="summary.completed" color="var(--green)" :caption="range.caption" />
        <StatCard title="On time" :value="`${summary.completed_on_time} / ${summary.completed}`" :caption="range.caption" />
        <StatCard title="Effort logged" :value="formatEffort(summary.effort_completed_minutes)" :caption="range.caption" />
        <StatCard title="Streak" :value="`${streak} ${streak === 1 ? 'day' : 'days'}`" color="var(--teal)" caption="current" />
      </div>

      <div class="card split">
        <ActivityHeatmap class="split__main" :days="days" :today="ui.today" />
        <section class="split__side">
          <h2>{{ range.caption[0]!.toUpperCase() + range.caption.slice(1) }} by workspace</h2>
          <WorkspaceBars :rows="workspaces.map((w) => ({ label: w.label, count: w.completed }))" color="var(--green)" />
          <span v-if="!summary.completed" class="muted">Nothing finished yet.</span>
        </section>
      </div>

      <section class="log" aria-label="Done log">
        <div v-for="g in byDay" :key="g.day">
          <h3>{{ dayTitle(g.day) }} <span>· {{ g.entries.length }}</span></h3>
          <div v-for="e in g.entries" :key="e.id" class="row">
            <span class="tick" aria-hidden="true">✓</span>
            <div class="name">
              <span class="label">{{ e.label }}</span>
              <span v-if="e.data.parent_label" class="muted in">in {{ e.data.parent_label }}</span>
              <span v-if="e.data.recurrence" class="chip chip--teal in">↻ {{ formatRecurrence(e.data.recurrence) }}</span>
            </div>
            <div class="chips">
              <span class="chip chip--muted">{{ nameOf(e.workspace_id) }}</span>
              <span class="chip">{{ formatTime(e.at) }}</span>
              <span v-if="e.data.effort" class="chip">{{ formatEffort(e.data.effort) }}</span>
              <span v-if="e.data.on_time" class="chip chip--green">On time</span>
              <span v-else class="chip chip--orange">{{ lateText(e) }}</span>
              <button type="button" class="reopen" :aria-label="`Reopen ${e.label}`" @click="cmd.reopen(e.id)">Reopen</button>
            </div>
          </div>
        </div>
        <p v-if="!log.length" class="empty">Nothing finished in this period.</p>
        <button v-if="nextCursor" type="button" class="btn more" :disabled="loadingMore" @click="loadMore">Load more</button>
      </section>
      <p class="note">
        Done todos leave the list after midnight and live here. Reopen puts one back with its old due date. Recurring todos log each completion.
      </p>
    </template>
  </div>
</template>

<style scoped>
.muted,
.note {
  color: var(--muted);
}
.note {
  margin: 0;
}
.failed {
  margin: 0;
  color: var(--red);
}
.log {
  flex: none;
  padding: 4px;
  background: var(--overlay);
  border: 1px solid var(--cursor);
  border-radius: 12px;
}
h3 {
  margin: 0;
  padding: 12px 12px 4px;
  color: var(--muted);
  font-size: 13px;
  font-weight: 600;
}
h3 span {
  font-weight: 400;
}
.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  min-height: 52px;
  padding: 0 8px 0 12px;
  border-bottom: 1px solid var(--row-line);
}
.row:hover {
  background: #202030;
}
.tick {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--green-bg);
  color: var(--green);
  font-size: 12px;
}
.name {
  flex: 1 1 220px;
  min-width: 0;
  overflow-wrap: anywhere;
}
.label {
  font-weight: 500;
}
.in {
  margin-left: 8px;
  font-size: 12px;
}
.reopen {
  min-height: 44px;
  padding: 0 12px;
  background: none;
  border: 1px solid var(--border);
  border-radius: 8px;
}
.reopen:hover {
  border-color: var(--accent);
}
.more {
  display: block;
  margin: 8px auto;
}
</style>
