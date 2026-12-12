import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import type { SongRow } from '@/music'
import { deleteFromCollection, previewDeletion } from '../deletion'
import { usePlayerStore } from '../player'
import { apiError, stubServer } from './fakeServer'

function song(id: number): SongRow {
  return {
    id: String(id),
    title: `Song ${id}`,
    artist: 'Dire Straits',
    album: 'Brothers in Arms',
    albumKey: 'brothers in arms\u001fdire straits',
    albumArtist: 'Dire Straits',
    seconds: 200,
    rating: 0,
    plays: 0,
    inLibrary: true,
  }
}

/** The requests sent, as method, address and body. */
function sent(server: ReturnType<typeof stubServer>) {
  return server.mock.calls.map(([url, init]) => [
    init?.method ?? 'GET',
    url,
    init?.body ? JSON.parse(init.body as string) : undefined,
  ])
}

describe('deleting from the Collection', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('previews whose Libraries hold the songs', async () => {
    const preview = { songs: 2, members: [{ username: 'mette', songs: 1, playlists: 1 }] }
    const server = stubServer(() => Response.json(preview))

    expect(await previewDeletion([1, 2])).toEqual({ preview, error: null })
    expect(sent(server)).toEqual([
      ['POST', '/api/collection/delete/preview', { track_ids: [1, 2] }],
    ])
  })

  it('confirms the deletion and drops the songs from the queue', async () => {
    const server = stubServer((_method, url) =>
      url === '/api/collection/delete' ? Response.json({ deleted: 1 }) : Response.json({}),
    )
    const player = usePlayerStore()
    player.playList([song(1), song(2)], '1', 'the Collection')

    expect(await deleteFromCollection([2])).toBeNull()

    expect(sent(server)).toContainEqual([
      'POST',
      '/api/collection/delete',
      { track_ids: [2], confirm: true },
    ])
    expect(player.queue.map((e) => e.id)).toEqual(['1'])
  })

  it("passes on the server's reason when it's refused", async () => {
    stubServer(() => apiError(403, 'Only Admins can delete songs from the Collection.'))

    expect(await deleteFromCollection([2])).toBe(
      'Only Admins can delete songs from the Collection.',
    )
    expect((await previewDeletion([2])).error).toBe(
      'Only Admins can delete songs from the Collection.',
    )
  })
})
