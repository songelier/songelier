import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { api } from '@/api'
import type { Mark, SongRow, SortKey, SortState } from '@/music'
import { fetchRows, PAGE_SIZE } from '@/paging'
import type { CollectionFilters } from './browse'

export interface TrackRow {
  id: number
  title: string
  artist: string
  album: string
  album_key: string
  album_artist: string
  year: number | null
  disc_number: number | null
  track_number: number | null
  seconds: number
  has_artwork: boolean
  imported_by: string | null
  imported_at: string
  in_library: boolean
  rating: number
  mark: Mark | null
  plays: number
  added_at: string | null
  /** Still in the Member's own Inbox, such as a song playing from it. */
  in_inbox: boolean
}

interface TrackPage {
  total: number
  total_albums: number
  total_seconds: number
  tracks: TrackRow[]
}

/** An API song row as the song table and the player show it. */
export function toSongRow(t: TrackRow): SongRow {
  return {
    id: String(t.id),
    title: t.title,
    artist: t.artist,
    album: t.album,
    albumKey: t.album_key,
    albumArtist: t.album_artist,
    year: t.year,
    discNumber: t.disc_number,
    trackNumber: t.track_number,
    seconds: t.seconds,
    rating: t.rating,
    mark: t.mark,
    plays: t.plays,
    hasArtwork: t.has_artwork,
    importedBy: t.imported_by ?? '',
    importedAt: t.imported_at,
    inLibrary: t.in_library,
    inInbox: t.in_inbox,
  }
}

/** What a Member has of their own for a song in their Library. */
export interface OwnData {
  rating: number
  mark: Mark | null
  plays: number
}

/** Only one Album's or one artist's songs, by their keys, only songs
 * matching a search, and in the Collection perhaps only some of them
 * (CollectionFilters). */
export interface SongFilter extends CollectionFilters {
  album?: string
  artist?: string
  q?: string
}

export const UNREACHABLE = "Can't reach the server. Check that it's running, then try again."

/**
 * A song list loaded a page at a time in the chosen order: My Library
 * (`/library`) or the Collection (`/collection`), all of it or only one
 * Album or artist. What changes songs is in songChanges.ts, which tells every
 * list to show it.
 */
