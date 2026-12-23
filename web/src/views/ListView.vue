<script setup lang="ts">
import QuickAddInput from '../components/QuickAddInput.vue'
import TodoFilter from '../components/TodoFilter.vue'
import TodoPane from '../components/TodoPane.vue'
import WorkspaceHeader from '../components/WorkspaceHeader.vue'
import WorkspaceLayout from '../components/WorkspaceLayout.vue'
import { SORT_KEYS, type SortKey } from '../api/types'
import { useCommands } from '../composables/useCommands'
import { useTodosStore } from '../stores/todos'
import { useWorkspacesStore } from '../stores/workspaces'

const todos = useTodosStore()
const ws = useWorkspacesStore()
const cmd = useCommands()
const SORT_LABELS: Record<SortKey, string> = { position: 'my order', due: 'due date', urgency: 'urgency', label: 'name', created: 'created' }
</script>

<template>
  <WorkspaceLayout>
    <WorkspaceHeader>
      <select class="btn" aria-label="Sort" :value="todos.sort" @change="cmd.setSort(($event.target as HTMLSelectElement).value as SortKey)">
        <option v-for="k in SORT_KEYS" :key="k" :value="k">Sort: {{ SORT_LABELS[k] }}</option>
      </select>
      <TodoFilter />
    </WorkspaceHeader>
    <QuickAddInput v-if="ws.opened" :key="ws.opened.id" :workspace="ws.opened" />
    <TodoPane />
  </WorkspaceLayout>
</template>

<style scoped>
/* Safari draws its own menu button unless told not to. */
select {
  appearance: none;
  padding-right: 30px;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23a6adc8' stroke-width='2'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");
  background-position: right 10px center;
  background-size: 14px;
  background-repeat: no-repeat;
}
option {
  background: var(--overlay);
}
</style>
