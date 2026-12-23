<script setup lang="ts">
// A view of the open workspace plus the details column.
import DetailsPane from './DetailsPane.vue'
import { useUiStore } from '../stores/ui'

const ui = useUiStore()
</script>

<template>
  <div class="layout">
    <div class="scroller"><div class="view"><slot /></div></div>
    <DetailsPane v-if="ui.detailsShown" class="aside" />
  </div>
</template>

<style scoped>
.layout {
  position: relative;
  display: flex;
  height: 100%;
}
.scroller {
  position: relative; /* contains absolutely placed .sr-only text, which would stretch <main> */
  flex: 1;
  min-width: 0;
  overflow: auto;
}
.aside {
  flex: 0 0 clamp(320px, 26vw, 380px);
}
/* No room for a third column: the details slide over the view. */
@media (max-width: 1099px) {
  .aside {
    position: absolute;
    inset: 0 0 0 auto;
    width: min(360px, 100%);
    box-shadow: -12px 0 40px rgb(0 0 0 / 0.4);
  }
}
</style>
