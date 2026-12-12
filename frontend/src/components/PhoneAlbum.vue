<script setup lang="ts">
// One Album's page on a phone: the cover beside what it is and who made it,
// its actions, and its songs. AlbumBlocks puts the Album together and passes
// the actions on.
import { Check, Plus } from '@lucide/vue'
import { RouterLink, type RouteLocationRaw } from 'vue-router'

import MenuButton, { type MenuItem } from './MenuButton.vue'
import PlayButton from './PlayButton.vue'
import SongList from './SongList.vue'
import { artworkUrl, songCount, type SongRow } from '@/music'
import type { SelectGesture } from '@/selection'

defineProps<{
  album: {
    title: string
    artist: string
    cover?: SongRow
    details: string[]
    showArtists: boolean
    discs: { disc: number; label: string; songs: SongRow[] }[]
    missing: number
    menu: MenuItem[]
  }
  artistPage: RouteLocationRaw
  collection?: boolean
  playingId?: string
  songMenu: MenuItem[]
}>()
const emit = defineEmits<{
  playAlbum: []
  addAlbum: []
  play: [id: string]
  select: [id: string, gesture: SelectGesture]
  addToLibrary: [id: string]
}>()
</script>

<template>
  <article :aria-label="`${album.title} by ${album.artist}`">
    <div class="flex items-center gap-4 p-4">
      <img
        v-if="album.cover"
        :src="artworkUrl(album.cover, 'medium')"
        alt=""
        class="size-32 shrink-0 rounded-md bg-mist object-cover shadow-sm"
      />
      <div
        v-else
        class="grid size-32 shrink-0 place-items-center rounded-md bg-member-soft font-display text-5xl font-bold text-member"
        aria-hidden="true"
      >
        {{ album.title.charAt(0) }}
      </div>
      <div class="min-w-0 flex-1">
        <h1 class="line-clamp-3 font-display text-xl leading-tight font-bold break-words">
          {{ album.title }}
        </h1>
        <RouterLink :to="artistPage" class="flex min-h-11 items-center break-words text-member">{{
          album.artist
        }}</RouterLink>
        <p v-for="line in album.details" :key="line" class="text-sm leading-snug text-muted">
          {{ line }}
        </p>
      </div>
    </div>
    <div class="flex items-center gap-2 border-b border-line px-4 pb-4">
      <PlayButton :label="`Play ${album.title}`" @click="emit('playAlbum')" />
      <template v-if="collection">
        <button
          v-if="album.missing"
          class="grid size-11 place-items-center rounded-full border border-line text-member"
          :aria-label="`Add ${album.title} to my Library`"
          :title="`Add the ${songCount(album.missing)} not in my Library yet`"
          @click="emit('addAlbum')"
        >
          <Plus :size="20" :stroke-width="2.5" aria-hidden="true" />
        </button>
        <span
          v-else
          class="grid size-11 place-items-center rounded-full border border-line text-muted"
          role="img"
          :aria-label="`${album.title} is in my Library`"
        >
          <Check :size="20" :stroke-width="2.5" aria-hidden="true" />
        </span>
      </template>
      <MenuButton :label="`More for ${album.title}`" :items="album.menu" />
    </div>
    <template v-for="part in album.discs" :key="part.disc">
      <h2
        v-if="part.label"
        class="border-b border-line px-4 pt-4 pb-1.5 text-sm font-bold text-muted"
      >
        {{ part.label }}
      </h2>
      <SongList
        :songs="part.songs"
        album
        :hide-artist="!album.showArtists"
        :collection="collection"
        :playing-id="playingId"
        :menu="songMenu"
        @play="(id) => emit('play', id)"
        @select="(id, gesture) => emit('select', id, gesture)"
        @add-to-library="(id) => emit('addToLibrary', id)"
      />
    </template>
  </article>
</template>
