import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import {
  PAGE_SIZE,
  useCollectionPartStore,
  useCollectionStore,
  useLibraryPartStore,
  useLibraryStore,
  type TrackRow,
} from '../trackList'
import { apiError, stubServer } from './fakeServer'

function track(id: number, inLibrary = true): TrackRow {
  return {
    id,
    title: `Song ${id}`,
    artist: 'Depeche Mode',
    album: 'Violator',
    album_key: 'violator\u001fdepeche mode',
    album_artist: 'Depeche Mode',
    year: 1990,
    disc_number: 1,
    track_number: id,
    seconds: 300,
    has_artwork: false,
    imported_by: 'michael',
    imported_at: '2026-12-11T09:00:00',
    in_library: inLibrary,
    rating: 0,
    mark: null,
    plays: 0,
    added_at: inLibrary ? '2026-12-11T09:00:00' : null,
  }
}

/** A Library of `total` Tracks, answering the paging parameters. */
function serveLibrary(total: number) {
  return stubServer((_method, url) => {
    const params = new URL(url, 'http://x').searchParams
    const offset = Number(params.get('offset'))
    const limit = Number(params.get('limit'))
    const ids = Array.from(
      { length: Math.max(0, Math.min(limit, total - offset)) },
      (_, i) => offset + i,
    )
    return Response.json({ total, total_seconds: total * 300, tracks: ids.map((id) => track(id)) })
  })
}

describe('library store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('loads the first page', async () => {
    serveLibrary(3)
    const library = useLibraryStore()

    await library.load()

    expect(library.rows.map((r) => r.id)).toEqual(['0', '1', '2'])
    expect(library.total).toBe(3)
    expect(library.totalSeconds).toBe(900)
    expect(library.hasMore).toBe(false)
    expect(library.loaded).toBe(true)
  })

  it('loads more pages until it has everything', async () => {
    const fetchMock = serveLibrary(PAGE_SIZE + 5)
    const library = useLibraryStore()
    await library.load()
    expect(library.hasMore).toBe(true)

    await library.loadMore()
    await library.loadMore()

    expect(library.tracks).toHaveLength(PAGE_SIZE + 5)
    expect(library.hasMore).toBe(false)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('sorts by a column, and reverses on the second choice', async () => {
    const fetchMock = serveLibrary(2)
    const library = useLibraryStore()

    await library.sortBy('title')
    expect(fetchMock.mock.lastCall?.[0]).toContain('sort=title&descending=false')

    await library.sortBy('title')
    expect(fetchMock.mock.lastCall?.[0]).toContain('sort=title&descending=true')

    await library.sortBy('plays')
    expect(library.sort).toEqual({ key: 'plays', descending: true })
  })

  it('drops answers that arrive after a newer reload', async () => {
    const answers: ((r: Response) => void)[] = []
    stubServer(() => new Promise((resolve) => answers.push(resolve)))
    const library = useLibraryStore()

    const first = library.load()
    const second = library.sortBy('title')
    answers[1]!(
      Response.json({ total: 1, total_albums: 1, total_seconds: 300, tracks: [track(1)] }),
    )
    answers[0]!(
      Response.json({ total: 1, total_albums: 1, total_seconds: 300, tracks: [track(0)] }),
    )
    await Promise.all([first, second])

    expect(library.tracks.map((t) => t.id)).toEqual([1])
  })
})

describe('library actions', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('adds Collection Tracks to my Library and marks them', async () => {
    const posted: unknown[] = []
    stubServer((method, url, body) => {
      if (method === 'POST') {
        posted.push([url, body])
        return Response.json({ added: 2 })
      }
      return Response.json({
        total: 3,
        total_seconds: 900,
        tracks: [0, 1, 2].map((id) => track(id, false)),
      })
    })
    const collection = useCollectionStore()
    await collection.load()

    expect(await collection.addToLibrary([0, 2])).toBeNull()

    expect(posted).toEqual([['/api/library/add', { track_ids: [0, 2] }]])
    expect(collection.rows.map((r) => r.inLibrary)).toEqual([true, false, true])
  })

  it('removing in the Collection keeps the rows', async () => {
    stubServer((method) =>
      method === 'POST'
        ? Response.json({ removed: 1 })
        : Response.json({
            total: 2,
            total_albums: 1,
            total_seconds: 600,
            tracks: [track(0), track(1)],
          }),
    )
    const collection = useCollectionStore()
    await collection.load()

    await collection.removeFromLibrary([1])

    expect(collection.rows.map((r) => [r.id, r.inLibrary])).toEqual([
      ['0', true],
      ['1', false],
    ])
    expect(collection.total).toBe(2)
  })

  it('removing in my Library drops the rows', async () => {
    stubServer((method) =>
      method === 'POST'
        ? Response.json({ removed: 1 })
        : Response.json({
            total: 2,
            total_albums: 1,
            total_seconds: 600,
            tracks: [track(0), track(1)],
          }),
    )
    const library = useLibraryStore()
    await library.load()

    await library.removeFromLibrary([1])

    expect(library.rows.map((r) => r.id)).toEqual(['0'])
    expect(library.total).toBe(1)
    expect(library.totalSeconds).toBe(300)
  })

  it('says when the server could not be reached', async () => {
    stubServer(() => {
      throw new TypeError('Failed to fetch')
    })

    expect(await useCollectionStore().addToLibrary([1])).toMatch(/Can't reach the server/)
  })
})

