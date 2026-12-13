import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiError, stubServer } from '@/stores/__tests__/fakeServer'
import { listFolder } from '../folder'
import { scan, FolderError, type FileVersion, type Progress } from '../scan'
import type { Song } from '../songTags'
import type { Reading, TagReader } from '../tagReader'
import { fakeFolder, libraryFile, song, type Contents, type FakeFolder } from './fakeFolder'

const SONG = { tags: { title: 'A song' }, has_video: false } as Song

const ALBUM: Contents = {
  ABBA: {
    Gold: {
      '01 Waterloo.mp3': song(),
      '02 Fernando.m4a': song(),
      '._01 Waterloo.mp3': song(),
      'cover.jpg': song(),
      'notes.txt': song(),
    },
  },
  'Bought.m4p': song(),
  Photos: { 'holiday.jpg': song() },
}

describe('listing a folder', () => {
  const list = (contents: Contents) =>
    listFolder(fakeFolder('Music', contents).handle, () => {}, new AbortController().signal)

  it('tells songs, other music and the rest apart', async () => {
    const listing = await list(ALBUM)

    expect(listing.songs.map((f) => f.path).sort()).toEqual([
      'Music/ABBA/Gold/01 Waterloo.mp3',
      'Music/ABBA/Gold/02 Fernando.m4a',
    ])
    // Pictures only next to songs.
    expect(listing.others.map((f) => f.path).sort()).toEqual([
      'Music/ABBA/Gold/cover.jpg',
      'Music/Bought.m4p',
    ])
    expect(listing.ignored).toBe(2)
    expect(listing.library).toBeNull()
  })

  it('finds the library file that is in use', async () => {
    const { library, ignored } = await list({
      'iTunes Music Library.xml': libraryFile(1, 500),
      'iTunes Library.xml': libraryFile(5, 400),
      'Summer playlist.xml': libraryFile(9),
      'feed.xml': new File(['<rss>'], 'feed'),
    })

    expect(library?.path).toBe('Music/iTunes Library.xml')
    expect(ignored).toBe(1)
  })

  it('goes on without a file that cannot be opened', async () => {
    const listing = await list({ 'locked.mp3': song(), 'fine.mp3': song() })

    expect(listing.songs.map((f) => f.path)).toEqual(['Music/fine.mp3'])
    expect(listing.lost).toEqual(['Music/locked.mp3'])
  })
})

