<script setup lang="ts">
// Header shared by the open workspace's views: icon, title, counts and the List / Board / Matrix switch.
import { computed, ref } from 'vue'
import Icon from './Icon.vue'
import ViewHeader from './ViewHeader.vue'
import { WORKSPACE_ICONS, type WorkspaceIcon } from '../api/types'
import { useCommands } from '../composables/useCommands'
import { useTodosStore } from '../stores/todos'
import { useUiStore } from '../stores/ui'
import { useWorkspacesStore } from '../stores/workspaces'
import { formatEffort } from '../utils/date'
import { WORKSPACE_VIEWS } from '../utils/view'

const props = defineProps<{ suffix?: string; text?: string }>()
const ui = useUiStore()
const ws = useWorkspacesStore()
const todos = useTodosStore()
const cmd = useCommands()

const icon = computed(() => ws.opened?.icon ?? 'folder')
const title = computed(() => (ws.opened ? ws.opened.label + (props.suffix ?? '') : 'No workspace'))
const subtitle = computed(() => {
  if (props.text || !ws.opened) return props.text
  const effort = todos.open.reduce((sum, t) => sum + (t.effort ?? 0), 0)
  const parts = [...ws.openPath.slice(0, -1), `${todos.open.length} open`]
  if (effort) parts.push(`~${formatEffort(effort)} estimated`)
  return parts.join(' · ')
})
const label = (v: string) => v[0]!.toUpperCase() + v.slice(1)

const picking = ref(false)
function pick(name: WorkspaceIcon) {
  picking.value = false
  if (ws.opened) void cmd.setIcon(ws.opened.id, name)
}
</script>

<template>
  <ViewHeader :icon="icon" :title="title" :subtitle="subtitle">
    <template v-if="ws.opened" #tile>
      <div class="picker" @keydown.esc.stop="picking = false">
        <button type="button" class="tile" aria-label="Change workspace icon" :aria-expanded="picking" @click="picking = !picking"><Icon :name="icon" :size="22" /></button>
        <div v-if="picking" class="menu">
          <button v-for="i in WORKSPACE_ICONS" :key="i" type="button" :aria-label="i" :aria-pressed="i === icon" @click="pick(i)"><Icon :name="i" /></button>
        </div>
      </div>
    </template>
    <div class="segmented" role="group" aria-label="View">
      <button v-for="v in WORKSPACE_VIEWS" :key="v" type="button" :aria-pressed="ui.view === v" @click="cmd.showView(v)">
        <Icon :name="v" :size="16" />{{ label(v) }}
      </button>
    </div>
    <slot />
  </ViewHeader>
</template>

<style scoped>
.picker {
  position: relative;
}
.tile {
  border: none;
}
.tile:hover {
  color: var(--accent-hi);
}
.menu {
  position: absolute;
  z-index: 5;
  top: 46px;
  left: 0;
  display: grid;
  grid-template-columns: repeat(4, 44px);
  padding: 4px;
  background: var(--overlay);
  border: 1px solid var(--border);
  border-radius: 10px;
  box-shadow: 0 12px 30px rgb(0 0 0 / 0.5);
}
.menu button {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 44px;
  background: none;
  border: none;
  border-radius: 8px;
  color: var(--muted);
}
.menu button:hover,
.menu button[aria-pressed='true'] {
  background: var(--cursor);
  color: var(--accent);
}
</style>
