import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useLibraryArtistsStore } from '../browse'
import { deleteFromCollection } from '../deletion'
import { type AudioLike, usePlayerStore } from '../player'
import { usePlaylistsStore } from '../playlists'
import {
  addAllToLibrary,
  addToLibrary,
  removeAllFromLibrary,
  removeFromLibrary,
  setOwnData,
  songsSaved,
} from '../songChanges'
import {
  toSongRow,
  type TrackRow,
  useCollectionByAlbumStore,
  useCollectionPartStore,
  useCollectionStore,
  useLibraryStore,
} from '../trackList'
import { apiError, stubServer } from './fakeServer'

const ALBUM = 'album 0\u001fthe owls'

/** Ten songs to an Album, all by one artist. */
function track(id: number): TrackRow {
  const album = `Album ${Math.floor(id / 10)}`
  return {
    id,
    title: `Song ${id}`,
    artist: 'The Owls',
    album,
    album_key: `${album.toLowerCase()}\u001fthe owls`,
    album_artist: 'The Owls',
    year: 1990,
    disc_number: 1,
    track_number: id % 10,
    seconds: 100,
    has_artwork: false,
    imported_by: 'michael',
    imported_at: '2026-12-11T09:00:00',
    in_library: true,
    in_inbox: false,
    rating: 0,
    mark: null,
    plays: 0,
    added_at: '2026-12-11T09:00:00',
  }
}

/** A server that remembers: a Collection of `size` songs, all in my Library
 * but `outside`, and one Playlist, "Mix". */
function serve(size: number, { outside = [] as number[], mix = [] as number[] } = {}) {
  const state = {
    songs: Array.from({ length: size }, (_, id) => track(id)),
    mix,
    /** What it was asked, as method and address. */
    asked: [] as string[],
    /** Answer changes with this, if set. */
    refuse: null as (() => Response) | null,
  }
  for (const id of outside) state.songs[id]!.in_library = false

  function list(url: URL): TrackRow[] {
    const album = url.searchParams.get('album')
    return state.songs.filter(
      (s) =>
        (s.in_library || !url.pathname.startsWith('/api/library')) &&
        (!album || s.album_key === album),
    )
  }
  function playlist() {
    const entries = state.mix.map((id, i) => ({
      ...state.songs.find((s) => s.id === id)!,
      entry_id: 100 + i,
    }))
    return { id: 1, name: 'Mix', songs: entries.length, seconds: entries.length * 100, entries }
  }

  stubServer((method, address, body) => {
    const url = new URL(address, 'http://x')
    state.asked.push(`${method} ${address}`)
    if (method !== 'GET' && state.refuse) return state.refuse()
    const ids = new Set((body as { track_ids?: number[] })?.track_ids)
    const chosen = state.songs.filter((s) => ids.has(s.id))
    switch (`${method} ${url.pathname}`) {
      case 'POST /api/library/add':
        for (const s of chosen) s.in_library = true
        return Response.json({ added: ids.size })
      case 'POST /api/library/remove':
        for (const s of chosen) Object.assign(s, { in_library: false, rating: 0, mark: null })
        state.mix = state.mix.filter((id) => !ids.has(id))
        return Response.json({ removed: ids.size })
      case 'POST /api/collection/delete':
        state.songs = state.songs.filter((s) => !ids.has(s.id))
        state.mix = state.mix.filter((id) => !ids.has(id))
        return Response.json({ deleted: ids.size })
      case 'POST /api/playlists/1/add':
        state.mix.push(...ids)
        for (const s of chosen) s.in_library = true
        return Response.json(playlist())
      case 'GET /api/playlists/1':
        return Response.json(playlist())
      case 'GET /api/playlists':
        return Response.json({ playlists: [playlist()] })
      case 'GET /api/library/artists':
        return Response.json({ total: 1, artists: [{ key: 'the owls', songs: list(url).length }] })
      case 'GET /api/library/ids':
      case 'GET /api/collection/ids':
        return Response.json({ ids: list(url).map((s) => s.id) })
      case 'GET /api/tracks': {
        const wanted = url.searchParams.getAll('ids').map(Number)
        return Response.json({ tracks: state.songs.filter((s) => wanted.includes(s.id)) })
      }
    }
    if (method === 'PATCH') {
      const song = state.songs.find((s) => s.id === Number(url.pathname.split('/').at(-1)))!
      Object.assign(song, body)
      return Response.json({ rating: song.rating, mark: song.mark })
    }
    const all = list(url)
    const offset = Number(url.searchParams.get('offset'))
    return Response.json({
      total: all.length,
      total_albums: new Set(all.map((s) => s.album_key)).size,
      total_seconds: all.length * 100,
      tracks: all.slice(offset, offset + Number(url.searchParams.get('limit'))),
    })
  })
  return state
}

