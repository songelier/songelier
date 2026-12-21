import { computed, ref, shallowRef, watch } from 'vue'
import { defineStore } from 'pinia'

import { api } from '@/api'
import { artworkUrl, type NowPlaying, type SongRow } from '@/music'
import { showOwnData as showEverywhere } from './songChanges'
import { type OwnData, toSongRow, type TrackRow } from './trackList'

/** What the store needs from an <audio> element; tests pass a fake. */
export type AudioLike = Pick<
  HTMLAudioElement,
  | 'addEventListener'
  | 'currentTime'
  | 'duration'
  | 'load'
  | 'pause'
  | 'paused'
  | 'play'
  | 'removeAttribute'
  | 'src'
  | 'volume'
>

export type RepeatMode = 'off' | 'all' | 'one'

/**
 * One song in the queue. `added` marks songs put in Up Next by hand ("Play
 * next", "Add to Up Next"); they always come straight after the current song.
 * `order` is the song's place in the list it was played from, so turning
 * shuffle off can carry on in list order.
 */
export interface QueueEntry {
  key: number
  id: string
  added: boolean
  order: number
}

/** Previous restarts the song once it has played this long. */
export const RESTART_AFTER = 3
/** Details of this many upcoming songs are fetched ahead. */
const LOOK_AHEAD = 20

function shuffled<T>(items: T[]): T[] {
  const copy = [...items]
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[copy[i], copy[j]] = [copy[j]!, copy[i]!]
  }
  return copy
}

/**
 * The one player of the app. The <audio> element lives in the app shell,
 * outside the router, and is attached once; the store mirrors its state.
 *
 * The queue is the whole list a song was played from (every id, not just the
 * loaded rows), with the songs already played before `position` and Up Next
 * after it: first the songs added by hand, then the rest of the list. Song
 * details are fetched as the queue gets to them. Playing a song to the end
 * counts a play in the Member's Library.
 */
