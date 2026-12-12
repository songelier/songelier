<script setup lang="ts">
// A small ring that fills as work gets done. Without a total yet (such as
// while a zip unpacks) a quarter of it turns instead.
import { computed } from 'vue'

const props = withDefaults(defineProps<{ done: number; total: number; size?: number }>(), {
  size: 20,
})

const RADIUS = 8
const CIRCUMFERENCE = 2 * Math.PI * RADIUS
const filled = computed(() =>
  props.total ? Math.min(props.done / props.total, 1) * CIRCUMFERENCE : CIRCUMFERENCE / 4,
)
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 20 20"
    aria-hidden="true"
    :class="{ 'motion-safe:animate-spin': !total }"
  >
    <circle cx="10" cy="10" :r="RADIUS" fill="none" stroke-width="2.5" class="stroke-line" />
    <circle
      cx="10"
      cy="10"
      :r="RADIUS"
      fill="none"
      stroke-width="2.5"
      stroke-linecap="round"
      class="stroke-member transition-[stroke-dasharray] duration-500"
      :stroke-dasharray="`${filled} ${CIRCUMFERENCE}`"
      transform="rotate(-90 10 10)"
    />
  </svg>
</template>
