import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { PAGE_SIZE } from '@/paging'
import {
  useCollectionPartStore,
  useCollectionStore,
  useLibraryPartStore,
  useLibraryStore,
  type TrackRow,
} from '../trackList'
import { stubServer } from './fakeServer'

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
    in_inbox: false,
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
})
