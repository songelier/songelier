<script setup lang="ts">
// Songs of My Library or the Collection, all of them or one Album's or
// artist's (with their heading in the `intro` slot), as a song table or Album
// by Album: selection, the actions on the selected songs and on whole Albums,
// paging as you scroll, and the status line.
import { ArrowUpDown, Ellipsis } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import AlbumBlocks from './AlbumBlocks.vue'
import BrowseFrame from './BrowseFrame.vue'
import DeleteSongsDialog from './DeleteSongsDialog.vue'
import MenuButton from './MenuButton.vue'
import SongList from './SongList.vue'
import SongTable from './SongTable.vue'
import TagEditor from './TagEditor.vue'
import { api } from '@/api'
import { type ColumnKey, sortMenu } from '@/columns'
import { startDrag } from '@/dragSongs'
import { cameBack } from '@/keepPlace'
import { artistKeyOf, listLength, songCount, type SortState } from '@/music'
import { isPhone } from '@/phone'
import { useSelection } from '@/selection'
import { songActions, useAddToPlaylist } from '@/songActions'
import {
  browseRoute,
  filtersOf,
  nothingFiltered,
  sameFilters,
  type Scope,
  searchOf,
} from '@/stores/browse'
import { deleteFromCollection, type DeletionPreview, previewDeletion } from '@/stores/deletion'
import {
  collectionTags,
  editCollection,
  setCollectionArtwork,
  type TaggedSong,
} from '@/stores/edits'
import type { TagChanges } from '@/stores/inbox'
import { useJobsStore } from '@/stores/jobs'
import { usePlayerStore } from '@/stores/player'
import { usePlaylistsStore } from '@/stores/playlists'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'
import {
  addAllToLibrary,
  addToLibrary,
  removeAllFromLibrary,
  removeFromLibrary,
  setOwnData,
} from '@/stores/songChanges'
import {
  type SongFilter,
  useCollectionByAlbumStore,
  useCollectionPartStore,
  useCollectionStore,
  useLibraryByAlbumStore,
  useLibraryPartStore,
  useLibraryStore,
} from '@/stores/trackList'

const props = defineProps<{
  scope: Scope
  /** Only one Album's or artist's songs. */
  filter?: SongFilter
  /** What the player says it's playing from, e.g. the Album's title. */
  playingFrom?: string
  /** A sortable song table (the default), or Album by Album in album order. */
  layout?: 'table' | 'albums'
}>()
const emit = defineEmits<{ changed: [] }>()
const collection = props.scope === 'collection'
const byAlbum = props.layout === 'albums'
// Album by Album has its own unsorted list, apart from the song table's.
const [part, allByAlbum, all] = collection
  ? ([useCollectionPartStore, useCollectionByAlbumStore, useCollectionStore] as const)
  : ([useLibraryPartStore, useLibraryByAlbumStore, useLibraryStore] as const)
const list = props.filter ? part() : byAlbum ? allByAlbum() : all()
const player = usePlayerStore()
// The whole list (not one Album's or artist's songs, nor Album by Album) has
// the Member's saved sort order.
const mainList = !props.filter && !byAlbum

// The Member's columns for this list.
const preferences = usePreferencesStore()
const shownColumns = computed(() => preferences.columns(props.scope))

function chooseColumns(columns: ColumnKey[] | null) {
  preferences.setColumns(props.scope, columns)
}

function sortBy(key: ColumnKey) {
  const loading = list.sortBy(key)
  if (mainList) preferences.setSort(props.scope, list.sort)
  return loading
}

// A phone has no columns to sort by, but a menu.
const sortItems = computed(() =>
  sortMenu(props.scope, list.sort, 'Artist and Album', (key) => {
    if (key === null) {
      list.setSort(undefined)
      preferences.setSort(props.scope, undefined)
    } else if (key !== 'position') sortBy(key)
  }),
)

// Hiding the column the list is sorted by goes back to the default order.
watch(shownColumns, (columns) => {
  if (!list.sort || columns.includes(list.sort.key)) return
  list.setSort(undefined)
  if (mainList) preferences.setSort(props.scope, undefined)
})

const { selected, select, clear } = useSelection(() => list.rows.map((r) => r.id))
const error = ref<string | null>(null)
const busy = ref(false)

const selectedRows = computed(() => list.rows.filter((r) => selected.value.has(r.id)))
const canAdd = computed(() => selectedRows.value.filter((r) => !r.inLibrary))
const canRemove = computed(() => selectedRows.value.filter((r) => r.inLibrary))

