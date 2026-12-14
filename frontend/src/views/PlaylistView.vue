<script setup lang="ts">
// One of my Playlists: its songs in its own order, played from any of them,
// reordered by dragging (or Move up and Move down, for the keyboard), renamed
// and deleted. Songs dragged here from another list are added where they're
// dropped. Every song in it is in my Library, so ratings can be changed here.
// The actions on selected songs are in each row's menu and the bar's.
// Sorting by a column or searching changes the view, not the Playlist; the
// "#" column goes back to its own order, the only one songs can be dragged
// into place in.
import { ArrowUpDown, Ellipsis } from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import BaseButton from '@/components/BaseButton.vue'
import BrowseFrame from '@/components/BrowseFrame.vue'
import MenuButton from '@/components/MenuButton.vue'
import PlayButton from '@/components/PlayButton.vue'
import SearchField from '@/components/SearchField.vue'
import SongList from '@/components/SongList.vue'
import SongTable from '@/components/SongTable.vue'
import { sortMenu } from '@/columns'
import { carriesSongs, droppedSongs, startDrag } from '@/dragSongs'
import {
  artistKeyOf,
  listLength,
  type Mark,
  rowKey,
  songCount,
  type ViewSort,
  type ViewSortKey,
} from '@/music'
import { isPhone } from '@/phone'
import { matchesSearch, sortedView } from '@/playlistView'
import { useSelection } from '@/selection'
import { songActions, useAddToPlaylist } from '@/songActions'
import { usePlayerStore } from '@/stores/player'
import { usePlaylistsStore } from '@/stores/playlists'
import { usePreferencesStore } from '@/stores/preferences'
import { useLibraryStore } from '@/stores/trackList'

const props = defineProps<{
  id: number
  /** Just made: start by naming it. */
  rename?: boolean
  /** Start by asking whether to delete it, as the sidebar's menu does. */
  confirmDelete?: boolean
}>()

const router = useRouter()
const playlists = usePlaylistsStore()
// Every Playlist shares one choice of columns.
const preferences = usePreferencesStore()
const player = usePlayerStore()

const playlist = computed(() => (playlists.open?.id === props.id ? playlists.open : null))
const rows = computed(() => playlist.value?.rows ?? [])
const name = computed(
  () => playlist.value?.name ?? playlists.playlists.find((p) => p.id === props.id)?.name ?? '',
)

// The view: sorted (saved with the Playlist columns) and searched.
const OWN_ORDER: ViewSort = { key: 'position', descending: false }
const viewSort = computed(() => preferences.sortOf('playlists') ?? OWN_ORDER)
const search = ref('')
const positions = computed(() => new Map(rows.value.map((r, i) => [rowKey(r), i + 1])))
const shownRows = computed(() =>
  sortedView(rows.value, viewSort.value).filter((r) => matchesSearch(r, search.value)),
)
const ownOrder = computed(
  () => viewSort.value.key === 'position' && !viewSort.value.descending && !search.value,
)

function sortBy(key: ViewSortKey) {
  const now = viewSort.value
  const newestFirst = key === 'rating' || key === 'plays' || key === 'imported_at'
  const next =
    now.key === key ? { key, descending: !now.descending } : { key, descending: newestFirst }
  preferences.setSort('playlists', next.key === 'position' && !next.descending ? undefined : next)
}

// A phone has no columns to sort by, but a menu.
const sortItems = computed(() =>
  sortMenu('playlists', preferences.sortOf('playlists'), 'The Playlist’s own order', (key) =>
    key ? sortBy(key) : preferences.setSort('playlists', undefined),
  ),
)

// Hiding the column the view is sorted by goes back to the Playlist's order.
const columns = computed(() => preferences.columns('playlists'))
watch(columns, (shown) => {
  const key = viewSort.value.key
  if (key !== 'position' && !shown.includes(key)) preferences.setSort('playlists', undefined)
})

