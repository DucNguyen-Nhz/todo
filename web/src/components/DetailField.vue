<script setup lang="ts" generic="T">
// One-line field: shows `display`, turns into the editable `text` on focus, saves on Enter or blur.
import { nextTick, ref, watch } from 'vue'
import type { Parsed } from '../utils/date'

const props = defineProps<{
  id: string
  text: string
  display: string
  hint: string
  parse: (input: string) => Parsed<T>
  save: (value: T) => Promise<boolean>
}>()

const draft = ref<string | null>(null)
const error = ref('')
const input = ref<HTMLInputElement | null>(null)
watch(
  () => props.text,
  () => {
    if (document.activeElement !== input.value) draft.value = null
  },
)

// Typing replaces the old value, so it is selected once shown. A click also places a caret, some browsers
// on pressing the button and Safari on releasing it, so the click that focuses the field selects once more.
let focusedByClick = false
function onFocus() {
  draft.value ??= props.text
  void nextTick(select)
}
function onMousedown() {
  focusedByClick = document.activeElement !== input.value
}
function onMouseup(ev: MouseEvent) {
  if (!focusedByClick) return
  focusedByClick = false
  ev.preventDefault()
  select()
}
function select() {
  if (document.activeElement === input.value) input.value?.select()
}
async function commit() {
  const value = draft.value
  if (value === null) return
  if (value.trim() === props.text) return reset()
  const parsed = props.parse(value)
  if (!parsed.ok) {
    error.value = parsed.error
    return
  }
  error.value = ''
  if ((await props.save(parsed.value)) && draft.value === value) draft.value = document.activeElement === input.value ? props.text : null
}
function reset() {
  error.value = ''
  draft.value = document.activeElement === input.value ? props.text : null
}
function cancel() {
  draft.value = null
  error.value = ''
  input.value?.blur()
}
</script>

<template>
  <div class="field">
    <input
      :id="id"
      ref="input"
      type="text"
      :value="draft ?? display"
      :placeholder="hint"
      :aria-invalid="!!error"
      :aria-describedby="error ? `${id}-error` : undefined"
      autocomplete="off"
      spellcheck="false"
      @focus="onFocus"
      @mousedown="onMousedown"
      @mouseup="onMouseup"
      @input="draft = ($event.target as HTMLInputElement).value"
      @blur="commit"
      @keydown.enter.prevent="commit"
      @keydown.esc.stop.prevent="cancel"
    />
    <p v-if="error" :id="`${id}-error`" class="error" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.field {
  min-width: 0;
}
input {
  width: 100%;
  min-height: 44px;
  padding: 0 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
}
input::placeholder {
  color: var(--muted);
}
.error {
  margin: 4px 0 0;
  color: var(--red);
  font-size: 12px;
  overflow-wrap: anywhere;
}
</style>
