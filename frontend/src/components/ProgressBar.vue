<script setup lang="ts">
// A thin bar that fills up; it pulses while it isn't known how much there is.
defineProps<{ label: string; share: number | null }>()
</script>

<template>
  <div
    class="h-1.5 overflow-hidden rounded-full bg-line"
    role="progressbar"
    :aria-label="label"
    :aria-valuenow="share === null ? undefined : Math.round(100 * share)"
  >
    <div
      class="h-full rounded-full bg-member transition-[width]"
      :class="{ 'w-1/3 animate-pulse': share === null }"
      :style="share === null ? {} : { width: `${100 * share}%` }"
    />
  </div>
</template>