/** A player with these songs in its queue, the first of them playing. */
function play(...ids: number[]) {
  const audio = Object.assign(new EventTarget(), {
    src: '',
    currentTime: 0,
    duration: NaN,
    paused: false,
    volume: 1,
    play: vi.fn<() => Promise<void>>(async () => {}),
    pause: vi.fn<() => void>(),
    load: vi.fn<() => void>(),
    removeAttribute: vi.fn<() => void>(),
  })
  const player = usePlayerStore()
  player.attach(audio as unknown as AudioLike)
  const rows = ids.map((id) => toSongRow(track(id)))
  player.playList(rows, rows[0]!.id, 'My Library')
  return { player, audio }
}

const unreachable = () => {
  throw new TypeError('Failed to fetch')
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

describe('my Library', () => {
  it('shows an Album added on its page in the lists left open', async () => {
    const server = serve(30, { outside: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9] })
    const page = useCollectionPartStore()
    const collection = useCollectionByAlbumStore()
    const library = useLibraryStore()
    const artists = useLibraryArtistsStore()
    await Promise.all([collection.load(), library.load(), artists.load()])
    await page.show({ album: ALBUM })
    const { player } = play(0)
    player.noteRemoved([0])

    expect(await addAllToLibrary({ album: ALBUM })).toBeNull()

    expect(page.rows.every((r) => r.inLibrary)).toBe(true)
    expect(collection.rows.every((r) => r.inLibrary)).toBe(true)
    expect(player.current!.inLibrary).toBe(true)
    await vi.waitFor(() => expect(library.total).toBe(30))
    expect(library.rows[0]!.title).toBe('Song 0')
    await vi.waitFor(() => expect(artists.rows[0]!.songs).toBe(30))
    expect(server.songs.every((s) => s.in_library)).toBe(true)
  })

  it('takes removed songs out everywhere, with what I had on them', async () => {
    const server = serve(30, { mix: [1, 12, 1] })
    server.songs[1]!.rating = 5
    const collection = useCollectionStore()
    const library = useLibraryStore()
    const playlists = usePlaylistsStore()
    await Promise.all([collection.load(), library.load(), playlists.load()])
    await playlists.openPlaylist(1)
    expect(playlists.playlists[0]!.songs).toBe(3)
    const { player } = play(1)

    expect(await removeAllFromLibrary({ album: ALBUM })).toBeNull()

    expect(library.rows).toHaveLength(20)
    expect([library.total, library.totalAlbums, library.totalSeconds]).toEqual([20, 2, 2000])
    expect(collection.rows).toHaveLength(30)
    expect(collection.rows[1]).toMatchObject({ inLibrary: false, rating: 0 })
    expect(player.current).toMatchObject({ inLibrary: false, rating: 0 })
    await vi.waitFor(() => expect(playlists.playlists[0]!.songs).toBe(1))
    await vi.waitFor(() => expect(playlists.open!.rows.map((r) => r.id)).toEqual(['12']))
  })

  it('counts a long list right when songs further on leave it', async () => {
    serve(450)
    const library = useLibraryStore()
    await library.load()

    await removeFromLibrary([0, 449])

    await vi.waitFor(() => expect(library.total).toBe(448))
    expect(library.rows).toHaveLength(200)
    expect(library.rows[0]!.id).toBe('1')
  })

  it('changes nothing when the server is out of reach', async () => {
    const server = serve(10, { outside: [0] })
    const collection = useCollectionStore()
    await collection.load()
    server.refuse = unreachable

    expect(await addToLibrary([0])).toMatch(/Can't reach the server/)
    expect(await removeFromLibrary([1])).toMatch(/Can't reach the server/)
    expect(collection.rows.slice(0, 2).map((r) => r.inLibrary)).toEqual([false, true])
    stubServer(unreachable)
    expect(await addAllToLibrary({ album: ALBUM })).toMatch(/Can't reach the server/)
  })
})

describe('rating and marking', () => {
  /** Song 7 in every place, and only in some of them listed. */
  async function everywhere() {
    const server = serve(10, { mix: [7, 7] })
    const collection = useCollectionStore()
    const playlists = usePlaylistsStore()
    await collection.load()
    await playlists.openPlaylist(1)
    const { player } = play(7)
    const shown = () =>
      [...playlists.open!.rows, collection.rows[7]!, player.current!].map((r) => [r.rating, r.mark])
    return { server, shown }
  }

  it('shows at once in the lists, the open Playlist and the player', async () => {
    const { server, shown } = await everywhere()

    const saving = setOwnData('7', { rating: 4 })
    expect(shown()).toEqual(Array(4).fill([4, null]))
    expect(await saving).toBeNull()
    expect(server.songs[7]!.rating).toBe(4)

    // The server's answer has the last word.
    server.songs[7]!.rating = 2
    expect(await setOwnData('7', { mark: 'loved' })).toBeNull()
    expect(shown()).toEqual(Array(4).fill([2, 'loved']))
  })

  it('is undone in all of them when the server refuses', async () => {
    const { server, shown } = await everywhere()
    await setOwnData('7', { rating: 3 })

    server.refuse = () => apiError(404, 'Not in your Library.')
    const saving = setOwnData('7', { rating: 5, mark: 'disliked' })
    expect(shown()).toEqual(Array(4).fill([5, 'disliked']))
    expect(await saving).toBe('Only songs in your Library can be rated.')
    expect(shown()).toEqual(Array(4).fill([3, null]))

    server.refuse = unreachable
    expect(await setOwnData('7', { rating: 1 })).toMatch(/Can't reach the server/)
    expect(shown()).toEqual(Array(4).fill([3, null]))
  })
})

describe('the Collection', () => {
  it('shows new tags and covers in the player without interrupting the song', async () => {
    const server = serve(10, { mix: [2] })
    const playlists = usePlaylistsStore()
    await playlists.openPlaylist(1)
    const { player, audio } = play(2, 3)
    const { src } = audio
    for (const id of [2, 3])
      Object.assign(server.songs[id]!, { title: `New ${id}`, has_artwork: true })
    const cover = player.nowPlaying!.artworkUrl

    await songsSaved({ covers: true })

    expect(player.nowPlaying!.title).toBe('New 2')
    expect(player.nowPlaying!.artworkUrl).not.toBe(cover)
    expect(player.songs.get('3')!.title).toBe('New 3')
    expect(playlists.open!.rows[0]!.title).toBe('New 2')
    expect(audio.src).toBe(src)
    expect(audio.play).toHaveBeenCalledTimes(1)
    expect(audio.pause).not.toHaveBeenCalled()
  })

  it('keeps the length of a long list, with its search and order', async () => {
    const server = serve(900, { outside: [899] })
    const library = useLibraryStore()
    await library.sortBy('title')
    await library.find('owls')
    while (library.rows.length < 600) await library.loadMore()
    const lengths = new Set<number>()

    // Edited, deleted, and added by way of a Playlist.
    server.songs[0]!.title = 'New'
    server.asked = []
    const saving = songsSaved()
    lengths.add(library.rows.length) // what it shows stays meanwhile
    await saving
    lengths.add(library.rows.length)
    expect(library.rows[0]!.title).toBe('New')
    expect(server.asked.filter((asked) => asked.includes('/library'))).toEqual([
      'GET /api/library?q=owls&sort=title&descending=false&offset=0&limit=500',
      'GET /api/library?q=owls&sort=title&descending=false&offset=500&limit=100',
    ])
    expect(await deleteFromCollection([5])).toBeNull()
    lengths.add(library.rows.length)
    expect(library.total).toBe(898)
    await usePlaylistsStore().addSongs(1, [899])
    await vi.waitFor(() => expect(library.total).toBe(899))
    lengths.add(library.rows.length)

    expect([...lengths]).toEqual([600])
    await library.loadMore()
    expect(library.rows).toHaveLength(800)
    expect(new Set(library.rows.map((r) => r.id)).size).toBe(800)
  })

  it('loads nothing again when songs of mine go into a Playlist', async () => {
    const server = serve(10)
    await useLibraryStore().load()
    await usePlaylistsStore().openPlaylist(1)
    server.asked = []

    await usePlaylistsStore().addSongs(1, [3])

    expect(server.asked).toEqual(['POST /api/playlists/1/add'])
  })
})
