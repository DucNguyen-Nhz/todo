<script setup lang="ts">
import type { Todo } from '../api/types'
import { useOverviewStore } from '../stores/overview'
import { useUiStore } from '../stores/ui'
import { formatDue, formatEffort, formatRecurrence } from '../utils/date'
import { urgencyLabel } from '../utils/plan'

/** `short`: due date and urgency only (search results). */
defineProps<{ todo: Todo; short?: boolean }>()
const ui = useUiStore()
const overview = useOverviewStore()
const TONES = ['', '', 'chip--yellow', 'chip--orange', 'chip--red']
</script>

<template>
  <span class="chips">
    <span v-if="todo.done" class="chip chip--green">{{ todo.due ? formatDue(todo.due) : 'Done' }}</span>
    <template v-else>
      <span v-if="overview.doneToday(todo)" class="chip chip--green">✓ Done today · next {{ formatDue(todo.due) }}</span>
      <span v-else-if="!todo.due" class="chip chip--muted">No date</span>
      <span v-else-if="todo.due < ui.today" class="chip chip--red">Overdue · {{ formatDue(todo.due) }}</span>
      <span v-else class="chip">{{ formatDue(todo.due) }}</span>
      <span class="chip" :class="TONES[todo.urgency]"><span class="sr-only">Urgency </span>{{ urgencyLabel(todo.urgency) }}</span>
      <template v-if="!short">
        <span v-if="todo.effort" class="chip"><span class="sr-only">Effort </span>{{ formatEffort(todo.effort) }}</span>
        <span v-if="todo.recurrence" class="chip chip--teal">↻ {{ formatRecurrence(todo.recurrence) }}</span>
      </template>
    </template>
  </span>
</template>