export const usePlayerStore = defineStore('player', () => {
  let audio: AudioLike | undefined
  let nextKey = 0
  // A newer playList() makes a slow answer from an older one irrelevant.
  let generation = 0

  const queue = shallowRef<QueueEntry[]>([])
  const position = ref(-1)
  const source = ref('')
  const songs = shallowRef(new Map<string, SongRow>())
  const shuffle = ref(false)
  const repeat = ref<RepeatMode>('off')
  const playing = ref(false)
  const elapsed = ref(0)
  const duration = ref(0)
  const volume = ref(1)
  const error = ref<string | null>(null)

  const entry = computed(() => queue.value[position.value])
  const current = computed(() => (entry.value ? songs.value.get(entry.value.id) : undefined))
  const upNext = computed(() => queue.value.slice(position.value + 1))
  const canGoNext = computed(
    () => !!entry.value && (position.value < queue.value.length - 1 || repeat.value === 'all'),
  )
  const nowPlaying = computed<NowPlaying | undefined>(() => {
    if (!entry.value) return undefined
    const song = current.value
    return {
      title: song?.title ?? '',
      artist: song?.artist ?? '',
      album: song?.album ?? '',
      seconds: duration.value || song?.seconds || 0,
      elapsed: elapsed.value,
      artworkUrl: song && artworkUrl(song, 'small'),
    }
  })

  // --- Song details ---------------------------------------------------------

  function remember(rows: SongRow[]): void {
    const next = new Map(songs.value)
    for (const row of rows) next.set(row.id, row)
    songs.value = next
  }

  async function fetchSongs(ids: string[]): Promise<void> {
    for (let i = 0; i < ids.length; i += 500) {
      const params = new URLSearchParams()
      for (const id of ids.slice(i, i + 500)) params.append('ids', id)
      try {
        const { tracks } = await api<{ tracks: TrackRow[] }>(`/tracks?${params}`)
        remember(tracks.map(toSongRow))
      } catch {
        return // Shown as they are, or as blank rows.
      }
    }
  }

  /** Fetch details of queued songs we haven't seen yet. Those that fail are
   * tried again when the queue moves on. */
  function loadSongs(ids: string[]): Promise<void> {
    return fetchSongs([...new Set(ids)].filter((id) => !songs.value.has(id)))
  }

  /** Songs may have other tags or covers: fetch those of the queue again, and
   * forget the others. The song playing isn't interrupted. */
  function refresh(): Promise<void> {
    const queued = new Set(queue.value.map((e) => e.id))
    songs.value = new Map([...songs.value].filter(([id]) => queued.has(id)))
    // Previews aren't Tracks: there's nothing of theirs to fetch.
    return fetchSongs([...songs.value.values()].filter((s) => !s.preview).map((s) => s.id))
  }

  function change(ids: string[], data: Partial<SongRow>): void {
    const known = ids.flatMap((id) => songs.value.get(id) ?? [])
    if (known.length) remember(known.map((song) => ({ ...song, ...data })))
  }

  /** Show a new rating, mark or play count of a song in the queue. */
  function showOwnData(id: string, data: Partial<OwnData>): void {
    change([id], data)
  }

  /** Songs were added to my Library, or removed with what I had on them. */
  function noteAdded(ids: number[]): void {
    change(ids.map(String), { inLibrary: true })
  }

  function noteRemoved(ids: number[]): void {
    change(ids.map(String), { inLibrary: false, rating: 0, mark: null, plays: 0 })
  }

  function loadAround(): void {
    const ids = queue.value.slice(position.value, position.value + 1 + LOOK_AHEAD)
    void loadSongs(ids.map((e) => e.id))
  }

  // --- Building the queue ----------------------------------------------------

  function entries(ids: string[], added: boolean): QueueEntry[] {
    return ids.map((id, order) => ({ key: nextKey++, id, added, order: added ? -1 : order }))
  }

  /** The queue from a list, starting at one of its songs: at `at` when it
   * holds that song (a Playlist can hold it twice), else where it first is. */
  function fromList(
    ids: string[],
    startId: string,
    at?: number,
  ): { list: QueueEntry[]; start: number } {
    const list = entries(ids.includes(startId) ? ids : [startId, ...ids], false)
    const start =
      at !== undefined && ids[at] === startId ? at : list.findIndex((e) => e.id === startId)
    if (!shuffle.value) return { list, start }
    const first = list[start]!
    return { list: [first, ...shuffled(list.filter((e) => e !== first))], start: 0 }
  }

  /**
   * Play a song from a list and queue the rest of the list. `rows` are the
   * songs already loaded; `allIds` fetches every id of the list, which can
   * be much longer, and the queue grows to all of it when it arrives.
   * `at` is the place in `rows` to start from, when the song is there twice.
   */
  async function playList(
    rows: SongRow[],
    startId: string,
    name: string,
    allIds?: () => Promise<string[]>,
    at?: number,
  ): Promise<void> {
    const mine = ++generation
    remember(rows)
    source.value = name
    const { list, start } = fromList(
      rows.map((r) => r.id),
      startId,
      at,
    )
    queue.value = list
    position.value = start
    playCurrent()
    if (!allIds) return
    let ids: string[]
    try {
      ids = await allIds()
    } catch {
      return // Keep playing the loaded songs.
    }
    if (mine !== generation || entry.value?.id !== startId) return
    // Keep the playing song and anything added by hand meanwhile.
    const playingNow = entry.value
    const added = upNext.value.filter((e) => e.added)
    const full = fromList(ids, startId)
    const before = full.list.slice(0, full.start)
    const after = full.list.slice(full.start + 1)
    const order = full.list[full.start]!.order
    queue.value = [...before, { ...playingNow, order }, ...added, ...after]
    position.value = before.length
    loadAround()
  }

  function insert(at: number, rows: SongRow[]): void {
    remember(rows)
    const list = [...queue.value]
    list.splice(
      at,
      0,
      ...entries(
        rows.map((r) => r.id),
        true,
      ),
    )
    queue.value = list
  }

  function startUpNext(rows: SongRow[]): void {
    ++generation
    source.value = 'Up Next'
    queue.value = []
    position.value = 0
    insert(0, rows)
    playCurrent()
  }

  /** Put songs straight after the current one. */
  function playNext(rows: SongRow[]): void {
    if (!rows.length) return
    if (!entry.value) return startUpNext(rows)
    insert(position.value + 1, rows)
    loadAround()
  }

  /** Put songs after the other songs added to Up Next by hand. */
  function addToUpNext(rows: SongRow[]): void {
    if (!rows.length) return
    if (!entry.value) return startUpNext(rows)
    insert(position.value + 1 + upNext.value.filter((e) => e.added).length, rows)
    loadAround()
  }

  /** Move a song within Up Next (indexes count from the next song). Moved
   * among the songs added by hand, or to the very top, it becomes one. */
  function moveUpNext(from: number, to: number): void {
    const coming = [...upNext.value]
    const [moved] = coming.splice(from, 1)
    if (!moved || to < 0 || to > coming.length) return
    const addedCount = coming.filter((e) => e.added).length
    const added = to < addedCount || (to === addedCount && (moved.added || to === 0))
    coming.splice(to, 0, { ...moved, added })
    queue.value = [...queue.value.slice(0, position.value + 1), ...coming]
    loadAround()
  }

  /** Empty Up Next: the current song plays to its end, then playback stops. */
  function clearUpNext(): void {
    ++generation // a list still arriving must not refill it
    queue.value = queue.value.slice(0, position.value + 1)
  }

  /** Jump to a song in Up Next; the songs before it count as played. */
  function playFromUpNext(index: number): void {
    if (index < 0 || index >= upNext.value.length) return
    position.value += index + 1
    playCurrent()
  }

  function removeUpNext(index: number): void {
    const at = position.value + 1 + index
    queue.value = queue.value.filter((_, i) => i !== at)
    loadAround()
  }

  function setShuffle(on: boolean): void {
    shuffle.value = on
    if (!entry.value) return
    const played = queue.value.slice(0, position.value + 1)
    const added = upNext.value.filter((e) => e.added)
    let rest: QueueEntry[]
    if (on) {
      rest = shuffled(upNext.value.filter((e) => !e.added))
    } else {
      // Carry on in list order after the song playing, or the last one
      // played from the list. Songs already played while shuffling come
      // round again, as new entries.
      const last = [...played].reverse().find((e) => !e.added)
      const after = last ? last.order : -1
      const upcoming = upNext.value.filter((e) => !e.added && e.order > after)
      const replay = played
        .filter((e) => !e.added && e.order > after)
        .map((e) => ({ ...e, key: nextKey++ }))
      rest = [...upcoming, ...replay].sort((a, b) => a.order - b.order)
    }
    queue.value = [...played, ...added, ...rest]
    loadAround()
  }

  function cycleRepeat(): void {
    repeat.value = repeat.value === 'off' ? 'all' : repeat.value === 'all' ? 'one' : 'off'
  }

  // --- Playback ---------------------------------------------------------------

  function attach(element: AudioLike): void {
    audio = element
    audio.volume = volume.value
    audio.addEventListener('playing', () => (playing.value = true))
    audio.addEventListener('pause', () => (playing.value = false))
    audio.addEventListener('timeupdate', () => (elapsed.value = element.currentTime))
    audio.addEventListener('durationchange', () => {
      if (Number.isFinite(element.duration)) duration.value = element.duration
    })
    audio.addEventListener('ended', ended)
    audio.addEventListener('error', () => {
      if (!entry.value) return
      playing.value = false
      error.value = `Can't play “${current.value?.title ?? 'this song'}”.`
    })
    connectMediaSession()
  }

  function start(): void {
    audio?.play().catch(() => {
      // Refused (e.g. no user gesture) or interrupted by the next song: the
      // 'error' and 'pause' events say what the element is doing.
    })
  }

  function playCurrent(): void {
    if (!audio || !entry.value) return
    elapsed.value = 0
    duration.value = 0
    error.value = null
    const preview = songs.value.get(entry.value.id)?.preview
    audio.src = preview?.streamUrl ?? `/api/tracks/${entry.value.id}/stream`
    start()
    loadAround()
  }

  /** Carry on. After an error the element is of no use until it gets its
   * address again, so the song starts over from where it was. */
  function resume(): void {
    if (!error.value) return start()
    const at = elapsed.value
    playCurrent()
    seek(at)
  }

  function toggle(): void {
    if (!audio || !entry.value) return
    // An element that failed doesn't count as paused.
    if (audio.paused || error.value) resume()
    else audio.pause()
  }

  function seek(seconds: number): void {
    if (!audio || !entry.value) return
    audio.currentTime = seconds
    elapsed.value = seconds
  }

  function setVolume(level: number): void {
    volume.value = level
    if (audio) audio.volume = level
  }

  function next(): void {
    if (!canGoNext.value) return
    position.value = position.value < queue.value.length - 1 ? position.value + 1 : 0
    playCurrent()
  }

  function previous(): void {
    if (!entry.value) return
    if (elapsed.value > RESTART_AFTER || position.value === 0) {
      seek(0)
      return
    }
    position.value -= 1
    playCurrent()
  }

  async function ended(): Promise<void> {
    const song = entry.value
    if (!song) return
    if (!songs.value.get(song.id)?.preview) void countPlay(song.id)
    if (repeat.value === 'one') {
      seek(0)
      start()
    } else if (canGoNext.value) {
      next()
    } else {
      // The end of the queue: stay on the last song, ready to play again.
      playing.value = false
      seek(0)
    }
  }

  async function countPlay(id: string): Promise<void> {
    try {
      const { plays } = await api<{ plays: number }>(`/library/${id}/plays`, { method: 'POST' })
      showEverywhere(id, { plays })
    } catch {
      // Not in my Library (nothing to count), or a lost count that isn't
      // worth interrupting the music for.
    }
  }

  /** Drop songs that no longer exist, deleted from the Collection. When the
   * song playing is one of them, stop: its file is gone. */
  function forget(ids: string[]): void {
    const gone = new Set(ids)
    if (entry.value && gone.has(entry.value.id)) return stop()
    const before = queue.value.slice(0, position.value).filter((e) => gone.has(e.id)).length
    queue.value = queue.value.filter((e) => !gone.has(e.id))
    position.value -= before
    loadAround()
  }

  /** Stop and empty the queue, e.g. when someone else logs in. */
  function stop(): void {
    ++generation
    queue.value = []
    position.value = -1
    source.value = ''
    songs.value = new Map()
    playing.value = false
    elapsed.value = duration.value = 0
    error.value = null
    if (audio) {
      audio.pause()
      audio.removeAttribute('src')
      audio.load()
    }
  }

  // --- Lock screen and headphones --------------------------------------------

  function connectMediaSession(): void {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return
    const session = navigator.mediaSession
    session.setActionHandler('play', resume)
    session.setActionHandler('pause', () => audio?.pause())
    session.setActionHandler('nexttrack', next)
    session.setActionHandler('previoustrack', previous)
    session.setActionHandler('seekto', (details) => {
      if (details.seekTime !== undefined) seek(details.seekTime)
    })
    watch(current, (song) => {
      const artwork = song && artworkUrl(song, 'medium')
      session.metadata = song
        ? new MediaMetadata({
            title: song.title,
            artist: song.artist,
            album: song.album,
            artwork: artwork ? [{ src: artwork }] : [],
          })
        : null
    })
    watch(playing, (on) => (session.playbackState = on ? 'playing' : 'paused'))
  }

  return {
    queue,
    position,
    source,
    songs,
    shuffle,
    repeat,
    playing,
    elapsed,
    duration,
    volume,
    error,
    current,
    upNext,
    canGoNext,
    nowPlaying,
    attach,
    playList,
    playNext,
    addToUpNext,
    moveUpNext,
    removeUpNext,
    playFromUpNext,
    clearUpNext,
    setShuffle,
    cycleRepeat,
    toggle,
    seek,
    setVolume,
    next,
    previous,
    stop,
    forget,
    loadSongs,
    refresh,
    noteAdded,
    noteRemoved,
    showOwnData,
  }
})