// A search narrows the whole list; one Album's or artist's page isn't searched.
// Nor filtered, as the whole Collection can be.
const route = useRoute()
const search = computed(() => (props.filter ? '' : searchOf(route.query)))
const filters = computed(() => (collection && !props.filter ? filtersOf(route.query) : {}))
const nothing = computed(() => nothingFiltered(filters.value, search.value))

// Load the list, or the Album's or artist's songs, again on every visit and
// for every new search. But going back to a list returns to where it was left,
// which takes the songs it had.
let keep =
  !props.filter &&
  list.loaded &&
  cameBack(route.fullPath) &&
  (list.filter.q ?? '') === search.value &&
  sameFilters(list.filter, filters.value)
watch(
  () => JSON.stringify([props.filter ?? null, search.value, filters.value]),
  () => {
    clear()
    if (keep) {
      keep = false
      return
    }
    if (props.filter || byAlbum)
      list.show({ ...props.filter, q: search.value || undefined, ...filters.value })
    else {
      if (!list.loaded) {
        const saved = preferences.sortOf(props.scope)
        list.sort = saved?.key === 'position' ? undefined : (saved as SortState | undefined)
      }
      list.find(search.value, filters.value)
    }
  },
  { immediate: true },
)
// A new order means a new list: start the selection again.
watch(() => list.sort, clear)

async function run(action: (ids: number[]) => Promise<string | null>, ids: string[]) {
  busy.value = true
  error.value = await action(ids.map(Number))
  busy.value = false
  if (!error.value && !collection) clear()
  emit('changed')
}

function removeSelected() {
  return run(
    removeFromLibrary,
    canRemove.value.map((r) => r.id),
  )
}

function play(id: string) {
  const from = props.playingFrom ?? (collection ? 'the Collection' : 'My Library')
  player.playList(list.rows, id, from, list.allIds)
}

const collectionSearch = computed(() =>
  browseRoute('collection', route.meta.view ?? 'songs', search.value),
)

const songs = songCount
const status = computed(() => {
  if (list.error) return list.error
  if (!list.loaded) return 'Loading…'
  const albums = byAlbum
    ? `${list.totalAlbums.toLocaleString()} ${list.totalAlbums === 1 ? 'Album' : 'Albums'}, `
    : ''
  return `${albums}${songs(list.total)}, ${listLength(list.totalSeconds)}`
})

async function playAlbum(key: string) {
  const rows = await list.albumSongs(key)
  if (rows[0]) player.playList(rows, rows[0].id, rows[0].album)
}

async function queueAlbum(key: string, next: boolean) {
  const rows = await list.albumSongs(key)
  if (next) player.playNext(rows)
  else player.addToUpNext(rows)
}

async function changeAlbum(key: string, add: boolean) {
  busy.value = true
  error.value = add
    ? await addAllToLibrary({ album: key })
    : await removeAllFromLibrary({ album: key })
  busy.value = false
  emit('changed')
}

// Editing shared metadata, in the Collection only: the editor is open on
// these songs. The lists reload when the edit is saved (App.vue).
const editing = ref<TaggedSong[] | null>(null)
const saving = ref(false)
const editError = ref<string | null>(null)

async function edit(ids: number[]) {
  error.value = null
  const found = await collectionTags(ids)
  if (found.error) error.value = found.error
  else {
    editError.value = null
    editing.value = found.songs
  }
}

async function editAlbum(key: string) {
  const rows = await list.albumSongs(key)
  await edit(rows.map((r) => Number(r.id)))
}

// The edit being saved, when this page shows one Album. Renaming the whole
// Album gives it a new key: when none of its songs are left here, the page
// follows them to the new one. (Renaming only some splits them off.)
const jobs = useJobsStore()
const router = useRouter()
const followed = ref<{ job: number; song: number } | null>(null)

async function saveTags(changes: TagChanges, cover: File | null) {
  saving.value = true
  const ids = editing.value!.map((s) => s.id)
  let job: number | null = null
  editError.value = null
  if (Object.keys(changes).length) {
    const saved = await editCollection(ids, changes)
    editError.value = saved.error
    job = saved.job?.id ?? null
  }
  if (cover && !editError.value) editError.value = await setCollectionArtwork(ids, cover)
  saving.value = false
  if (editError.value) return
  editing.value = null
  if (job !== null && props.filter?.album) followed.value = { job, song: ids[0]! }
}

watch(
  () => jobs.jobs.find((job) => job.id === followed.value?.job)?.status,
  async (status) => {
    if (status !== 'done' || !followed.value || !props.filter?.album) return
    const { song } = followed.value
    followed.value = null
    await list.reload()
    if (list.total > 0) return
    const { tracks } = await api<{ tracks: { album_key: string }[] }>(`/tracks?ids=${song}`)
    const key = tracks[0]?.album_key
    if (key && key !== props.filter.album) {
      router.replace({ name: `${props.scope}-album`, params: { album: key } })
    }
  },
)

