import { createHash } from 'node:crypto'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api'
import { apiError, stubServer } from '@/stores/__tests__/fakeServer'
import { FolderError } from '../scan'
import { sendSongs } from '../send'
import { fakeFolder, type Contents, type FakeFolder } from './fakeFolder'

const file = (text: string) => new File([text], 'song')

describe('sending the music', () => {
  let waiting: { id: number; path: string; size: number; cover: string | null }[]
  let sent: { id: number; text: string; cover: string | null }[]
  let skipped: Record<number, string>

  beforeEach(() => {
    waiting = []
    sent = []
    skipped = {}
  })
  afterEach(() => vi.unstubAllGlobals())

  const wait = (...paths: string[]) => {
    waiting = paths.map((path, i) => ({ id: i + 1, path: `Music/${path}`, size: 1, cover: null }))
  }

  /** Takes the songs in, unless `answer` has another reply. */
  function server(answer: (id: number) => Response | Error | undefined = () => undefined) {
    stubServer(async (method, url, body) => {
      if (method === 'GET') return Response.json({ songs: waiting })
      const [, number, skip] = /songs\/(\d+)(\/skip)?$/.exec(url)!
      const id = Number(number)
      if (skip) {
        skipped[id] = (body as { reason: string }).reason
        return Response.json({ problem: 'x' })
      }
      const other = answer(id)
      if (other instanceof Error) throw other
      if (other) return other
      const form = body as FormData
      const text = await (form.get('file') as File).text()
      expect(form.get('sha256')).toBe(createHash('sha256').update(text).digest('hex'))
      const cover = form.get('cover') as File | null
      sent.push({ id, text, cover: cover && (await cover.text()) })
      return Response.json({ problem: null })
    })
  }

  const run = (
    contents: Contents | FakeFolder,
    { onAway = (() => {}) as (away: boolean) => void, signal = new AbortController().signal } = {},
  ) => {
    const folder = 'handle' in contents ? (contents as FakeFolder) : fakeFolder('Music', contents)
    return sendSongs(7, folder.handle, onAway, signal)
  }

  it('sends each song with its checksum, and a picture for its cover', async () => {
    wait('Owls/Night/1.mp3', 'Owls/Night/2.mp3', 'Larks/1.mp3')
    waiting[1]!.cover = 'Music/Owls/Night/cover.jpg'
    waiting[2]!.cover = 'Music/Larks/gone.jpg'
    server()

    await run({
      Owls: { Night: { '1.mp3': file('moon'), '2.mp3': file('stars'), 'cover.jpg': file('pic') } },
      Larks: { '1.mp3': file('sunrise') },
    })

    expect(sent).toEqual([
      { id: 1, text: 'moon', cover: null },
      { id: 2, text: 'stars', cover: 'pic' },
      { id: 3, text: 'sunrise', cover: null },
    ])
    expect(skipped).toEqual({})
  })

  it('sends a song again that was damaged on the way, but not forever', async () => {
    wait('1.mp3')
    let damaged = 2
    server(() => (damaged-- > 0 ? apiError(409, 'Damaged') : undefined))
    await run({ '1.mp3': file('moon') })
    expect(sent).toHaveLength(1)

    server(() => apiError(409, 'Damaged'))
    await expect(run({ '1.mp3': file('moon') })).rejects.toThrow('damaged on the way')
  })

  it('goes on trying for as long as the server is away', async () => {
    const waits: number[] = []
    vi.stubGlobal('setTimeout', (go: () => void, ms: number) => {
      waits.push(ms)
      setImmediate(go)
    })
    wait('1.mp3')
    let failures = 30
    server(() => {
      if (failures-- <= 0) return undefined
      return failures % 2 ? new TypeError('Failed to fetch') : apiError(502, 'Bad Gateway')
    })
    const away: boolean[] = []

    await run({ '1.mp3': file('moon') }, { onAway: (is) => away.push(is) })

    expect(sent).toHaveLength(1)
    expect([away[0], away.at(-1)]).toEqual([true, false])
    expect([waits.length, waits[0], Math.max(...waits)]).toEqual([30, 1000, 30000])
  })

  it('gives up when the server refuses', async () => {
    wait('1.mp3', '2.mp3')
    server(() => apiError(507, 'The disk is full.'))

    await expect(run({ '1.mp3': file('a'), '2.mp3': file('b') })).rejects.toThrow(ApiError)
    expect(sent).toEqual([])
  })

  it('leaves out songs it cannot read, after a second try', async () => {
    wait('locked.mp3', 'gone.mp3', '3.mp3')
    server()

    await run({ 'locked.mp3': file('x'), '3.mp3': file('wind') })

    expect(sent.map((s) => s.id)).toEqual([3])
    expect(skipped).toEqual({ 1: 'unreadable', 2: 'gone' })
  })

  it('stops when the disk is gone, instead of leaving all songs out', async () => {
    wait('1.mp3', '2.mp3', '3.mp3')
    const folder = fakeFolder('Music', {
      '1.mp3': file('a'),
      '2.mp3': file('b'),
      '3.mp3': file('c'),
    })
    server(() => void folder.unplug())

    await expect(run(folder)).rejects.toThrow(FolderError)
    expect(skipped).toEqual({})
  })

  it('can be paused, also while the server is away', async () => {
    wait('1.mp3', '2.mp3')
    const contents = { '1.mp3': file('a'), '2.mp3': file('b') }
    const pause = new AbortController()
    server((id) => void (id === 1 && pause.abort()))
    await expect(run(contents, { signal: pause.signal })).rejects.toThrow('aborted')
    expect(sent.map((s) => s.id)).toEqual([1])

    const again = new AbortController()
    server(() => new TypeError('Failed to fetch'))
    const going = run(contents, { signal: again.signal, onAway: () => again.abort() })
    await expect(going).rejects.toThrow('aborted')
  })
})
