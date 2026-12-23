<script setup lang="ts">
import DestinationPicker from './DestinationPicker.vue'
import Icon from './Icon.vue'
import WorkspacePane from './WorkspacePane.vue'
import { useCommands } from '../composables/useCommands'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { viewHash } from '../utils/view'

const ui = useUiStore()
const ws = useWorkspacesStore()
const cmd = useCommands()

const NAV = [
  { view: 'summary', label: 'Summary', key: '1' },
  { view: 'tracker', label: 'Tracker', key: '2' },
] as const
</script>

<template>
  <div class="sidebar">
    <button type="button" class="add" :disabled="!ws.opened" @click="cmd.toggleQuickAdd(true)">
      <Icon name="plus" /><span class="grow">Quick add</span><kbd class="key key--on-accent">A</kbd>
    </button>
    <DestinationPicker class="pick" />

    <nav aria-label="Views" class="views">
      <h2 class="caption">Views</h2>
      <a
        v-for="n in NAV"
        :key="n.view"
        :href="viewHash(n.view)"
        class="nav"
        :aria-current="ui.view === n.view ? 'page' : undefined"
        @click.exact.prevent="cmd.showView(n.view)"
      >
        <Icon :name="n.view" /><span class="grow">{{ n.label }}</span><kbd class="key">{{ n.key }}</kbd>
      </a>
    </nav>

    <WorkspacePane class="workspaces" />
  </div>
</template>

<style scoped>
.sidebar {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-height: 0;
  padding: 16px 12px;
  border-right: 1px solid var(--cursor);
}
.grow {
  flex: 1;
  text-align: left;
}
.add,
.nav {
  flex: none;
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  padding: 0 12px;
}
.add {
  background: var(--accent);
  border: none;
  border-radius: 10px;
  color: var(--bg);
  font-weight: 600;
}
.add:hover:not(:disabled) {
  background: var(--accent-hi);
}
.add:disabled {
  opacity: 0.5;
  cursor: default;
}
.key--on-accent {
  color: var(--bg);
  border-color: rgb(30 30 46 / 0.5);
}
.pick {
  flex: none;
}
.views {
  flex: none;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.views .caption {
  margin: 8px 12px 4px;
}
.nav {
  border-radius: 8px;
  color: inherit;
  text-decoration: none;
}
.nav:hover {
  background: var(--hover);
}
.nav[aria-current] {
  background: var(--cursor);
  color: var(--accent);
  font-weight: 600;
}
.workspaces {
  flex: 1;
  margin-top: 8px;
}
</style>
