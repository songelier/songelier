<script setup lang="ts">
// Songs on a phone, two lines each, where a desktop has SongTable: a tap
// plays, and "⋯" (or a long press, where the browser tells of one) opens the
// song's actions. Presentational, like SongTable: the parent owns the songs
// and the actions, which work on the selected song.
import { Check, Ellipsis, Heart, HeartCrack, Plus, Star, Volume2 } from '@lucide/vue'
import { nextTick, ref } from 'vue'

import ActionSheet from './ActionSheet.vue'
import type { MenuItem } from './MenuButton.vue'
import { formatDuration, rowKey, type SongRow } from '@/music'
import type { SelectGesture } from '@/selection'

const props = defineProps<{
  songs: SongRow[]
  playingId?: string
  /** Collection view: whether each song is in my Library, or a "+" to add it. */
  collection?: boolean
  /** One Album's songs: with their track numbers, and without the Album. */
  album?: boolean
  /** Leave out the artist too, where it's the same for the whole Album. */
  hideArtist?: boolean
  /** The actions on the selected song. */
  menu: MenuItem[]
}>()
const emit = defineEmits<{
  play: [key: string]
  select: [key: string, gesture: SelectGesture]
  addToLibrary: [id: string]
}>()

const open = ref<{ song: SongRow; button: HTMLElement } | null>(null)

async function openMenu(song: SongRow, event: Event) {
  const row = (event.currentTarget as HTMLElement).closest('li')!
  emit('select', rowKey(song), { toggle: false, range: false })
  await nextTick() // the parent's actions are for this song now
  open.value = { song, button: row.querySelector<HTMLElement>('.actions')! }
}

function close() {
  open.value?.button.focus()
  open.value = null
}

function about(song: SongRow) {
  return [props.hideArtist ? '' : song.artist, props.album ? '' : song.album]
    .filter(Boolean)
    .join(' — ')
}
</script>

<template>
  <div>
    <ul aria-label="Songs">
      <li
        v-for="song in songs"
        :key="rowKey(song)"
        class="flex items-center border-b border-line pr-1 last:border-b-0"
        @contextmenu.prevent="openMenu(song, $event)"
      >
        <button
          class="flex min-h-14 min-w-0 flex-1 items-center gap-3 py-2 pl-4 text-left active:bg-mist"
          @click="emit('play', rowKey(song))"
        >
          <span v-if="album" class="w-6 shrink-0 text-center text-sm text-muted tabular-nums">{{
            song.trackNumber ?? ''
          }}</span>
          <span class="min-w-0 flex-1 leading-snug">
            <span
              class="flex items-center gap-1.5"
              :class="{ 'font-bold text-member': song.id === playingId }"
            >
              <Volume2
                v-if="song.id === playingId"
                :size="15"
                aria-label="Playing"
                class="shrink-0"
              />
              <span class="truncate">{{ song.title }}</span>
            </span>
            <span v-if="about(song)" class="block truncate text-sm text-muted">{{
              about(song)
            }}</span>
          </span>
          <span class="flex shrink-0 flex-col items-end gap-1 text-[13px] text-muted tabular-nums">
            {{ formatDuration(song.seconds) }}
            <span v-if="song.rating || song.mark" class="flex items-center gap-1">
              <Heart
                v-if="song.mark === 'loved'"
                :size="11"
                fill="currentColor"
                class="text-member"
                aria-label="Loved"
              />
              <HeartCrack v-else-if="song.mark" :size="11" aria-label="Disliked" />
              <span
                v-if="song.rating"
                class="flex items-center gap-0.5"
                role="img"
                :aria-label="`${song.rating} of 5 stars`"
              >
                {{ song.rating }}
                <Star :size="11" fill="currentColor" class="text-member" aria-hidden="true" />
              </span>
            </span>
          </span>
        </button>
        <template v-if="collection">
          <span
            v-if="song.inLibrary"
            class="grid h-11 w-9 shrink-0 place-items-center text-muted"
            role="img"
            aria-label="In my Library"
          >
            <Check :size="18" aria-hidden="true" />
          </span>
          <button
            v-else
            class="grid h-11 w-9 shrink-0 place-items-center text-member"
            :aria-label="`Add ${song.title} to my Library`"
            @click="emit('addToLibrary', song.id)"
          >
            <Plus :size="20" aria-hidden="true" />
          </button>
        </template>
        <button
          class="actions grid size-11 shrink-0 place-items-center text-muted"
          :aria-label="`Actions for ${song.title}`"
          aria-haspopup="dialog"
          @click="openMenu(song, $event)"
        >
          <Ellipsis :size="20" aria-hidden="true" />
        </button>
      </li>
    </ul>
    <ActionSheet v-if="open" :items="menu" :label="open.song.title" @close="close" />
  </div>
</template>
