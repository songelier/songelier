import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { api, ApiError } from '@/api'
import type { Mark, SongRow, SortKey, SortState } from '@/music'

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
}

interface TrackPage {
  total: number
  total_albums: number
  total_seconds: number
  tracks: TrackRow[]
}

export const PAGE_SIZE = 200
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
  }
}

/** A Member's own rating and mark for a song in their Library. */
export interface OwnData {
  rating: number
  mark: Mark | null
}

/** Only one Album's or one artist's songs, by their keys, and only songs
 * matching a search. */
export interface SongFilter {
  album?: string
  artist?: string
  q?: string
}

export const UNREACHABLE = "Can't reach the server. Check that it's running, then try again."

/**
 * A song list loaded a page at a time in the chosen order: My Library
 * (`/library`) or the Collection (`/collection`), all of it or only one
 * Album or artist. All can add Tracks to and remove them from the Member's
 * Library; actions return an error or null.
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

    async function fetchPage(offset: number): Promise<void> {
      const mine = generation
      const params = listParams()
      params.set('offset', String(offset))
      params.set('limit', String(PAGE_SIZE))
      loading.value = true
      try {
        const page = await api<TrackPage>(`${path}?${params}`)
        if (mine !== generation) return
        tracks.value = offset === 0 ? page.tracks : [...tracks.value, ...page.tracks]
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

    /** Load the first page again, e.g. after sorting or Importing. */
    function load(): Promise<void> {
      generation++
      inFlight = fetchPage(0)
      return inFlight
    }

    /** Show only the songs matching a search ('' for all), keeping the order. */
    function find(search: string): Promise<void> {
      filter.value = { ...filter.value, q: search || undefined }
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
      inFlight = fetchPage(tracks.value.length)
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

    async function addToLibrary(ids: number[]): Promise<string | null> {
      try {
        await api('/library/add', { method: 'POST', body: { track_ids: ids } })
      } catch {
        return UNREACHABLE
      }
      const added = new Set(ids)
      for (const t of tracks.value) if (added.has(t.id)) t.in_library = true
      return null
    }

    async function removeFromLibrary(ids: number[]): Promise<string | null> {
      try {
        await api('/library/remove', { method: 'POST', body: { track_ids: ids } })
      } catch {
        return UNREACHABLE
      }
      const removed = new Set(ids)
      if (libraryOnly) {
        const gone = tracks.value.filter((t) => removed.has(t.id))
        tracks.value = tracks.value.filter((t) => !removed.has(t.id))
        total.value -= gone.length
        totalSeconds.value -= gone.reduce((sum, t) => sum + t.seconds, 0)
      } else {
        for (const t of tracks.value) if (removed.has(t.id)) t.in_library = false
      }
      return null
    }

    /** Songs were added to my Library elsewhere, such as through a Playlist:
     * the Collection marks them, and a loaded Library list reloads to show them. */
    function noteInLibrary(ids: number[]): void {
      if (libraryOnly) {
        if (loaded.value) load()
        return
      }
      const added = new Set(ids)
      for (const t of tracks.value) if (added.has(t.id)) t.in_library = true
    }

    /** Every song id of the list in its order, for queueing all of it. */
    async function allIds(): Promise<string[]> {
      if (!hasMore.value) return tracks.value.map((t) => String(t.id))
      const params = listParams().toString()
      const { ids } = await api<{ ids: number[] }>(`${path}/ids${params ? `?${params}` : ''}`)
      return ids.map(String)
    }

    /** Add every song of the Album or artist shown, or of `only`, to my Library. */
    async function addAllToLibrary(only?: SongFilter): Promise<string | null> {
      try {
        const { ids } = await api<{ ids: number[] }>(
          `/collection/ids?${filterParams({ ...filter.value, q: undefined, ...only })}`,
        )
        return await addToLibrary(ids)
      } catch {
        return UNREACHABLE
      }
    }

    /** Remove every song of the Album or artist shown, or of `only`, from my Library. */
    async function removeAllFromLibrary(only?: SongFilter): Promise<string | null> {
      try {
        const { ids } = await api<{ ids: number[] }>(
          `/library/ids?${filterParams({ ...filter.value, q: undefined, ...only })}`,
        )
        return await removeFromLibrary(ids)
      } catch {
        return UNREACHABLE
      }
    }

    /** Show a new rating or mark, wherever the song is listed. */
    function showOwnData(id: string, data: Partial<OwnData>): void {
      const track = tracks.value.find((t) => String(t.id) === id)
      if (track) Object.assign(track, data)
    }

    /**
     * Rate a song or mark it loved or disliked. Shown at once in My Library
     * and the Collection, and put back if the server refuses.
     */
    async function setOwnData(id: string, change: Partial<OwnData>): Promise<string | null> {
      const track = tracks.value.find((t) => String(t.id) === id)
      const before: OwnData | undefined = track && { rating: track.rating, mark: track.mark }
      const lists = everyTrackList()
      for (const list of lists) list.showOwnData(id, change)
      try {
        const saved = await api<OwnData>(`/library/${id}`, { method: 'PATCH', body: change })
        for (const list of lists) list.showOwnData(id, saved)
        return null
      } catch (error) {
        if (before) for (const list of lists) list.showOwnData(id, before)
        return error instanceof ApiError && error.status === 404
          ? 'Only songs in your Library can be rated.'
          : UNREACHABLE
      }
    }

    /** A play was counted: show the new count if the song is listed. */
    function notePlays(id: string, plays: number): void {
      const track = tracks.value.find((t) => String(t.id) === id)
      if (track) track.plays = plays
    }

    /** Forget everything, e.g. when someone else logs in. */
    function reset(): void {
      generation++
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
      find,
      show,
      loadMore,
      albumSongs,
      sortBy,
      setSort,
      addToLibrary,
      removeFromLibrary,
      noteInLibrary,
      notePlays,
      showOwnData,
      setOwnData,
      allIds,
      addAllToLibrary,
      removeAllFromLibrary,
      reset,
    }
  })
}

export function filterParams(songs: SongFilter): URLSearchParams {
  const params = new URLSearchParams()
  if (songs.album !== undefined) params.set('album', songs.album)
  if (songs.artist !== undefined) params.set('artist', songs.artist)
  if (songs.q) params.set('q', songs.q)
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
