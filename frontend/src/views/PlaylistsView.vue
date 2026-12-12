<script setup lang="ts">
// All my Playlists, for a phone's Playlists tab. The sidebar shows them on
// larger screens.
import { ChevronRight, ListMusic, Plus } from '@lucide/vue'
import { ref } from 'vue'
import { RouterLink } from 'vue-router'

import BaseButton from '@/components/BaseButton.vue'
import { listLength, songCount } from '@/music'
import { useAddToPlaylist } from '@/songActions'
import { usePlaylistsStore } from '@/stores/playlists'

const playlists = usePlaylistsStore()
const addToPlaylist = useAddToPlaylist()
const error = ref<string | null>(null)

async function make() {
  error.value = await addToPlaylist(null, [])
}
</script>

<template>
  <div class="flex max-w-[640px] flex-col gap-4 pb-8">
    <div class="flex items-center justify-between gap-4">
      <h1 class="font-display text-3xl leading-none font-bold tracking-tight">Playlists</h1>
      <BaseButton @click="make"><Plus :size="16" aria-hidden="true" /> New playlist</BaseButton>
    </div>
    <p v-if="error || playlists.error" class="text-[15px] text-danger" role="alert">
      {{ error || playlists.error }}
    </p>
    <ul
      v-if="playlists.playlists.length"
      class="overflow-hidden rounded-2xl border border-line bg-panel"
    >
      <li
        v-for="playlist in playlists.playlists"
        :key="playlist.id"
        class="border-line not-last:border-b"
      >
        <RouterLink
          :to="{ name: 'playlist', params: { id: playlist.id } }"
          class="flex min-h-15 items-center gap-3 px-4 py-2 hover:bg-mist"
        >
          <ListMusic :size="20" aria-hidden="true" class="shrink-0 text-member" />
          <span class="min-w-0 flex-1 leading-snug">
            <span class="block truncate font-bold">{{ playlist.name }}</span>
            <span class="block text-sm text-muted">
              {{ songCount(playlist.songs)
              }}{{ playlist.songs ? `, ${listLength(playlist.seconds)}` : '' }}
            </span>
          </span>
          <ChevronRight :size="18" aria-hidden="true" class="shrink-0 text-muted" />
        </RouterLink>
      </li>
    </ul>
    <p v-else class="text-muted">
      No Playlists yet. Make one here, or add a song to a new one from its “⋯”.
    </p>
  </div>
</template>
