import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { rowKey } from '@/music'
import { usePlaylistsStore } from '../playlists'
import { useCollectionStore, type TrackRow } from '../trackList'
import { apiError, stubServer } from './fakeServer'

function track(id: number, title: string): TrackRow {
  return {
    id,
    title,
    artist: 'Dire Straits',
    album: 'Brothers in Arms',
    album_key: 'brothers in arms\u001fdire straits',
    album_artist: 'Dire Straits',
    year: 1985,
    disc_number: 1,
    track_number: id,
    seconds: 200,
    has_artwork: false,
    imported_by: 'michael',
    imported_at: '2026-12-11T10:00:00',
    in_library: true,
    in_inbox: false,
    rating: 0,
    mark: null,
    plays: 0,
    added_at: '2026-12-11T10:00:00',
  }
}

/** A Playlist as the server answers, its entries numbered from 100. */
function answer(id: number, name: string, tracks: TrackRow[]) {
  return {
    id,
    name,
    songs: tracks.length,
    seconds: tracks.length * 200,
    entries: tracks.map((t, i) => ({ ...t, entry_id: 100 + i })),
  }
}

const walk = track(3, 'Walk of Life')
const ride = track(4, 'Ride Across the River')

describe('playlists store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('opens a Playlist with each place in it told apart', async () => {
    stubServer(() => Response.json(answer(1, 'Sunday morning', [walk, ride, walk])))
    const playlists = usePlaylistsStore()

    await playlists.openPlaylist(1)

    const rows = playlists.open!.rows
    expect(rows.map((r) => [r.id, r.title])).toEqual([
      ['3', 'Walk of Life'],
      ['4', 'Ride Across the River'],
      ['3', 'Walk of Life'],
    ])
    expect(rows.map(rowKey)).toEqual(['100', '101', '102'])
    expect(playlists.playlists).toEqual([{ id: 1, name: 'Sunday morning', songs: 3, seconds: 600 }])
  })

  it('keeps the sidebar sorted by name as Playlists are made and renamed', async () => {
    // New Playlists get ids 1, 2 ...; a rename answers for the id in the address.
    let made = 0
    const server = stubServer((method, url, body) => {
      const { name } = (body ?? {}) as { name?: string }
      if (method === 'GET') return Response.json({ playlists: [] })
      if (method === 'POST') return Response.json(answer(++made, name!, []), { status: 201 })
      return Response.json(answer(Number(url.split('/').at(-1)), name!, []))
    })
    const playlists = usePlaylistsStore()
    await playlists.load()

    await playlists.create('Road trip')
    await playlists.create('abba')
    expect(playlists.playlists.map((p) => p.name)).toEqual(['abba', 'Road trip'])

    await playlists.rename(2, 'Zydeco')
    expect(playlists.playlists.map((p) => p.name)).toEqual(['Road trip', 'Zydeco'])
    expect(server).toHaveBeenLastCalledWith(
      '/api/playlists/2',
      expect.objectContaining({ method: 'PATCH' }),
    )
  })

  it('sends drops and moves as entry ids, and shows the new order', async () => {
    const server = stubServer((_, url) =>
      Response.json(
        url.endsWith('/move') ? answer(1, 'Mix', [ride, walk]) : answer(1, 'Mix', [walk, ride]),
      ),
    )
    const playlists = usePlaylistsStore()
    await playlists.openPlaylist(1)

    await playlists.move(1, ['101'], '100')

    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({
      entry_ids: [101],
      before: 100,
    })
    expect(playlists.open!.rows.map((r) => r.title)).toEqual([
      'Ride Across the River',
      'Walk of Life',
    ])
  })

  it('marks songs added through a Playlist as in my Library', async () => {
    stubServer((_, url) => {
      if (url.startsWith('/api/collection')) {
        return Response.json({
          total: 1,
          total_albums: 1,
          total_seconds: 200,
          tracks: [{ ...ride, in_library: false }],
        })
      }
      // Not in the Playlist yet; then it is.
      return Response.json(answer(1, 'Mix', url.endsWith('/add') ? [ride] : []))
    })
    const collection = useCollectionStore()
    await collection.load()
    const playlists = usePlaylistsStore()

    await playlists.addSongs(1, [ride.id])

    expect(collection.tracks[0]!.in_library).toBe(true)
  })

  it('says so when a Playlist is gone, and drops it from the sidebar', async () => {
    stubServer((_, url) =>
      url === '/api/playlists'
        ? Response.json({ playlists: [{ id: 9, name: 'Old', songs: 0, seconds: 0 }] })
        : apiError(404, 'No such Playlist.'),
    )
    const playlists = usePlaylistsStore()
    await playlists.load()

    await playlists.openPlaylist(9)

    expect(playlists.error).toBe('That Playlist is gone.')
    expect(playlists.playlists).toEqual([])
  })

  it('asks before adding songs already in the Playlist, and can skip them', async () => {
    const server = stubServer((_, url) =>
      Response.json(answer(1, 'Mix', url.endsWith('/add') ? [walk, ride] : [walk])),
    )
    const playlists = usePlaylistsStore()

    const adding = playlists.addSongs(1, [walk.id, ride.id])
    await vi.waitFor(() => expect(playlists.duplicates).not.toBeNull())
    expect(playlists.duplicates).toMatchObject({
      playlist: 'Mix',
      repeats: ['Walk of Life'],
      songs: 2,
    })
    playlists.answerDuplicates('skip')
    await adding

    expect(playlists.duplicates).toBeNull()
    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({
      track_ids: [ride.id],
      before: null,
    })
  })

  it('adds nothing when the question is cancelled', async () => {
    const server = stubServer(() => Response.json(answer(1, 'Mix', [walk])))
    const playlists = usePlaylistsStore()

    const adding = playlists.addSongs(1, [walk.id])
    await vi.waitFor(() => expect(playlists.duplicates).not.toBeNull())
    playlists.answerDuplicates('cancel')

    expect(await adding).toBeNull()
    expect(server.mock.calls.map(([url]) => url)).toEqual(['/api/playlists/1'])
  })
})
