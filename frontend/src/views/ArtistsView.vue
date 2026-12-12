<script setup lang="ts">
// The album artists of My Library or the Collection, "Compilations" among
// them as in desktop music players, each leading to everything by them.
import { computed, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import BrowseFrame from '@/components/BrowseFrame.vue'
import { cameBack } from '@/keepPlace'
import { songCount } from '@/music'
import {
  type Scope,
  searchOf,
  useCollectionArtistsStore,
  useLibraryArtistsStore,
} from '@/stores/browse'

const props = defineProps<{ scope: Scope }>()
const artists =
  props.scope === 'collection' ? useCollectionArtistsStore() : useLibraryArtistsStore()
const route = useRoute()
const search = computed(() => searchOf(route.query))
// Going back returns to where the list was left, which takes the artists it had.
let keep = artists.loaded && cameBack(route.fullPath) && (artists.filter.q ?? '') === search.value
watch(
  search,
  (q) => {
    if (!keep) artists.load({ q: q || undefined })
    keep = false
  },
  { immediate: true },
)

const status = computed(() => {
  if (artists.error) return artists.error
  if (!artists.loaded) return 'Loading…'
  return `${artists.total.toLocaleString()} ${artists.total === 1 ? 'artist' : 'artists'}`
})
</script>

<template>
  <BrowseFrame
    :scope="scope"
    :empty="artists.loaded && artists.total === 0"
    :has-more="artists.hasMore"
    :status="status"
    :status-is-error="!!artists.error"
    @more="artists.loadMore"
  >
    <template #empty>
      <p v-if="search" class="font-display text-xl font-[650]">No artists match “{{ search }}”</p>
      <p v-else class="font-display text-xl font-[650]">No artists yet</p>
    </template>
    <ul>
      <li v-for="artist in artists.rows" :key="artist.key" class="odd:bg-panel even:bg-stripe">
        <RouterLink
          :to="{ name: `${scope}-artist`, params: { artist: artist.key } }"
          class="flex items-baseline gap-4 px-5 py-2.5 hover:bg-mist phone:px-4 phone:py-3"
        >
          <span class="truncate font-semibold">{{ artist.name || 'Unknown Artist' }}</span>
          <span class="ml-auto shrink-0 text-sm text-muted">
            {{ artist.albums }} {{ artist.albums === 1 ? 'Album' : 'Albums' }},
            {{ songCount(artist.songs) }}
          </span>
        </RouterLink>
      </li>
    </ul>
  </BrowseFrame>
</template>
