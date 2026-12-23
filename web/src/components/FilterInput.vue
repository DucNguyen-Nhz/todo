<script setup lang="ts">
// The `/` filter of one pane. `filter-<pane>` is the id startSearch() focuses.
import { computed } from 'vue'
import { useTodosStore } from '../stores/todos'
import { useUiStore, type Pane } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'

const props = defineProps<{ pane: Pane }>()
const ui = useUiStore()
const todos = useTodosStore()
const ws = useWorkspacesStore()

const store = computed(() => (props.pane === 'todos' ? todos : ws))
const value = computed({
  get: () => store.value.filter,
  set: (v: string) => {
    store.value.filter = v
  },
})

function onFocus() {
  if (ui.mode === 'insert') return
  ui.searchPane = props.pane
  ui.mode = 'search'
}
function onBlur() {
  if (ui.mode === 'search') ui.mode = 'normal'
}
</script>

<template>
  <input
    :id="`filter-${pane}`"
    v-model="value"
    class="filter"
    type="search"
    :placeholder="`Filter ${pane}  /`"
    :aria-label="`Filter ${pane}`"
    autocomplete="off"
    spellcheck="false"
    @focus="onFocus"
    @blur="onBlur"
  />
</template>

<style scoped>
.filter {
  min-width: 0;
  width: 160px;
  min-height: 44px;
  padding: 0 14px;
  background: var(--overlay);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.filter:focus {
  border-color: var(--yellow);
  outline: none;
}
.filter::placeholder {
  color: var(--muted);
}
</style>
