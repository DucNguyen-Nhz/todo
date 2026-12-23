<script setup lang="ts">
import { onMounted, ref } from 'vue'

defineProps<{ title: string; detail?: string }>()
const emit = defineEmits<{ yes: []; no: [] }>()
const noBtn = ref<HTMLButtonElement | null>(null)
onMounted(() => noBtn.value?.focus())
</script>

<template>
  <div class="backdrop" @click.self="emit('no')">
    <div class="dialog" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" :aria-describedby="detail ? 'confirm-detail' : undefined">
      <p id="confirm-title" class="title">{{ title }}</p>
      <p v-if="detail" id="confirm-detail" class="detail">{{ detail }}</p>
      <div class="actions">
        <button type="button" class="yes" @click="emit('yes')">[y] yes</button>
        <button ref="noBtn" type="button" class="no" @click="emit('no')">[n] no</button>
      </div>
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
  border: 1px solid var(--red);
  border-radius: 8px;
  padding: 14px 20px;
  background: var(--overlay);
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  max-width: 560px;
  text-align: center;
}
.title {
  margin: 0;
  font-weight: 700;
}
.detail {
  margin: 0;
  color: var(--muted);
}
.actions {
  display: flex;
  gap: 16px;
  margin-top: 4px;
}
.actions button {
  background: none;
  border: 1px solid transparent;
  border-radius: 4px;
  padding: 6px 10px;
  min-height: 44px;
}
.yes {
  color: var(--red);
  font-weight: 700;
}
.no {
  color: var(--muted);
}
.actions button:hover {
  border-color: var(--border);
}
</style>
