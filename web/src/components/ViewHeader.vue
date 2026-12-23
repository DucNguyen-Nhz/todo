<script setup lang="ts">
import Icon, { type IconName } from './Icon.vue'

defineProps<{ icon: IconName; title: string; subtitle?: string }>()
</script>

<template>
  <div class="view-header">
    <div :class="['heading', { 'heading--long': (subtitle?.length ?? 0) > 80 }]">
      <slot name="tile"><span class="tile"><Icon :name="icon" :size="22" /></span></slot>
      <div class="text">
        <h1>{{ title }}</h1>
        <span v-if="subtitle" class="subtitle">{{ subtitle }}</span>
      </div>
    </div>
    <div class="actions"><slot /></div>
  </div>
</template>

<style scoped>
.view-header,
.heading,
.actions {
  display: flex;
  align-items: center;
  gap: 8px 12px;
}
.view-header {
  flex: none;
  flex-wrap: wrap;
  justify-content: space-between;
}
.heading,
.text {
  min-width: 0;
}
.heading {
  flex: 1 1 240px;
}
.heading--long {
  flex-basis: min(440px, 100%);
}
.actions {
  flex-wrap: wrap;
}
.heading :deep(.tile) {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background: var(--cursor);
  color: var(--accent);
}
h1 {
  margin: 0;
  font-size: 22px;
  line-height: 30px;
  overflow-wrap: anywhere;
}
.subtitle {
  color: var(--muted);
}
</style>
