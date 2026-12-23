<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ rows: { label: string; count: number }[]; color: string }>()
const sorted = computed(() => props.rows.filter((r) => r.count > 0).sort((a, b) => b.count - a.count))
</script>

<template>
  <dl class="bars">
    <template v-for="r in sorted" :key="r.label">
      <dt :title="r.label">{{ r.label }}</dt>
      <dd class="bar" :style="{ background: color, width: `${(r.count / sorted[0]!.count) * 100}%` }" aria-hidden="true" />
      <dd>{{ r.count }}</dd>
    </template>
  </dl>
</template>
