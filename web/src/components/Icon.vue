<script setup lang="ts">
const PATHS = {
  plus: 'M12 5v14M5 12h14',
  search: 'M18 11a7 7 0 1 1-14 0 7 7 0 0 1 14 0zM21 21l-4.35-4.35',
  home: 'M3 10.5 12 3l9 7.5M5 9.5V20h14V9.5M10 20v-6h4v6',
  heart: 'M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z',
  code: 'M16 18l6-6-6-6M8 6l-6 6 6 6',
  people: 'M12.5 8a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0zM2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6M16 4.5a3.5 3.5 0 0 1 0 7M18 14.5c2.2.6 3.5 2.6 3.5 5.5',
  star: 'M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z',
  book: 'M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 21H20v-3',
  cart: 'M2 3h3l2.6 12h10.8L21 7H6M9 20h.01M17 20h.01',
  folder: 'M3 6a1 1 0 0 1 1-1h5l2 3h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z',
  important: 'M12 2l3.1 6.6 6.9.7-5.2 4.7L18.2 21 12 17.5 5.8 21l1.4-7L2 9.3l6.9-.7z',
  todo: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0zM8 12.5l3 3 5-6',
  chevron: 'M6 9l6 6 6-6',
  summary: 'M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z',
  tracker: 'M22 12h-4l-3 9L9 3l-3 9H2',
  list: 'M9 6h12M9 12h12M9 18h12M4.5 6h.01M4.5 12h.01M4.5 18h.01',
  board: 'M3 3h18v18H3zM9 3v18M15 3v18',
  matrix: 'M3 3h18v18H3zM12 3v18M3 12h18',
} as const
export type IconName = keyof typeof PATHS

withDefaults(defineProps<{ name: IconName; size?: number; filled?: boolean }>(), { size: 18 })
</script>

<template>
  <svg
    class="icon"
    aria-hidden="true"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    :fill="filled ? 'currentColor' : 'none'"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="round"
    stroke-linejoin="round"
  >
    <path :d="PATHS[name]" />
  </svg>
</template>

<style scoped>
.icon {
  flex: none;
}
</style>
