<script setup lang="ts">
import { onMounted, ref } from 'vue'
import DestinationPicker from './DestinationPicker.vue'
import QuickAddInput from './QuickAddInput.vue'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'

const emit = defineEmits<{ close: [] }>()
const ui = useUiStore()
const ws = useWorkspacesStore()
const field = ref<InstanceType<typeof QuickAddInput> | null>(null)
onMounted(() => field.value?.focus())

function added() {
  ui.toast('success', `✓ Added to ${ws.quickAddTarget?.label}`)
  emit('close')
}
</script>

<template>
  <div class="backdrop" @click.self="emit('close')">
    <div class="panel" role="dialog" aria-modal="true" aria-label="Quick add">
      <QuickAddInput v-if="ws.quickAddTarget" ref="field" :workspace="ws.quickAddTarget" @added="added" />
      <p v-else class="empty">Create a workspace first.</p>
      <div class="foot"><DestinationPicker /><span><kbd class="key">↵</kbd> add · <kbd class="key">Esc</kbd> close</span></div>
    </div>
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 20;
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: min(96px, 10vh) 16px 16px;
  background: rgb(17 17 27 / 0.66);
}
.panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: 100%;
  max-width: 680px;
  padding: 16px;
  background: var(--overlay);
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: 0 24px 60px rgb(0 0 0 / 0.5);
}
.foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--muted);
  font-size: 12px;
}
.foot .dest {
  min-width: 200px;
  color: var(--text);
  font-size: 14px;
}
</style>
