<script setup lang="ts">
// Text field that reads due date, urgency, effort and repeat off the end of the text.
import { computed, ref } from 'vue'
import Icon from './Icon.vue'
import { useCommands } from '../composables/useCommands'
import { formatDue, formatEffort, formatRecurrence } from '../utils/date'
import { urgencyLabel } from '../utils/plan'
import { parseQuickAdd } from '../utils/quickAdd'

const props = defineProps<{ workspace: { id: number; label: string } }>()
const emit = defineEmits<{ added: [] }>()
const cmd = useCommands()

const text = ref('')
const busy = ref(false)
const input = ref<HTMLInputElement | null>(null)
const parsed = computed(() => parseQuickAdd(text.value))
const found = computed(() => {
  const p = parsed.value
  return [
    p.due && formatDue(p.due),
    p.urgency && `${urgencyLabel(p.urgency)} urgency`,
    p.effort && formatEffort(p.effort),
    p.recurrence && `↻ ${formatRecurrence(p.recurrence)}`,
  ].filter(Boolean)
})

async function submit() {
  if (!parsed.value.label || busy.value) return
  busy.value = true
  const ok = await cmd.createTodo(props.workspace.id, parsed.value)
  busy.value = false
  if (!ok) return // the text stays
  text.value = ''
  emit('added')
}
defineExpose({ focus: () => input.value?.focus() })
</script>

<template>
  <form class="quick-add" @submit.prevent="submit">
    <Icon name="plus" />
    <input
      ref="input"
      v-model="text"
      type="text"
      :aria-label="`Add a todo to ${workspace.label}`"
      :placeholder="`Add to ${workspace.label}… try “call dentist tomorrow, high priority”`"
      :readonly="busy"
      autocomplete="off"
    />
    <span class="chips" aria-live="polite"><span v-for="f in found" :key="String(f)" class="chip">{{ f }}</span></span>
    <button type="submit" :disabled="!parsed.label || busy">Add</button>
  </form>
</template>

<style scoped>
.quick-add {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  padding: 0 8px 0 14px;
  background: var(--overlay);
  border: 1px solid var(--border);
  border-radius: 12px;
  color: var(--accent);
}
.quick-add:focus-within {
  border-color: var(--accent);
}
input {
  flex: 1 1 160px;
  min-width: 0;
  min-height: 46px;
  background: none;
  border: none;
  outline: none;
  color: var(--text);
  text-overflow: ellipsis;
}
input::placeholder {
  color: var(--muted);
}
.chips {
  color: var(--text);
}
button {
  min-height: 36px;
  padding: 0 14px;
  background: var(--accent);
  border: none;
  border-radius: 8px;
  color: var(--bg);
  font-weight: 600;
}
button:hover:not(:disabled) {
  background: var(--accent-hi);
}
button:disabled {
  cursor: default;
}
</style>
