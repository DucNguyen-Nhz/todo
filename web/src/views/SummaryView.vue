<script setup lang="ts">
import { computed, ref } from 'vue'
import GroupHeader from '../components/GroupHeader.vue'
import StatCard from '../components/StatCard.vue'
import TodoCheck from '../components/TodoCheck.vue'
import TodoChips from '../components/TodoChips.vue'
import ViewHeader from '../components/ViewHeader.vue'
import WorkspaceBars from '../components/WorkspaceBars.vue'
import { useCommands } from '../composables/useCommands'
import { useOverviewStore } from '../stores/overview'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { addDaysISO, daysBetween, formatDue, formatEffort, fromISODate } from '../utils/date'
import { urgencyLabel } from '../utils/plan'
import { pathOf } from '../utils/tree'
import { viewHash } from '../utils/view'

const ui = useUiStore()
const ws = useWorkspacesStore()
const overview = useOverviewStore()
const cmd = useCommands()

const NEXT_UP = 5
const showNext = ref(true)

const greeting = computed(() => {
  void overview.version // re-read the clock on every refresh
  const h = new Date().getHours()
  return h < 5 || h >= 18 ? 'Good evening' : h < 12 ? 'Good morning' : 'Good afternoon'
})
const subtitle = computed(() => {
  const day = fromISODate(ui.today)!.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' }).replace(',', '')
  const effort = overview.open.reduce((sum, t) => sum + (t.effort ?? 0), 0)
  return [day, `${overview.open.length} open`, effort && `about ${formatEffort(effort)} estimated`].filter(Boolean).join(' · ')
})
const focus = computed(() => overview.open[0])
const lateBy = computed(() => (focus.value?.due && focus.value.due < ui.today ? daysBetween(focus.value.due, ui.today) : 0))

const dueToday = computed(() => overview.open.filter((t) => t.due === ui.today).length)
const soonEnd = computed(() => addDaysISO(ui.today, 3))
const soon = computed(() => overview.open.filter((t) => t.due && t.due > ui.today && t.due <= soonEnd.value).length)
const streak = computed(() => overview.week?.current_streak_days ?? 0)

const peak = computed(() => Math.max(1, ...overview.days.map((d) => d.completed)))
const weekday = (iso: string) => fromISODate(iso)!.toLocaleDateString('en-GB', { weekday: 'short' })
const chartLabel = computed(() => `Done per day: ${overview.days.map((d) => `${weekday(d.start)} ${d.completed}`).join(', ')}`)
const weekText = computed(() => {
  const w = overview.week
  return w ? [`${w.completed} done`, formatEffort(w.effort_completed_minutes || null)].filter(Boolean).join(' · ') : ''
})
const perWorkspace = computed(() => ws.items.map((w) => ({ label: w.label, count: overview.openByWorkspace.get(w.id) ?? 0 })))
const path = (id: number) => pathOf(ws.items, id).join(' / ')
</script>

