<script setup lang="ts">
import { useUiStore } from '../stores/ui'

const ui = useUiStore()
</script>

<template>
  <div class="toasts" role="status" aria-live="polite">
    <div v-for="t in ui.toasts" :key="t.id" class="toast" :class="`toast--${t.kind}`">
      <div class="body">
        <span class="title">{{ t.title }}</span>
        <span v-if="t.detail" class="detail">{{ t.detail }}</span>
      </div>
      <button type="button" class="close" aria-label="Dismiss notification" @click="ui.dismissToast(t.id)">×</button>
    </div>
  </div>
</template>

<style scoped>
.toasts {
  position: fixed;
  /* centred: the right side holds the buttons of the details column */
  left: 50%;
  transform: translateX(-50%);
  bottom: 64px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  z-index: 30;
  width: max-content;
  max-width: calc(100vw - 48px);
  pointer-events: none;
}
.toast {
  pointer-events: auto;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 8px 8px 14px;
  background: var(--overlay);
}
.toast--error {
  border-color: var(--red);
}
.toast--error .title {
  color: var(--red);
  font-weight: 700;
}
.toast--success {
  border-color: var(--green);
  color: var(--green);
}
.toast--info {
  border-color: var(--accent);
}
.body {
  display: flex;
  flex-direction: column;
}
.detail {
  color: var(--muted);
}
.close {
  background: none;
  border: none;
  color: var(--muted);
  padding: 0 6px;
  line-height: inherit;
}
.close:hover {
  color: var(--text);
}
</style>
