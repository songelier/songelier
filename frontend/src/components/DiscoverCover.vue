<script setup lang="ts">
// The cover of an Album Discover found, or its first letter when it has none.
import { type DiscoverAlbum, discoverCoverUrl } from '@/discover'
import { coverMissing, isCoverMissing } from '@/music'

defineProps<{ album: DiscoverAlbum }>()
</script>

<template>
  <img
    v-if="!isCoverMissing(discoverCoverUrl(album))"
    :src="discoverCoverUrl(album)"
    :alt="`Cover of ${album.title} by ${album.artist}`"
    loading="lazy"
    class="aspect-square w-full rounded-md bg-mist object-cover"
    @error="coverMissing(discoverCoverUrl(album))"
  />
  <div
    v-else
    class="grid aspect-square w-full place-items-center rounded-md bg-member-soft font-display text-4xl font-bold text-member"
    role="img"
    :aria-label="`${album.title} by ${album.artist}, no cover`"
  >
    {{ album.title.charAt(0) }}
  </div>
</template>