const { selected, select, clear } = useSelection(() => shownRows.value.map(rowKey))
const selectedRows = computed(() => rows.value.filter((r) => selected.value.has(rowKey(r))))
// Removed or moved away: keep only the rows still here selected.
watch(rows, (now) => {
  const keys = new Set(now.map(rowKey))
  if ([...selected.value].some((k) => !keys.has(k))) {
    selected.value = new Set([...selected.value].filter((k) => keys.has(k)))
  }
})

const status = computed(() => {
  if (playlists.error && !playlist.value) return playlists.error
  if (!playlist.value) return 'Loading…'
  const { songs, seconds } = playlist.value
  if (search.value) return `${shownRows.value.length} of ${songCount(songs)}`
  return songs ? `${songCount(songs)}, ${listLength(seconds)}` : songCount(0)
})

// Plays the songs as shown: sorted or searched, that's what plays.
function play(at: number) {
  const row = shownRows.value[at]
  if (row) player.playList(shownRows.value, row.id, name.value, undefined, at)
}

function playRow(key: string) {
  play(shownRows.value.findIndex((r) => rowKey(r) === key))
}

// Ratings and marks are saved through my Library, which shows them in every
// list; the Playlist shows them on every copy of the song.
const library = useLibraryStore()
const error = ref<string | null>(null)

async function setOwnData(id: string, change: { rating?: number; mark?: Mark | null }) {
  const row = rows.value.find((r) => r.id === id)
  const before = row && { rating: row.rating, mark: row.mark ?? null }
  playlists.showOwnData(id, change)
  error.value = await library.setOwnData(id, change)
  if (error.value && before) playlists.showOwnData(id, before)
}

// Naming: a new Playlist starts here, and "Rename…" comes back to it.
const renaming = ref(false)
const confirmingDelete = ref(false)
const draft = ref('')
const nameField = ref<HTMLInputElement>()

async function startRename() {
  draft.value = name.value
  renaming.value = true
  await nextTick()
  nameField.value?.select()
}

async function saveName() {
  if (!renaming.value) return
  renaming.value = false
  const wanted = draft.value.trim()
  if (wanted && wanted !== name.value) await playlists.rename(props.id, wanted)
}

// Before the two below, which a Playlist that is still open answers at once.
watch(
  () => props.id,
  (id) => {
    clear()
    search.value = ''
    renaming.value = confirmingDelete.value = false
    playlists.openPlaylist(id)
  },
  { immediate: true },
)

watch(
  () => playlist.value !== null && props.rename,
  (ready) => {
    if (!ready) return
    startRename()
    router.replace({ query: {} })
  },
  { immediate: true },
)

watch(
  () => playlist.value !== null && props.confirmDelete,
  (ready) => {
    if (!ready) return
    confirmingDelete.value = true
    router.replace({ query: {} })
  },
  { immediate: true },
)

async function deletePlaylist() {
  if (await playlists.remove(props.id))
    router.push({ name: isPhone.value ? 'playlists' : 'library' })
}

const menu = computed(() => [
  { label: 'Rename…', action: startRename },
  { label: 'Delete Playlist…', danger: true, action: () => (confirmingDelete.value = true) },
])

// Reordering and dropping. While songs are dragged over the list, a line
// shows where they'd land: above a row, or at the end (null).
const dropBefore = ref<string | null | undefined>()
let draggingHere = false

function rowOf(event: Event): HTMLElement | null {
  return (event.target as HTMLElement).closest<HTMLElement>('tr[data-key]')
}

function onDragStart(event: DragEvent) {
  const key = rowOf(event)?.dataset.key
  if (!key) return
  if (!selected.value.has(key)) select(key, { toggle: false, range: false })
  const moving = selectedRows.value
  draggingHere = true
  startDrag(
    event,
    {
      trackIds: moving.map((r) => Number(r.id)),
      playlistId: props.id,
      entryIds: moving.map(rowKey),
    },
    moving.length === 1 ? moving[0]!.title : songCount(moving.length),
  )
}