// Playlists: the selected songs (or an Album) go into one from the menu, or
// are dragged onto one in the sidebar. Either way they join my Library too.
const playlists = usePlaylistsStore()
const addToPlaylist = useAddToPlaylist()

async function addAlbumToPlaylist(key: string, id: number | null) {
  const rows = await list.albumSongs(key)
  error.value = await addToPlaylist(
    id,
    rows.map((r) => Number(r.id)),
  )
}

// Deleting from the Collection, for everyone: Admins only, after the
// dialog shows whose Libraries and Playlists hold the songs.
const session = useSessionStore()
const canDelete = computed(() => collection && !!session.member?.admin)
const deleting = ref<{ ids: number[]; what: string; preview: DeletionPreview } | null>(null)
const deleteError = ref<string | null>(null)

async function askToDelete(ids: number[], what: string) {
  error.value = null
  const found = await previewDeletion(ids)
  if (found.error !== null) error.value = found.error
  else {
    deleteError.value = null
    deleting.value = { ids, what, preview: found.preview }
  }
}

function deleteSelected() {
  const rows = selectedRows.value
  const what = rows.length === 1 ? `“${rows[0]!.title}”` : songCount(rows.length)
  return askToDelete(
    rows.map((r) => Number(r.id)),
    what,
  )
}

async function deleteAlbum(key: string) {
  const rows = await list.albumSongs(key)
  if (rows[0])
    await askToDelete(
      rows.map((r) => Number(r.id)),
      rows[0].album || 'Unknown Album',
    )
}

async function confirmDelete() {
  busy.value = true
  deleteError.value = await deleteFromCollection(deleting.value!.ids)
  busy.value = false
  if (deleteError.value) return
  deleting.value = null
  clear()
  emit('changed')
  // One Album's or artist's page with nothing left: back to the Collection.
  if (props.filter && list.total === 0) router.replace({ name: 'collection' })
}

// Every action on the selected songs, for each row's menu and the bar's.
const actions = computed(() => {
  const rows = selectedRows.value
  const album = rows[0]?.albumKey
  return songActions(rows, {
    playNext: () => player.playNext(rows),
    addToUpNext: () => player.addToUpNext(rows),
    playlists: playlists.playlists,
    addToPlaylist: async (id) => {
      error.value = await addToPlaylist(
        id,
        rows.map((r) => Number(r.id)),
      )
    },
    addToLibrary: () =>
      run(
        addToLibrary,
        canAdd.value.map((r) => r.id),
      ),
    removeFromLibrary: removeSelected,
    showAlbum:
      album && !props.filter?.album
        ? () => router.push({ name: `${props.scope}-album`, params: { album } })
        : undefined,
    showArtist:
      album && !props.filter?.artist
        ? () =>
            router.push({ name: `${props.scope}-artist`, params: { artist: artistKeyOf(album) } })
        : undefined,
    edit: collection ? () => edit(rows.map((r) => Number(r.id))) : undefined,
    delete: canDelete.value ? deleteSelected : undefined,
  })
})
const selectedSeconds = computed(() => selectedRows.value.reduce((sum, r) => sum + r.seconds, 0))

function dragSongs(event: DragEvent) {
  const key = (event.target as HTMLElement).closest<HTMLElement>('tr[data-key]')?.dataset.key
  if (!key) return
  if (!selected.value.has(key)) select(key, { toggle: false, range: false })
  const rows = selectedRows.value
  startDrag(
    event,
    { trackIds: rows.map((r) => Number(r.id)) },
    rows.length === 1 ? rows[0]!.title : songCount(rows.length),
  )
}

defineExpose({ list })
</script>

