<script setup lang="ts">
defineProps<{ title: string; value: string | number; caption: string; color?: string }>()
</script>

<template>
  <section class="card stat">
    <h2>{{ title }}</h2>
    <b :style="{ color }">{{ value }}</b>
    <small>{{ caption }}</small>
  </section>
</template>
