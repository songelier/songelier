// Big selections go to the server in parts, as it takes at most so many songs in
// one request (#61).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { songCount } from '@/music'
import { inParts, MOST_AT_ONCE, MOST_IN_A_FORM } from '@/parts'
import { previewDeletion } from '../deletion'
import { setCollectionArtwork } from '../edits'
import { usePlaylistsStore } from '../playlists'
import { addToLibrary } from '../songChanges'
import { apiError, stubServer } from './fakeServer'

const many = (count: number) => Array.from({ length: count }, (_, i) => i + 1)

/** What each request sent: its address and how many songs it named. */
function sent(server: ReturnType<typeof stubServer>): [string, number][] {
  return server.mock.calls.map(([url, init]) => {
    const body = init?.body
    if (body instanceof FormData) return [url, body.getAll('track_ids').length]
    const json = typeof body === 'string' ? JSON.parse(body) : {}
    return [url, (json.track_ids ?? json.entry_ids ?? json.ids ?? []).length]
  })
}

const playlist = (id: number) => ({ id, name: 'Long', songs: 0, seconds: 0, entries: [] })

describe('big selections', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('are cut into parts, and nothing is still sent once', () => {
    expect(inParts([1, 2, 3, 4, 5], 2)).toEqual([[1, 2], [3, 4], [5]])
    expect(inParts([])).toEqual([[]])
  })

  it('go into my Library in parts', async () => {
    const server = stubServer(() => Response.json({ added: 0 }))

    expect(await addToLibrary(many(MOST_AT_ONCE + 1))).toBeNull()

    expect(sent(server)).toEqual([
      ['/api/library/add', MOST_AT_ONCE],
      ['/api/library/add', 1],
    ])
  })

  it('make a Playlist with the first part, and add the rest to it', async () => {
    const server = stubServer((_method, url) =>
      Response.json(playlist(url === '/api/playlists' ? 7 : Number(url.split('/')[3]))),
    )

    const made = await usePlaylistsStore().create('Long', many(MOST_AT_ONCE + 1))

    expect(made?.id).toBe(7)
    expect(sent(server)).toEqual([
      ['/api/playlists', MOST_AT_ONCE],
      ['/api/playlists/7/add', 1],
    ])
  })

  it('say why when a Playlist has no room for them', async () => {
    const full = 'A Playlist holds at most 10,000 songs, and this one has room for 3 more.'
    stubServer((method) => (method === 'GET' ? Response.json(playlist(7)) : apiError(400, full)))
    const playlists = usePlaylistsStore()

    expect(await playlists.addSongs(7, many(5))).toBeNull()

    expect(playlists.error).toBe(full)
  })

  it('get a cover in parts small enough for a form', async () => {
    const server = stubServer(() => Response.json({ id: 1, kind: 'set_artwork', status: 'queued' }))
    const image = new File(['png'], 'cover.png', { type: 'image/png' })

    expect(await setCollectionArtwork(many(MOST_IN_A_FORM + 1), image)).toBeNull()

    expect(sent(server)).toEqual([
      ['/api/collection/artwork', MOST_IN_A_FORM],
      ['/api/collection/artwork', 1],
    ])
  })

  it('are deleted from the Collection only up to one part at a time', async () => {
    const server = stubServer(() => Response.json({ songs: 0, members: [] }))

    const found = await previewDeletion(many(MOST_AT_ONCE + 1))

    expect(found.error).toBe(`Delete at most ${songCount(MOST_AT_ONCE)} at a time.`)
    expect(server).not.toHaveBeenCalled()
  })
})
