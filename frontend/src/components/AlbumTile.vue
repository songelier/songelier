<script setup lang="ts">
// An Album in a grid: artwork with title and artist below. Without artwork it
// shows the album's initial on a soft tint.
defineProps<{ title: string; artist: string; artworkUrl?: string }>()
</script>

<template>
  <figure class="min-w-0">
    <img
      v-if="artworkUrl"
      :src="artworkUrl"
      :alt="`Cover of ${title} by ${artist}`"
      loading="lazy"
      class="aspect-square w-full rounded-md bg-mist object-cover"
    />
    <div
      v-else
      class="grid aspect-square w-full place-items-center rounded-md bg-member-soft font-display text-4xl font-bold text-member"
      role="img"
      :aria-label="`${title} by ${artist}, no artwork`"
    >
      {{ title.charAt(0) }}
    </div>
    <figcaption class="flex flex-col pt-2 text-sm leading-snug">
      <strong class="truncate">{{ title }}</strong>
      <span class="truncate text-muted">{{ artist }}</span>
    </figcaption>
  </figure>
</template>
