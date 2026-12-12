import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { type ArtistRow, useCollectionArtistsStore } from '../browse'
import { stubServer } from './fakeServer'

function artist(n: number): ArtistRow {
  return {
    key: `artist ${n}`,
    name: `Artist ${n}`,
    albums: 2,
    songs: 20,
    seconds: 4800,
    in_library: 0,
  }
}

/** A Collection of `total` artists, answering the paging parameters. */
function serveArtists(total: number) {
  const urls: URL[] = []
  stubServer((_method, url) => {
    const asked = new URL(url, 'http://x')
    urls.push(asked)
    const offset = Number(asked.searchParams.get('offset'))
    const limit = Number(asked.searchParams.get('limit'))
    const count = Math.max(0, Math.min(limit, total - offset))
    return Response.json({
      total,
      artists: Array.from({ length: count }, (_, i) => artist(offset + i)),
    })
  })
  return urls
}

describe('artist lists', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('loads artists a page at a time', async () => {
    const urls = serveArtists(250)
    const artists = useCollectionArtistsStore()

    await artists.load({})
    expect(artists.rows).toHaveLength(200)
    expect(artists.hasMore).toBe(true)
    await artists.loadMore()

    expect(artists.rows).toHaveLength(250)
    expect(artists.hasMore).toBe(false)
    expect(urls.map((u) => u.pathname)).toEqual([
      '/api/collection/artists',
      '/api/collection/artists',
    ])
  })

  it('starts over when asked for one artist', async () => {
    const urls = serveArtists(3)
    const artists = useCollectionArtistsStore()
    await artists.load({})

    const loading = artists.load({ artist: 'artist 1' })
    expect(artists.rows).toEqual([]) // no flash of the previous list
    await loading

    expect(urls.at(-1)?.searchParams.get('artist')).toBe('artist 1')
  })
})
