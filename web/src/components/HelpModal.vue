<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { KEY_HELP } from '../composables/useKeymap'

const emit = defineEmits<{ close: [] }>()
const closeBtn = ref<HTMLButtonElement | null>(null)
onMounted(() => closeBtn.value?.focus())
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="dialog" role="dialog" aria-modal="true" aria-labelledby="help-title">
      <h2 id="help-title" class="legend">Keys</h2>
      <dl class="grid">
        <div v-for="b in KEY_HELP" :key="b.desc" class="item">
          <dt><kbd>{{ b.keys.join(b.keys.length > 2 ? ' ' : ' / ') }}</kbd></dt>
          <dd>{{ b.desc }}</dd>
        </div>
      </dl>
      <p class="foot">
        Due: YYYY-MM-DD, today, tomorrow, +3d, +2w · Effort: 30m, 1h, 1h30m · Recur: 1d, 2w, 1m, 1y
      </p>
      <button ref="closeBtn" type="button" class="close link-btn" aria-label="Close help" @click="emit('close')">esc</button>
    </div>
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  background: rgb(17 17 27 / 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  z-index: 20;
}
.dialog {
  position: relative;
  border: 1px solid var(--accent);
  border-radius: 8px;
  padding: 20px 18px 12px;
  background: var(--overlay);
  max-width: 680px;
  width: 100%;
}
.legend {
  position: absolute;
  top: -12px;
  left: 12px;
  margin: 0;
  background: var(--overlay);
  padding: 0 6px;
  color: var(--accent);
  font-size: 14px;
  font-weight: 700;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  column-gap: 28px;
  margin: 0;
}
.item {
  display: grid;
  grid-template-columns: 9ch 1fr;
  gap: 1ch;
  white-space: pre;
}
dd {
  margin: 0;
}
.foot {
  margin: 12px 0 0;
  color: var(--dim);
  font-size: 12px;
}
.close {
  position: absolute;
  top: 4px;
  right: 6px;
  color: var(--muted);
}
</style>
