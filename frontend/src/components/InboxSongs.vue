<script setup lang="ts">
// The Inbox as one list of songs, where InboxAlbums shows it Album by Album:
// for songs that their tags split over several Albums, which are easiest to
// select and put right here. The same gestures: click to select, double-click
// to edit. Presentational: the parent owns the order, the selection and the
// actions.
import { TriangleAlert } from '@lucide/vue'
import { computed } from 'vue'

import { type InboxSong, type InboxSort, type InboxSortKey, songName } from '@/inboxSongs'
import { formatDuration } from '@/music'
import { isPhone } from '@/phone'
import { gestureOf, type SelectGesture } from '@/selection'

const props = defineProps<{
  songs: InboxSong[]
  sort: InboxSort
  selectedIds: Set<string>
  /** Songs on their way to the Collection. */
  adding?: Set<number>
}>()
const emit = defineEmits<{
  sort: [key: InboxSortKey]
  select: [id: string, gesture: SelectGesture]
  edit: [ids: number[]]
}>()

const COLUMNS: { key: InboxSortKey; label: string; numeric?: boolean; width?: string }[] = [
  { key: 'title', label: 'Name' },
  { key: 'track_number', label: 'Track', numeric: true, width: 'w-18' },
  { key: 'seconds', label: 'Time', numeric: true, width: 'w-18' },
  { key: 'artist', label: 'Artist' },
  { key: 'album', label: 'Album' },
  { key: 'albumArtist', label: 'Album artist' },
]

const rows = computed(() =>
  props.songs.map(({ track, albumArtist, heldBack }) => ({
    id: String(track.id),
    track,
    albumArtist,
    about: [track.artist, track.album].filter(Boolean).join(' — '),
    warnings: track.warnings.join(', '),
    note: props.adding?.has(track.id) ? 'Adding…' : heldBack,
  })),
)
// Only when some song has something to tell, to leave the rest the room.
const showNotes = computed(() => rows.value.some((row) => row.warnings || row.note))

function ariaSort(key: InboxSortKey) {
  if (props.sort.key !== key) return 'none'
  return props.sort.descending ? 'descending' : 'ascending'
}
</script>

<template>
  <!-- Clipped to the corners of the panel it's in. Not hidden, which would keep
       the column headers from staying in view. -->
  <div class="overflow-clip rounded-[inherit]">
    <table class="song-rows w-full table-fixed border-collapse text-sm select-none">
      <template v-if="!isPhone">
        <colgroup>
          <col v-for="c in COLUMNS" :key="c.key" :class="c.width" />
          <col v-if="showNotes" />
        </colgroup>
        <thead>
          <tr>
            <th
              v-for="c in COLUMNS"
              :key="c.key"
              :aria-sort="ariaSort(c.key)"
              :class="{ numeric: c.numeric }"
            >
              <button class="sort-button" @click="emit('sort', c.key)">
                {{ c.label }}
                <span v-if="sort.key === c.key" aria-hidden="true">{{
                  sort.descending ? '▾' : '▴'
                }}</span>
              </button>
            </th>
            <th v-if="showNotes">Notes</th>
          </tr>
        </thead>
      </template>
      <tbody>
        <tr
          v-for="row in rows"
          :key="row.id"
          :class="{ selected: selectedIds.has(row.id) }"
          @mousedown="$event.shiftKey && $event.preventDefault()"
          @click="emit('select', row.id, gestureOf($event))"
          @dblclick="emit('edit', [row.track.id])"
        >
          <template v-if="isPhone">
            <td class="title">
              <div class="flex flex-col py-2 leading-snug">
                <span class="truncate text-base" :class="{ 'text-muted': !row.track.title }">
                  {{ songName(row.track) }}
                </span>
                <span v-if="row.about" class="muted-cell truncate">{{ row.about }}</span>
                <span v-if="row.warnings" class="truncate text-warning">{{ row.warnings }}</span>
                <span v-if="row.note" class="muted-cell truncate">{{ row.note }}</span>
              </div>
            </td>
            <td class="numeric muted-cell w-16">{{ formatDuration(row.track.seconds) }}</td>
          </template>
          <template v-else>
            <td class="title" :class="{ 'muted-cell': !row.track.title }">
              {{ songName(row.track) }}
            </td>
            <td class="numeric">{{ row.track.track_number ?? '' }}</td>
            <td class="numeric">{{ formatDuration(row.track.seconds) }}</td>
            <td>{{ row.track.artist }}</td>
            <td>{{ row.track.album }}</td>
            <td>{{ row.albumArtist }}</td>
            <td v-if="showNotes" :title="[row.warnings, row.note].filter(Boolean).join('. ')">
              <span v-if="row.warnings" class="mr-2 text-warning">
                <TriangleAlert :size="14" class="mr-1 inline align-[-2px]" aria-hidden="true" />{{
                  row.warnings
                }}
              </span>
              <span class="muted-cell">{{ row.note }}</span>
            </td>
          </template>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
/* Column headers stay at the very top: the page that scrolls has a padding of
   18px there (App.vue), where rows would show above them. */
.song-rows thead th {
  top: -18px;
}
</style>
