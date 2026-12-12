<script setup lang="ts">
// A round Play button in the Member's colour, for playing a whole Album. Round
// like the player bar's: in this app, round buttons play (and the "+" and
// "⋯" beside them match); text buttons are rounded rectangles.
import { Play } from '@lucide/vue'

defineProps<{ label: string }>()
</script>

<template>
  <button
    class="grid size-10 place-items-center phone:size-11 rounded-full bg-member text-on-member hover:opacity-90"
    :aria-label="label"
    :title="label"
  >
    <Play :size="18" fill="currentColor" aria-hidden="true" class="translate-x-px" />
  </button>
</template>