function onDragOver(event: DragEvent) {
  if (!carriesSongs(event)) return
  // Sorted or searched, the Playlist's own order isn't on screen: its songs
  // can't be moved, and songs from elsewhere go at the end.
  if (draggingHere && !ownOrder.value) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = draggingHere ? 'move' : 'copy'
  const row = rowOf(event)
  if (!row || !ownOrder.value) {
    dropBefore.value = null
    return
  }
  const box = row.getBoundingClientRect()
  const below = event.clientY > box.top + box.height / 2
  const next = below ? (row.nextElementSibling as HTMLElement | null) : row
  dropBefore.value = next?.dataset.key ?? null
}

function onDragLeave(event: DragEvent) {
  const to = event.relatedTarget as Node | null
  if (!to || !(event.currentTarget as HTMLElement).contains(to)) dropBefore.value = undefined
}

async function onDrop(event: DragEvent) {
  event.preventDefault()
  const before = dropBefore.value ?? null
  dropBefore.value = undefined
  const songs = droppedSongs(event)
  if (!songs) return
  if (songs.playlistId === props.id && songs.entryIds) {
    if (ownOrder.value) await playlists.move(props.id, songs.entryIds, before)
  } else {
    await playlists.addSongs(props.id, songs.trackIds, before)
  }
}

function onDragEnd() {
  draggingHere = false
  dropBefore.value = undefined
}

// The keyboard way: the selected songs move together, one place at a time.
const firstSelected = computed(() => rows.value.findIndex((r) => selected.value.has(rowKey(r))))
const lastSelected = computed(() => {
  for (let i = rows.value.length - 1; i >= 0; i--) {
    if (selected.value.has(rowKey(rows.value[i]!))) return i
  }
  return -1
})

function moveUp() {
  const above = rows.value[firstSelected.value - 1]
  if (above) playlists.move(props.id, selectedRows.value.map(rowKey), rowKey(above))
}

function moveDown() {
  const last = lastSelected.value
  if (last === rows.value.length - 1) return
  const after = rows.value[last + 2]
  playlists.move(props.id, selectedRows.value.map(rowKey), after ? rowKey(after) : null)
}

async function removeSelected() {
  const keys = selectedRows.value.map(rowKey)
  clear()
  await playlists.removeEntries(props.id, keys)
}

// Every action on the selected songs, for each row's menu and the bar's.
// Its songs are all in my Library, so Show Album and Show Artist go there.
const addToPlaylist = useAddToPlaylist()
const actions = computed(() => {
  const chosen = selectedRows.value
  const album = chosen[0]?.albumKey
  return songActions(chosen, {
    playNext: () => player.playNext(chosen),
    addToUpNext: () => player.addToUpNext(chosen),
    playlists: playlists.playlists.filter((p) => p.id !== props.id),
    addToPlaylist: async (id) => {
      error.value = await addToPlaylist(
        id,
        chosen.map((r) => Number(r.id)),
      )
    },
    showAlbum: album ? () => router.push({ name: 'library-album', params: { album } }) : undefined,
    showArtist: album
      ? () => router.push({ name: 'library-artist', params: { artist: artistKeyOf(album) } })
      : undefined,
    moveUp: ownOrder.value && firstSelected.value > 0 ? moveUp : undefined,
    moveDown: ownOrder.value && lastSelected.value < rows.value.length - 1 ? moveDown : undefined,
    removeFromPlaylist: removeSelected,
  })
})
const selectedSeconds = computed(() => selectedRows.value.reduce((sum, r) => sum + r.seconds, 0))
</script>

