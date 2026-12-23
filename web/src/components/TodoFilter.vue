<script setup lang="ts">
// "Filter" button that becomes the `/` input while it is in use.
import { computed } from 'vue'
import FilterInput from './FilterInput.vue'
import { useCommands } from '../composables/useCommands'
import { useTodosStore } from '../stores/todos'
import { useUiStore } from '../stores/ui'

const ui = useUiStore()
const todos = useTodosStore()
const cmd = useCommands()
const active = computed(() => !!todos.filter || (ui.mode === 'search' && ui.searchPane === 'todos'))
function start() {
  ui.setPane('todos')
  cmd.startSearch()
}
</script>

<template>
  <FilterInput v-if="active" pane="todos" />
  <button v-else type="button" class="btn" aria-keyshortcuts="/" @click="start">Filter</button>
</template>