describe('all ids', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('uses the loaded songs when the whole list is loaded', async () => {
    const fetchMock = stubServer(() =>
      Response.json({
        total: 2,
        total_albums: 1,
        total_seconds: 600,
        tracks: [track(0), track(1)],
      }),
    )
    const library = useLibraryStore()
    await library.load()

    expect(await library.allIds()).toEqual(['0', '1'])
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('asks the server for a longer list, in the same order', async () => {
    const asked: string[] = []
    stubServer((_method, url) => {
      asked.push(url)
      return url.includes('/ids')
        ? Response.json({ ids: [5, 4, 3] })
        : Response.json({ total: 3, total_albums: 1, total_seconds: 900, tracks: [track(5)] })
    })
    const collection = useCollectionStore()
    await collection.sortBy('title')

    expect(await collection.allIds()).toEqual(['5', '4', '3'])
    expect(asked.at(-1)).toBe('/api/collection/ids?sort=title&descending=false')
  })
})

describe('rating and marking', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  async function bothLists(answer: (body: unknown) => Response | Promise<Response>) {
    const sent: unknown[] = []
    stubServer((method, url, body) => {
      if (method === 'PATCH') {
        sent.push([url, body])
        return answer(body)
      }
      return Response.json({ total: 1, total_albums: 1, total_seconds: 300, tracks: [track(7)] })
    })
    const library = useLibraryStore()
    const collection = useCollectionStore()
    await library.load()
    await collection.load()
    return { library, collection, sent }
  }

  it('shows a new rating at once, in my Library and the Collection', async () => {
    let release!: () => void
    const { library, collection, sent } = await bothLists(
      () =>
        new Promise((resolve) => {
          release = () => resolve(Response.json({ rating: 4, mark: null }))
        }),
    )

    const saving = library.setOwnData('7', { rating: 4 })
    expect(library.rows[0]!.rating).toBe(4)
    expect(collection.rows[0]!.rating).toBe(4)
    release()

    expect(await saving).toBeNull()
    expect(sent).toEqual([['/api/library/7', { rating: 4 }]])
  })

  it('takes the server’s answer', async () => {
    const { library, collection } = await bothLists(() =>
      Response.json({ rating: 2, mark: 'loved' }),
    )

    await library.setOwnData('7', { mark: 'loved' })

    expect(library.rows[0]).toMatchObject({ rating: 2, mark: 'loved' })
    expect(collection.rows[0]).toMatchObject({ rating: 2, mark: 'loved' })
  })

  it('puts the old rating back when the server refuses', async () => {
    const { library, collection } = await bothLists(() => apiError(404, 'Not in your Library.'))

    const error = await library.setOwnData('7', { rating: 5, mark: 'disliked' })

    expect(error).toBe('Only songs in your Library can be rated.')
    expect(library.rows[0]).toMatchObject({ rating: 0, mark: null })
    expect(collection.rows[0]).toMatchObject({ rating: 0, mark: null })
  })

  it('says when the server could not be reached', async () => {
    const { library } = await bothLists(() => {
      throw new TypeError('Failed to fetch')
    })

    expect(await library.setOwnData('7', { rating: 1 })).toMatch(/Can't reach the server/)
    expect(library.rows[0]!.rating).toBe(0)
  })
})

describe('one Album or artist', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  const KEY = 'violator\u001fdepeche mode'

  it("asks only for the Album's songs, and every id of them", async () => {
    const urls: string[] = []
    stubServer((_method, url) => {
      urls.push(url)
      if (url.startsWith('/api/library/ids')) return Response.json({ ids: [1, 2] })
      return Response.json({ total: 300, total_albums: 1, total_seconds: 0, tracks: [track(1)] })
    })
    const album = useLibraryPartStore()

    await album.show({ album: KEY })
    const ids = await album.allIds()

    const asked = urls.map((u) => new URL(u, 'http://x'))
    expect(asked.map((u) => u.searchParams.get('album'))).toEqual([KEY, KEY])
    expect(ids).toEqual(['1', '2'])
    expect(useLibraryStore().loaded).toBe(false) // the whole Library is left alone
  })

  it('adds the whole Album from the Collection, and shows it', async () => {
    const posted: unknown[] = []
    stubServer((method, url, body) => {
      if (method === 'POST') {
        posted.push(body)
        return Response.json({ added: 2 })
      }
      if (url.startsWith('/api/collection/ids')) return Response.json({ ids: [1, 2] })
      return Response.json({
        total: 2,
        total_seconds: 0,
        tracks: [track(1, false), track(2, false)],
      })
    })
    const album = useCollectionPartStore()
    await album.show({ album: KEY })

    expect(await album.addAllToLibrary()).toBeNull()

    expect(posted).toEqual([{ track_ids: [1, 2] }])
    expect(album.rows.map((r) => r.inLibrary)).toEqual([true, true])
  })

  it('removes all of an artist from my Library, and they leave the list', async () => {
    const urls: string[] = []
    stubServer((method, url) => {
      urls.push(`${method} ${url}`)
      if (method === 'POST') return Response.json({ removed: 2 })
      if (url.startsWith('/api/library/ids')) return Response.json({ ids: [1, 2] })
      return Response.json({
        total: 2,
        total_albums: 1,
        total_seconds: 600,
        tracks: [track(1), track(2)],
      })
    })
    const artist = useLibraryPartStore()
    await artist.show({ artist: 'depeche mode' })

    expect(await artist.removeAllFromLibrary()).toBeNull()

    expect(urls).toContain('GET /api/library/ids?artist=depeche+mode')
    expect(artist.rows).toEqual([])
    expect(artist.total).toBe(0)
  })

  it('says so when the server is out of reach', async () => {
    stubServer(() => {
      throw new TypeError('Failed to fetch')
    })
    const album = useCollectionPartStore()

    expect(await album.addAllToLibrary()).toMatch(/Can't reach the server/)
  })
})

describe('Album by Album', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('loads more until an Album that runs past the page has every song', async () => {
    // 210 songs: 0-149 on one Album, 150-209 on the next. A page is 200.
    const onAlbum = (id: number) => ({
      ...track(id),
      album_key: id < 150 ? 'first\u001fx' : 'second\u001fx',
    })
    stubServer((_method, url) => {
      const params = new URL(url, 'http://x').searchParams
      const offset = Number(params.get('offset'))
      const count = Math.min(Number(params.get('limit')), 210 - offset)
      const ids = Array.from({ length: count }, (_, i) => offset + i)
      return Response.json({
        total: 210,
        total_albums: 2,
        total_seconds: 0,
        tracks: ids.map(onAlbum),
      })
    })
    const albums = useCollectionPartStore()
    await albums.show({})

    expect((await albums.albumSongs('first\u001fx')).length).toBe(150)
    expect(albums.rows).toHaveLength(200) // the first Album was all there
    expect((await albums.albumSongs('second\u001fx')).length).toBe(60)
    expect(albums.rows).toHaveLength(210)
  })
})

