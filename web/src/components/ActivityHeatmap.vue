<script setup lang="ts">
// One column per week, Monday on top. `days` starts on a Monday and ends today.
import { computed, onMounted, ref } from 'vue'
import type { ReportPoint } from '../api/types'
import { fromISODate } from '../utils/date'
import { HEATMAP_WEEKS, heatLevel } from '../utils/plan'

const props = defineProps<{ days: ReportPoint[]; today: string }>()
const scroller = ref<HTMLElement | null>(null)
// Where it does not fit, start at the current week.
onMounted(() => scroller.value?.scrollTo({ left: scroller.value.scrollWidth }))
const COLORS = ['#313244', '#4e6356', '#698a6d', '#8bbc8a', '#a6e3a1']

const text = (iso: string, opts: Intl.DateTimeFormatOptions) => fromISODate(iso)!.toLocaleDateString('en-GB', opts)
const months = computed(() =>
  Array.from({ length: HEATMAP_WEEKS }, (_, w) => {
    const first = props.days.slice(w * 7, w * 7 + 7).find((d) => d.start.endsWith('-01'))
    return first ? text(first.start, { month: 'short' }) : ''
  }),
)
const summary = computed(() => {
  let total = 0, active = 0, longest = 0, run = 0
  for (const d of props.days) {
    total += d.completed
    run = d.completed ? run + 1 : 0
    if (d.completed) active++
    longest = Math.max(longest, run)
  }
  return `${total} done · ${active} active days · longest streak ${longest} ${longest === 1 ? 'day' : 'days'}`
})
const title = (d: ReportPoint) => `${text(d.start, { weekday: 'short', day: 'numeric', month: 'short' })}: ${d.completed ? `${d.completed} done` : 'nothing done'}`
</script>

<template>
  <section class="heatmap" aria-labelledby="activity-title">
    <div class="head"><h2 id="activity-title">Activity · last {{ HEATMAP_WEEKS }} weeks</h2><span>{{ summary }}</span></div>
    <div ref="scroller" class="scroll" tabindex="0" role="img" :aria-label="`${summary}. Darker squares mean fewer todos done that day.`">
      <div class="grid weekdays"><span /><span>Mon</span><span /><span>Wed</span><span /><span>Fri</span><span /><span /></div>
      <div class="grid">
        <template v-for="(m, w) in months" :key="w">
          <span class="month">{{ m }}</span>
          <span v-for="i in 7" :key="i">
            <span
              v-if="days[w * 7 + i - 1]"
              class="cell"
              :class="{ 'cell--today': days[w * 7 + i - 1]!.start === today }"
              :style="{ background: COLORS[heatLevel(days[w * 7 + i - 1]!.completed)] }"
              :title="title(days[w * 7 + i - 1]!)"
            />
          </span>
        </template>
      </div>
    </div>
    <div class="legend">
      <span>Less</span><span v-for="c in COLORS" :key="c" class="swatch" :style="{ background: c }" /><span>More</span>
      <span class="scale">1 · 2 · 3–4 · 5+ done a day</span>
    </div>
  </section>
</template>

<style scoped>
.heatmap {
  gap: 10px;
}
.head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 4px 16px;
  color: var(--muted);
}
h2 {
  color: var(--text);
}
.scroll {
  display: flex;
  gap: 8px;
  padding: 2px 2px 6px;
  overflow-x: auto;
}
.grid {
  display: grid;
  grid-auto-flow: column;
  grid-template-rows: 22px repeat(7, 26px);
  grid-auto-columns: 26px;
  gap: 4px;
  color: var(--muted);
  font-size: 12px;
  line-height: 26px;
}
.month {
  line-height: 22px;
  white-space: nowrap;
}
.cell {
  display: block;
  width: 26px;
  height: 26px;
  border-radius: 5px;
}
.cell--today {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}
.legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  color: var(--muted);
  font-size: 12px;
}
.swatch {
  width: 14px;
  height: 14px;
  border-radius: 3px;
}
.scale {
  flex: 1;
  text-align: right;
}
</style>