function defineTrackListStore(name: string, path: string, libraryOnly: boolean) {
  return defineStore(name, () => {
    const filter = ref<SongFilter>({})
    const tracks = ref<TrackRow[]>([])
    const total = ref(0)
    const totalAlbums = ref(0)
    const totalSeconds = ref(0)
    const sort = ref<SortState>()
    const loaded = ref(false)
    const loading = ref(false)
    const error = ref<string | null>(null)
    // Answers to requests made before the latest reload are dropped.
    let generation = 0
    // How far the list is loaded, or being loaded.
    let extent = 0
    // The page being loaded, for anyone waiting on more of the list.
    let inFlight: Promise<void> = Promise.resolve()

    const rows = computed<SongRow[]>(() => tracks.value.map(toSongRow))
    const hasMore = computed(() => tracks.value.length < total.value)

    function listParams(): URLSearchParams {
      const params = filterParams(filter.value)
      if (sort.value) {
        params.set('sort', sort.value.key)
        params.set('descending', String(sort.value.descending))
      }
      return params
    }

    /** Fetch the rows from `from` up to `extent`, after the ones before them. */
    async function fetchFrom(from: number): Promise<void> {
      const mine = generation
      loading.value = true
      try {
        const { rows: fetched, page } = await fetchRows(
          path,
          listParams(),
          (answer: TrackPage) => answer.tracks,
          from,
          extent,
        )
        if (mine !== generation) return
        tracks.value = from === 0 ? fetched : [...tracks.value, ...fetched]
        total.value = page.total
        totalAlbums.value = page.total_albums
        totalSeconds.value = page.total_seconds
        loaded.value = true
        error.value = null
      } catch {
        if (mine === generation) error.value = "Couldn't load the songs."
      } finally {
        if (mine === generation) loading.value = false
      }
    }

    /** Load the list from its start, e.g. after sorting. */
    function load(): Promise<void> {
      generation++
      extent = PAGE_SIZE
      inFlight = fetchFrom(0)
      return inFlight
    }

    /** Load a list in use again, as much of it as there was, so that it keeps
     * its place. What it shows stays until the answer is here. */
    function reload(): Promise<void> {
      if (!loaded.value && !loading.value) return Promise.resolve()
      generation++
      inFlight = fetchFrom(0)
      return inFlight
    }

    /** Show only the songs matching a search ('' for all), filtered in the
     * Collection, keeping the order. */
    function find(search: string, filters: CollectionFilters = {}): Promise<void> {
      filter.value = { q: search || undefined, ...filters }
      return load()
    }

    /** Show only one Album's or artist's songs, in track order. */
    function show(songs: SongFilter): Promise<void> {
      reset()
      filter.value = songs
      return load()
    }

    function loadMore(): Promise<void> {
      if (loading.value) return inFlight
      if (!hasMore.value) return Promise.resolve()
      extent = tracks.value.length + PAGE_SIZE
      inFlight = fetchFrom(tracks.value.length)
      return inFlight
    }

    /** Every song of an Album in the list, loading more until it ends. */
    async function albumSongs(albumKey: string): Promise<SongRow[]> {
      while (hasMore.value && !error.value && tracks.value.at(-1)?.album_key === albumKey)
        await loadMore()
      return rows.value.filter((r) => r.albumKey === albumKey)
    }

    /** Sort by a saved order, or go back to the default one (undefined). */
    function setSort(state: SortState | undefined): Promise<void> {
      sort.value = state
      return load()
    }

    /** Sort by a column; choosing it again reverses the order. */
    function sortBy(key: SortKey): Promise<void> {
      const newestFirst = key === 'rating' || key === 'plays' || key === 'imported_at'
      sort.value =
        sort.value?.key === key
          ? { key, descending: !sort.value.descending }
          : { key, descending: newestFirst }
      return load()
    }

    /** Songs were added to my Library: the Collection marks them, and a list of
     * my Library loads again, as only the server knows their places in it. */
    function noteAdded(ids: number[]): void {
      if (libraryOnly) return void reload()
      const added = new Set(ids)
      for (const t of tracks.value) if (added.has(t.id)) t.in_library = true
    }

    /** Songs were removed from my Library, and with them their ratings, marks
     * and plays. */
    function noteRemoved(ids: number[]): void {
      const removed = new Set(ids)
      const gone = tracks.value.filter((t) => removed.has(t.id))
      if (!libraryOnly) {
        for (const t of gone)
          Object.assign(t, { in_library: false, rating: 0, mark: null, plays: 0, added_at: null })
        return
      }
      const complete = loaded.value && !loading.value && !hasMore.value
      tracks.value = tracks.value.filter((t) => !removed.has(t.id))
      total.value -= gone.length
      totalSeconds.value -= gone.reduce((sum, t) => sum + t.seconds, 0)
      if (complete) totalAlbums.value = new Set(tracks.value.map((t) => t.album_key)).size
      // Some may be further on in the list.
      else void reload()
    }

    /** Every song id of the list in its order, for queueing all of it. */
    async function allIds(): Promise<string[]> {
      if (!hasMore.value) return tracks.value.map((t) => String(t.id))
      const params = listParams().toString()
      const { ids } = await api<{ ids: number[] }>(`${path}/ids${params ? `?${params}` : ''}`)
      return ids.map(String)
    }

    /** Show a new rating, mark or play count, if the song is listed. */
    function showOwnData(id: string, data: Partial<OwnData>): void {
      const track = tracks.value.find((t) => String(t.id) === id)
      if (track) Object.assign(track, data)
    }

    /** Forget everything, e.g. when someone else logs in. */
    function reset(): void {
      generation++
      extent = 0
      tracks.value = []
      total.value = totalAlbums.value = totalSeconds.value = 0
      sort.value = undefined
      filter.value = {}
      loaded.value = loading.value = false
      error.value = null
    }

    return {
      filter,
      tracks,
      rows,
      total,
      totalAlbums,
      totalSeconds,
      sort,
      loaded,
      loading,
      error,
      hasMore,
      load,
      reload,
      find,
      show,
      loadMore,
      albumSongs,
      sortBy,
      setSort,
      noteAdded,
      noteRemoved,
      showOwnData,
      allIds,
      reset,
    }
  })
}

export function filterParams(songs: SongFilter): URLSearchParams {
  const params = new URLSearchParams()
  if (songs.album !== undefined) params.set('album', songs.album)
  if (songs.artist !== undefined) params.set('artist', songs.artist)
  if (songs.q) params.set('q', songs.q)
  if (songs.notInLibrary) params.set('not_in_library', 'true')
  if (songs.addedDays) params.set('added_days', String(songs.addedDays))
  return params
}

export const useLibraryStore = defineTrackListStore('library', '/library', true)
export const useCollectionStore = defineTrackListStore('collection', '/collection', false)
/** One Album's or artist's songs, for their own pages. */
export const useLibraryPartStore = defineTrackListStore('library-part', '/library', true)
export const useCollectionPartStore = defineTrackListStore('collection-part', '/collection', false)

/** All songs Album by Album, apart from one Album's, so that going back to
 * them needn't load them again. */
export const useLibraryByAlbumStore = defineTrackListStore('library-by-album', '/library', true)
export const useCollectionByAlbumStore = defineTrackListStore(
  'collection-by-album',
  '/collection',
  false,
)

/** Every song list, to show a change to a song wherever it's listed. */
export function everyTrackList() {
  return [
    useLibraryStore(),
    useCollectionStore(),
    useLibraryPartStore(),
    useCollectionPartStore(),
    useLibraryByAlbumStore(),
    useCollectionByAlbumStore(),
  ]
}
