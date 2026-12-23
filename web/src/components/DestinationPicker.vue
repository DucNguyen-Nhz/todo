<script setup lang="ts">
// "to ⌂ Home ▾": a native select under a styled face.
import { computed } from 'vue'
import Icon from './Icon.vue'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { flattenTree, pathOf } from '../utils/tree'

const ui = useUiStore()
const ws = useWorkspacesStore()
const options = computed(() => flattenTree(ws.items).map((r) => ({ id: r.item.id, path: pathOf(ws.items, r.item.id).join(' / ') })))
const value = computed({ get: () => ws.quickAddTarget?.id, set: (id) => (ui.quickAddTo = id ?? null) })
</script>

<template>
  <div v-if="ws.quickAddTarget" class="dest">
    <span class="to">to</span><Icon :name="ws.quickAddTarget.icon ?? 'folder'" :size="16" /><span class="name">{{ ws.quickAddTarget.label }}</span><span class="to" aria-hidden="true">▾</span>
    <select v-model="value" aria-label="Quick add destination">
      <option v-for="o in options" :key="o.id" :value="o.id">{{ o.path }}</option>
    </select>
  </div>
</template>

<style scoped>
.dest {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 0 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 10px;
}
.dest:hover {
  border-color: var(--accent);
}
.dest:focus-within {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}
.to {
  color: var(--muted);
}
.icon {
  color: var(--accent);
}
.name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
select {
  position: absolute;
  inset: 0;
  width: 100%;
  opacity: 0;
  cursor: pointer;
}
option {
  background: var(--overlay);
  color: var(--text);
}
</style>