describe('search', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('asks for the matching songs in the chosen order, and every id of them', async () => {
    const asked: URL[] = []
    stubServer((_method, url) => {
      asked.push(new URL(url, 'http://x'))
      if (url.startsWith('/api/library/ids')) return Response.json({ ids: [1, 2] })
      return Response.json({ total: 300, total_albums: 1, total_seconds: 0, tracks: [track(1)] })
    })
    const library = useLibraryStore()
    await library.sortBy('title')

    await library.find('fleet mac')
    await library.allIds()

    expect(
      asked.slice(1).map((u) => [u.searchParams.get('q'), u.searchParams.get('sort')]),
    ).toEqual([
      ['fleet mac', 'title'],
      ['fleet mac', 'title'],
    ])
    await library.find('')
    expect(asked.at(-1)?.searchParams.has('q')).toBe(false)
  })

  it('adds a whole Album, not only the songs the search found', async () => {
    const asked: string[] = []
    stubServer((method, url) => {
      asked.push(`${method} ${url}`)
      if (method === 'POST') return Response.json({ added: 2 })
      if (url.startsWith('/api/collection/ids')) return Response.json({ ids: [1, 2] })
      return Response.json({
        total: 1,
        total_albums: 1,
        total_seconds: 0,
        tracks: [track(1, false)],
      })
    })
    const albums = useCollectionPartStore()
    await albums.show({ q: 'enjoy' })

    await albums.addAllToLibrary({ album: 'violator\u001fdepeche mode' })

    expect(asked).toContain('GET /api/collection/ids?album=violator%1Fdepeche+mode')
  })
})