<template>
  <BrowseFrame
    :scope="scope"
    :part="!!filter"
    :empty="!filter && list.loaded && list.total === 0"
    :has-more="list.hasMore"
    :status="status"
    :status-is-error="!!list.error"
    @more="list.loadMore"
    @background-click="clear"
    @keydown.esc="clear"
  >
    <template #tools>
      <MenuButton
        v-if="isPhone && mainList && list.total > 0"
        text="Sort"
        label="Sort the songs"
        :items="sortItems"
      >
        <template #icon><ArrowUpDown :size="16" aria-hidden="true" /></template>
      </MenuButton>
    </template>
    <template #footer>
      <template v-if="selected.size && !isPhone">
        <span class="mr-auto text-sm text-muted">
          {{ selected.size }} selected, {{ listLength(selectedSeconds) }}
        </span>
        <MenuButton
          text="Actions"
          up
          end
          :label="`Actions for ${songs(selected.size)}`"
          :items="actions"
        >
          <template #icon><Ellipsis :size="16" aria-hidden="true" /></template>
        </MenuButton>
      </template>
      <p v-else class="flex-1 text-center" :class="list.error ? 'text-danger' : 'text-muted'">
        {{ status
        }}<template v-if="search && !collection && list.loaded"
          >.
          <RouterLink :to="collectionSearch" class="text-member underline-offset-2 hover:underline"
            >Search the Collection</RouterLink
          >
        </template>
      </p>
    </template>
    <template #message>
      <p v-if="error" class="w-full text-[15px] text-danger" role="alert">{{ error }}</p>
    </template>

    <template #empty>
      <template v-if="nothing">
        <p class="font-display text-xl font-[650]">{{ nothing }}</p>
        <p class="mt-1 text-muted">Turn the filters off to see all of it.</p>
      </template>
      <template v-else-if="search">
        <p class="font-display text-xl font-[650]">
          Nothing {{ collection ? 'in the Collection' : 'in your Library' }} matches “{{ search }}”
        </p>
        <p class="mt-1 text-muted">
          Search finds the start of words in song titles, artists and Albums.
          <template v-if="!collection">
            <br />
            <RouterLink :to="collectionSearch" class="text-member underline underline-offset-2"
              >Search the Collection</RouterLink
            >
            for it.
          </template>
        </p>
      </template>
      <template v-else-if="collection">
        <p class="font-display text-xl font-[650]">The Collection is empty</p>
        <p class="mt-1 text-muted">Music anyone in the family Imports shows up here.</p>
      </template>
      <template v-else>
        <p class="font-display text-xl font-[650]">Your Library is empty</p>
        <p class="mt-1 text-muted">
          <RouterLink :to="{ name: 'import' }" class="text-member underline underline-offset-2"
            >Import music</RouterLink
          >, or add songs from the
          <RouterLink :to="{ name: 'collection' }" class="text-member underline underline-offset-2"
            >Collection</RouterLink
          >.
        </p>
      </template>
    </template>

    <slot name="intro" />
    <AlbumBlocks
      v-if="byAlbum"
      :songs="list.rows"
      :scope="scope"
      :filter="filter"
      :selected-ids="selected"
      :playing-id="player.current?.id"
      @select="select"
      @play="play"
      @add-to-library="(id) => run(addToLibrary, [id])"
      @rate="async (id, rating) => (error = await setOwnData(id, { rating }))"
      @mark="async (id, mark) => (error = await setOwnData(id, { mark }))"
      @play-album="playAlbum"
      @play-next="(key) => queueAlbum(key, true)"
      @add-to-up-next="(key) => queueAlbum(key, false)"
      @add-album="(key) => changeAlbum(key, true)"
      @remove-album="(key) => changeAlbum(key, false)"
      @edit-album="editAlbum"
      :can-delete="canDelete"
      :song-menu="actions"
      :playlists="playlists.playlists"
      @delete-album="deleteAlbum"
      @add-album-to-playlist="addAlbumToPlaylist"
      @dragstart="dragSongs"
    />
    <SongList
      v-else-if="isPhone"
      :songs="list.rows"
      :collection="collection"
      :playing-id="player.current?.id"
      :menu="actions"
      @select="select"
      @play="play"
      @add-to-library="(id) => run(addToLibrary, [id])"
    />
    <SongTable
      v-else
      :songs="list.rows"
      :sort="list.sort"
      :selected-ids="selected"
      :collection="collection"
      :playing-id="player.current?.id"
      :menu="actions"
      :columns="shownColumns"
      choose-columns
      draggable
      @dragstart="dragSongs"
      @columns="chooseColumns"
      @sort="(key) => key !== 'position' && sortBy(key)"
      @select="select"
      @play="play"
      @add-to-library="(id) => run(addToLibrary, [id])"
      @rate="async (id, rating) => (error = await setOwnData(id, { rating }))"
      @mark="async (id, mark) => (error = await setOwnData(id, { mark }))"
    />
    <TagEditor
      v-if="editing"
      :songs="editing"
      shared
      :busy="saving"
      :error="editError"
      @save="saveTags"
      @close="editing = null"
    />
    <DeleteSongsDialog
      v-if="deleting"
      :what="deleting.what"
      :preview="deleting.preview"
      :busy="busy"
      :error="deleteError"
      @confirm="confirmDelete"
      @close="deleting = null"
    />
  </BrowseFrame>
</template>