<template>
  <div class="view">
    <ViewHeader icon="summary" :title="greeting" :subtitle="overview.loaded ? subtitle : undefined" />
    <p v-if="!overview.loaded" class="empty">{{ ui.connected === false ? 'Backend offline. Retrying…' : 'Loading…' }}</p>
    <template v-else>
      <section class="focus" aria-labelledby="focus-title">
        <div>
          <h2 id="focus-title" class="caption">Focus</h2>
          <template v-if="focus">
            <button type="button" class="focus__todo" @click="cmd.openTodo(focus)">{{ focus.label }}</button>
            <div class="muted">
              {{ path(focus.workspace_id) }}
              <template v-if="lateBy"> · <span class="late">{{ lateBy }} {{ lateBy === 1 ? 'day' : 'days' }} overdue</span></template>
              <template v-else-if="focus.due"> · {{ focus.due === ui.today ? 'due today' : `due ${formatDue(focus.due)}` }}</template>
              · {{ urgencyLabel(focus.urgency) }}<template v-if="focus.effort"> · {{ formatEffort(focus.effort) }}</template>
            </div>
          </template>
          <p v-else class="focus__none">Nothing left to do.</p>
        </div>
        <button v-if="focus" type="button" class="focus__done" @click="cmd.complete(focus)">{{ overview.doneToday(focus) ? '↺ Undo today' : '✓ Mark done' }}</button>
      </section>

      <div class="stats">
        <StatCard title="Overdue" :value="overview.overdue.length" color="var(--red)" :caption="overview.overdue.length ? `since ${formatDue(overview.overdue[0]!.due)}` : 'all caught up'" />
        <StatCard title="Due today" :value="dueToday" :caption="dueToday ? 'still open' : 'nothing left'" />
        <StatCard title="Next 3 days" :value="soon" color="var(--yellow)" :caption="`due by ${formatDue(soonEnd)}`" />
        <StatCard title="Done today" :value="overview.days.at(-1)?.completed ?? 0" color="var(--green)" :caption="`streak ${streak} ${streak === 1 ? 'day' : 'days'}`" />
      </div>

      <div class="split">
        <div class="split__main next">
          <GroupHeader title="Next up" :count="Math.min(NEXT_UP, overview.open.length)" color="var(--accent)" :open="showNext" @toggle="showNext = !showNext" />
          <ul v-if="showNext && overview.open.length" class="rows">
            <li v-for="t in overview.open.slice(0, NEXT_UP)" :key="t.id" class="row">
              <div class="row__main">
                <TodoCheck :label="t.label" :done="!!overview.doneToday(t)" @toggle="cmd.complete(t)" />
                <button type="button" class="row__open" @click="cmd.openTodo(t)">{{ t.label }}</button>
              </div>
              <TodoChips :todo="t" />
            </li>
          </ul>
          <p v-if="showNext && overview.open.length > NEXT_UP" class="muted more">+{{ overview.open.length - NEXT_UP }} more open</p>
        </div>
        <div class="split__side">
          <section class="card">
            <div class="card__head"><h2>Last 7 days</h2><span class="muted">{{ weekText }}</span></div>
            <div class="chart" role="img" :aria-label="chartLabel">
              <div v-for="d in overview.days" :key="d.start" class="day" :class="{ 'day--today': d.start === ui.today }" :title="`${d.completed} done`">
                <span class="day__bar" :class="{ 'day__bar--none': !d.completed }" :style="{ height: `${4 + (d.completed / peak) * 76}px` }" />
                {{ weekday(d.start) }}
              </div>
            </div>
            <a :href="viewHash('tracker')" @click.exact.prevent="cmd.showView('tracker')">Open tracker →</a>
          </section>
          <section class="card">
            <h2>Open by workspace</h2>
            <WorkspaceBars :rows="perWorkspace" color="var(--accent)" />
            <p v-if="!overview.open.length" class="muted">No open todos.</p>
          </section>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.muted {
  color: var(--muted);
}
.late {
  color: var(--red);
}
.focus {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  padding: 14px 18px;
  background: #262640;
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent-hi);
}
.focus .caption {
  color: var(--accent-hi);
}
.focus__todo,
.focus__none {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  line-height: 28px;
}
.focus__todo,
.row__open {
  padding: 0;
  background: none;
  border: none;
  text-align: left;
  overflow-wrap: anywhere;
}
.focus__todo:hover,
.row__open:hover {
  color: var(--accent);
}
.focus__done {
  min-height: 44px;
  padding: 0 18px;
  background: var(--accent-hi);
  border: none;
  border-radius: 8px;
  color: var(--bg);
  font-weight: 600;
}
.focus__done:hover {
  filter: brightness(1.15);
}
.next {
  gap: 0;
}
.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  min-height: 52px;
  padding-right: 12px;
  border-bottom: 1px solid var(--row-line);
}
.row:hover {
  background: #202030;
}
.row__main {
  flex: 1 1 240px;
  min-width: 0;
  display: flex;
  align-items: center;
}
.row__open {
  flex: 1;
  min-height: 44px;
  font-weight: 500;
}
.more {
  margin: 8px 4px 0;
}
.card__head {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}
.card p {
  margin: 0;
  font-size: 12px;
}
.chart {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
  align-items: end;
  height: 110px;
}
.day {
  display: flex;
  flex-direction: column;
  gap: 8px;
  color: var(--muted);
  font-size: 12px;
  text-align: center;
}
.day__bar {
  border-radius: 4px;
  background: var(--green);
}
.day__bar--none {
  background: var(--cursor);
}
.day--today {
  color: var(--accent);
  font-weight: 700;
}
.day--today .day__bar {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}
a {
  align-self: flex-start;
  color: var(--accent);
  font-size: 13px;
}
a:hover {
  color: var(--accent-hi);
}
@media (max-width: 699px) {
  .row > .chips {
    padding: 0 0 8px 44px;
  }
  .row__main {
    flex-basis: 100%;
  }
}
</style>