describe('scanning', () => {
  let sent: { files?: (FileVersion & Partial<Song>)[]; gone?: string[] }[]
  let known: FileVersion[]
  let requests: string[]
  let libraries: FormData[]
  let read: File[]
  let closed: boolean

  beforeEach(() => {
    sent = []
    known = []
    requests = []
    libraries = []
    read = []
    closed = false
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  function server(answer?: (url: string) => Response | undefined) {
    stubServer((method, url, body) => {
      requests.push(`${method} ${url.replace('/api/migrations/7', '')}`)
      const other = answer?.(url)
      if (other) return other
      if (method === 'GET') return Response.json(known)
      if (url.endsWith('/library')) libraries.push(body as FormData)
      if (url.endsWith('/files')) sent.push(body as (typeof sent)[number])
      return new Response(null, { status: 204 })
    })
  }

  function reader(answer: (file: File) => Reading = () => ({ song: SONG, lost: false })) {
    return (): TagReader => ({
      read: async (file) => {
        read.push(file)
        return answer(file)
      },
      close: () => (closed = true),
    })
  }

  function run(
    folder: FakeFolder,
    options: {
      library?: FileVersion
      reader?: () => TagReader
      signal?: AbortSignal
      onProgress?: (p: Progress) => void
    } = {},
  ) {
    return scan(
      { id: 7, library_file: options.library ?? null },
      folder.handle,
      options.onProgress ?? (() => {}),
      options.signal ?? new AbortController().signal,
      options.reader ?? reader(),
    )
  }

  const sentPaths = () => sent.flatMap((s) => s.files ?? []).map((f) => f.path)

  it('sends every song with its tags, and the rest without', async () => {
    server()
    const steps: Progress[] = []

    expect(await run(fakeFolder('Music', ALBUM), { onProgress: (p) => steps.push(p) })).toBe(0)

    const files = new Map(sent.flatMap((s) => s.files ?? []).map((f) => [f.path, f]))
    expect(files.size).toBe(4)
    expect(files.get('Music/ABBA/Gold/01 Waterloo.mp3')).toEqual({
      path: 'Music/ABBA/Gold/01 Waterloo.mp3',
      size: 100,
      modified: 1,
      ...SONG,
    })
    expect(files.get('Music/Bought.m4p')).toEqual({
      path: 'Music/Bought.m4p',
      size: 100,
      modified: 1,
    })
    expect(steps.at(-1)).toEqual({ step: 'reading', done: 2, total: 2 })
    expect(requests.at(-1)).toBe('POST /scanned')
    expect(closed).toBe(true)
  })

  it('reads only what is new or has changed, and tells what is gone', async () => {
    server()
    known = [
      { path: 'Music/same.mp3', size: 100, modified: 1 },
      { path: 'Music/changed.mp3', size: 100, modified: 1 },
      { path: 'Music/gone.mp3', size: 100, modified: 1 },
      // Can't be opened today, which doesn't mean that it is gone.
      { path: 'Music/locked.mp3', size: 100, modified: 1 },
    ]

    const lost = await run(
      fakeFolder('Music', {
        'same.mp3': song(),
        'changed.mp3': song(100, 2),
        'new.mp3': song(),
        'locked.mp3': song(),
      }),
    )

    expect(lost).toBe(1)
    expect(read).toHaveLength(2)
    expect(sentPaths().sort()).toEqual(['Music/changed.mp3', 'Music/new.mp3'])
    expect(sent.flatMap((s) => s.gone ?? [])).toEqual(['Music/gone.mp3'])
  })

  it('sends the library file only when it has changed', async () => {
    server()
    const file = libraryFile(5)
    const folder = fakeFolder('Music', { 'Library.xml': file })
    const version = { path: 'Music/Library.xml', size: file.size, modified: 5 }

    await run(folder, { library: version })
    expect(libraries).toHaveLength(0)

    await run(folder, { library: { ...version, modified: 4 } })
    expect(libraries).toHaveLength(1)
    expect(libraries[0]!.get('path')).toBe('Music/Library.xml')
    expect(libraries[0]!.get('modified')).toBe('5')

    await run(fakeFolder('Music', {}), { library: version })
    expect(sent.at(-1)).toEqual({ gone: ['Music/Library.xml'] })
  })

  it('keeps what it has read when it is stopped', async () => {
    server()
    const stop = new AbortController()
    const songs = Object.fromEntries(
      Array.from({ length: 50 }, (_, n) => [`${n}.mp3`, song()] as const),
    )
    const stopAfterTen = reader(() => {
      if (read.length === 10) stop.abort()
      return { song: SONG, lost: false }
    })

    await expect(
      run(fakeFolder('Music', songs), { signal: stop.signal, reader: stopAfterTen }),
    ).rejects.toThrow('aborted')

    expect(sentPaths().length).toBeGreaterThanOrEqual(10)
    expect(sentPaths().length).toBeLessThan(50)
    expect(requests).not.toContain('POST /scanned')
  })

  it('stops when the disk is gone, instead of calling the songs unreadable', async () => {
    server()
    const folder = fakeFolder('Music', { '1.mp3': song(), '2.mp3': song(), '3.mp3': song() })
    const unplugged = reader(() => {
      folder.unplug()
      return { song: null, lost: true }
    })

    await expect(run(folder, { reader: unplugged })).rejects.toThrow(FolderError)

    expect(sentPaths()).toEqual([])
    expect(requests).not.toContain('POST /scanned')
  })

  it('sends a file that holds no song without tags', async () => {
    server()

    await run(fakeFolder('Music', { 'broken.mp3': song() }), {
      reader: reader(() => ({ song: null, lost: false })),
    })

    expect(sent).toEqual([{ files: [{ path: 'Music/broken.mp3', size: 100, modified: 1 }] }])
  })

  it('tries again when the server is away for a moment, but not when it refuses', async () => {
    vi.useFakeTimers()
    let failures = 2
    server((url) =>
      url.endsWith('/files') && failures-- > 0 ? apiError(502, 'Bad Gateway') : undefined,
    )
    const going = run(fakeFolder('Music', { '1.mp3': song() }))
    await vi.runAllTimersAsync()
    expect(await going).toBe(0)
    expect(sentPaths()).toEqual(['Music/1.mp3'])

    requests = []
    server(() => apiError(404, 'This Migration is gone.'))
    await expect(run(fakeFolder('Music', { '1.mp3': song() }))).rejects.toThrow('is gone')
    expect(requests).toHaveLength(1)
  })
})
