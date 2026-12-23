<script setup lang="ts">
defineProps<{ label: string; done?: boolean }>()
const emit = defineEmits<{ toggle: [] }>()
</script>

<template>
  <button type="button" class="check" role="checkbox" :aria-checked="!!done" :aria-label="label" @click.stop="emit('toggle')" @dblclick.stop>
    <span class="box" aria-hidden="true">{{ done ? '✓' : '' }}</span>
  </button>
</template>

<style scoped>
.check {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  min-height: 44px;
  padding: 0;
  background: none;
  border: none;
}
.box {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border: 1px solid var(--muted);
  border-radius: 4px;
  color: var(--bg);
  font-size: 12px;
  font-weight: 700;
}
.check:hover .box {
  border-color: var(--accent);
}
.check[aria-checked='true'] .box {
  background: var(--accent);
  border-color: var(--accent);
}
</style>
