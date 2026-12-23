<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useCommands } from '../composables/useCommands'
import { useUiStore } from '../stores/ui'

const props = defineProps<{ field: 'label' | 'due' | 'effort' | 'recurrence'; wide?: boolean }>()

const ui = useUiStore()
const cmd = useCommands()
const el = ref<HTMLInputElement | null>(null)
const owner = ui.edit

const PLACEHOLDER: Record<typeof props.field, string> = {
  label: 'label',
  due: 'YYYY-MM-DD, today, tomorrow, +3d, +2w',
  effort: '30m, 1h, 1h30m',
  recurrence: '1d, 2w, 1m, 1y',
}

const value = computed({
  get: () => ui.edit?.value ?? '',
  set: (v: string) => {
    if (ui.edit) ui.edit.value = v
  },
})

onMounted(() => {
  const input = el.value
  if (!input) return
  input.focus({ preventScroll: true })
  if (props.field === 'label') input.setSelectionRange(input.value.length, input.value.length)
  else input.select()
})

function onBlur() {
  // Clicking elsewhere cancels; switching windows does not.
  setTimeout(() => {
    if (!document.hasFocus()) return
    if (ui.edit && ui.edit === owner && !ui.edit.busy && document.activeElement !== el.value) cmd.cancelEdit()
  }, 0)
}
</script>

<template>
  <input
    ref="el"
    v-model="value"
    class="inline-editor"
    :class="{ 'inline-editor--wide': wide }"
    type="text"
    :aria-label="`Edit ${field}`"
    :placeholder="PLACEHOLDER[field]"
    :readonly="ui.edit?.busy"
    spellcheck="false"
    autocomplete="off"
    @blur="onBlur"
    @click.stop
    @dblclick.stop
  />
</template>

<style scoped>
.inline-editor {
  width: 100%;
  min-width: 0;
  background: transparent;
  border: none;
  border-bottom: 1px solid var(--green);
  color: var(--text);
  padding: 0;
  line-height: inherit;
  caret-color: var(--text);
  outline: none;
}
.inline-editor::placeholder {
  color: var(--dim);
}
.inline-editor--wide {
  width: 30ch;
  max-width: 100%;
  padding: 2px 8px;
  background: var(--bg);
  border: 1px solid var(--green);
  border-radius: 6px;
}
</style>