<template>
  <BrowseFrame :has-more="false" :status="status" @background-click="clear">
    <template #heading>
      <input
        v-if="renaming"
        ref="nameField"
        v-model="draft"
        aria-label="Playlist name"
        maxlength="200"
        class="min-w-0 flex-1 rounded-lg border border-member bg-panel px-2 py-1 font-display text-3xl leading-none font-bold tracking-tight"
        @keydown.enter.prevent="saveName"
        @keydown.esc.prevent="renaming = false"
        @blur="saveName"
      />
      <h1
        v-else
        class="truncate font-display text-3xl leading-none font-bold tracking-tight phone:min-w-0 phone:flex-1 phone:pb-1"
        :title="name"
        @dblclick="playlist && startRename()"
      >
        {{ name }}
      </h1>
    </template>

    <template #message>
      <p v-if="error || playlists.error" class="w-full text-[15px] text-danger" role="alert">
        {{ error || playlists.error }}
      </p>
      <div
        v-else-if="confirmingDelete"
        class="flex flex-wrap items-center gap-3 rounded-[10px] border border-danger/30 bg-danger-soft px-3 py-2"
        role="alert"
      >
        <p class="mr-auto text-[15px]">
          Delete the Playlist “{{ name }}”? Its songs stay in your Library.
        </p>
        <BaseButton small @click="confirmingDelete = false">Cancel</BaseButton>
        <BaseButton small variant="danger" @click="deletePlaylist">Delete Playlist</BaseButton>
      </div>
    </template>

    <div
      v-if="playlist"
      class="flex items-center gap-3 border-b border-line px-4 py-3 phone:flex-wrap"
    >
      <PlayButton
        :label="`Play ${name}`"
        :disabled="!rows.length"
        class="disabled:opacity-45"
        @click="play(0)"
      />
      <MenuButton :label="`More for ${name}`" :items="menu" />
      <MenuButton
        v-if="isPhone && rows.length"
        class="ml-auto"
        text="Sort"
        label="Sort the songs"
        :items="sortItems"
      >
        <template #icon><ArrowUpDown :size="16" aria-hidden="true" /></template>
      </MenuButton>
      <SearchField
        v-if="rows.length"
        v-model="search"
        placeholder="Search the Playlist"
        class="ml-auto w-64 phone:w-full"
        @keydown.esc="search = ''"
      />
    </div>
    <div
      class="min-h-[calc(100%-65px)]"
      @dragstart="onDragStart"
      @dragover="onDragOver"
      @dragleave="onDragLeave"
      @drop="onDrop"
      @dragend="onDragEnd"
    >
      <SongList
        v-if="shownRows.length && isPhone"
        :songs="shownRows"
        :playing-id="player.current?.id"
        :menu="actions"
        @select="select"
        @play="playRow"
      />
      <SongTable
        v-else-if="shownRows.length"
        :songs="shownRows"
        :selected-ids="selected"
        :playing-id="player.current?.id"
        :drop-before="dropBefore"
        :menu="actions"
        :columns="columns"
        :sort="viewSort"
        :positions="positions"
        choose-columns
        draggable
        @select="select"
        @sort="sortBy"
        @columns="(columns) => preferences.setColumns('playlists', columns)"
        @play="playRow"
        @rate="(id, stars) => setOwnData(id, { rating: stars })"
        @mark="(id, mark) => setOwnData(id, { mark })"
      />
      <p v-else-if="rows.length" class="mt-16 text-center text-muted">
        Nothing in this Playlist matches “{{ search }}”.
      </p>
      <div
        v-else-if="playlist"
        class="mx-auto mt-16 max-w-sm rounded-[10px] border-2 border-dashed p-6 text-center"
        :class="dropBefore === null ? 'border-member bg-member-soft' : 'border-line'"
      >
        <p class="font-display text-xl font-[650]">No songs yet</p>
        <p class="mt-1 text-sm text-muted">
          <template v-if="isPhone">
            Find a song in My Library or the Collection, and choose Add to Playlist from its “⋯”.
          </template>
          <template v-else>
            Drag songs here from My Library or the Collection, or select songs there and choose Add
            to Playlist.
          </template>
        </p>
      </div>
    </div>

    <template #footer>
      <template v-if="selected.size && !isPhone">
        <span class="mr-auto text-sm text-muted">
          {{ selected.size }} selected, {{ listLength(selectedSeconds) }}
        </span>
        <MenuButton
          text="Actions"
          up
          end
          :label="`Actions for ${songCount(selected.size)}`"
          :items="actions"
        >
          <template #icon><Ellipsis :size="16" aria-hidden="true" /></template>
        </MenuButton>
      </template>
      <p v-else class="flex-1 text-center text-muted">{{ status }}</p>
    </template>
  </BrowseFrame>
</template>
