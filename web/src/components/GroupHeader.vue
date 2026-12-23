<script setup lang="ts">
import Icon from './Icon.vue'

defineProps<{ title: string; count: number; color: string; open: boolean }>()
const emit = defineEmits<{ toggle: [] }>()
</script>

<template>
  <button type="button" class="group" :aria-expanded="open" :style="{ color }" @click="emit('toggle')">
    <Icon name="chevron" :size="16" :class="{ closed: !open }" />{{ title }}<span class="count">{{ count }}</span>
  </button>
</template>

<style scoped>
.group {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  min-height: 44px;
  padding: 0 4px;
  background: none;
  border: none;
  font-size: 13px;
  font-weight: 600;
  text-align: left;
}
.count {
  color: var(--muted);
  font-weight: 400;
}
.icon {
  transition: transform 0.15s;
}
.closed {
  transform: rotate(-90deg);
}
@media (prefers-reduced-motion: reduce) {
  .icon {
    transition: none;
  }
}
</style>
