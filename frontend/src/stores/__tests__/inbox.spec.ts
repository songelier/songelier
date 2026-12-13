import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useInboxStore, type ImportResult, type InboxAlbum } from '../inbox'
import { POLL_MS, type Job } from '../jobs'
import { apiError, stubServer } from './fakeServer'

const album: InboxAlbum = {
  album: 'Brothers in Arms',
  artist: 'Dire Straits',
  compilation: false,
  held_back: false,
  for_member: null,
  warnings: ['No artwork'],
  tracks: [
    {
      id: 7,
      title: 'Walk of Life',
      artist: 'Dire Straits',
      album: 'Brothers in Arms',
      album_artist: 'Dire Straits',
      genre: 'Rock',
      year: 1985,
      disc_number: 1,
      disc_count: 1,
      track_number: 3,
      track_count: 9,
      compilation: false,
      seconds: 252,
      source_name: '03 Walk of Life.mp3',
      has_artwork: false,
      warnings: [],
    },
  ],
}

const result: ImportResult = {
  added: 2,
  skipped: [
    { name: 'album.zip/03.mp3', reason: "Couldn't read this audio file. It may be damaged." },
  ],
  ignored: ['album.zip/notes.pdf'],
}

function job(
  status: Job['status'],
  done: number,
  total: number,
  outcome?: ImportResult,
): Job<ImportResult> {
  return { id: 5, kind: 'import', status, done, total, result: outcome ?? null, error: null }
}

describe('inbox store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('loads the Inbox', async () => {
    stubServer(() => Response.json({ count: 1, albums: [album] }))
    const inbox = useInboxStore()

    await inbox.load()

    expect(inbox.count).toBe(1)
    expect(inbox.albums).toEqual([album])
  })

  it('uploads files, then shows the Import job and reloads as songs land', async () => {
    vi.useFakeTimers()
    let polls = 0
    let form: FormData | undefined
    stubServer((method, url, body) => {
      if (method === 'POST') {
        form = body as FormData
        return Response.json(job('queued', 0, 0))
      }
      if (url === '/api/jobs/5') {
        polls += 1
        return Response.json(polls === 1 ? job('running', 1, 2) : job('done', 2, 2, result))
      }
      return Response.json({ count: polls, albums: [album] })
    })
    const inbox = useInboxStore()

    const uploading = inbox.importFiles([new File(['ID3'], 'walk.mp3')])
    expect(inbox.uploading).toBe(1)
    await uploading
    expect(inbox.uploading).toBe(0)
    expect(form?.getAll('files')).toHaveLength(1)
    expect(inbox.importJob?.status).toBe('queued')

    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(inbox.importJob?.done).toBe(1)
    expect(inbox.count).toBe(1) // the Inbox reloads as songs land

    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(inbox.importJob?.result).toEqual(result)
    expect(inbox.count).toBe(2)
  })

  it('says when an upload failed', async () => {
    stubServer(() => apiError(500, 'Internal Server Error'))
    const inbox = useInboxStore()

    await inbox.importFiles([new File(['x'], 'a.mp3')])

    expect(inbox.importError).toBe("Couldn't upload the files.")
    expect(inbox.importJob).toBeNull()
  })

  it.each([
    [413, 'Content Too Large', 'That is too much to send at once. Try fewer or smaller files.'],
    [507, 'The server has too little disk space left for this.', null],
  ])('says why the server turned an upload away (%i)', async (status, detail, shown) => {
    stubServer(() => apiError(status, detail))
    const inbox = useInboxStore()

    await inbox.importFiles([new File(['x'], 'a.mp3')])

    expect(inbox.importError).toBe(shown ?? detail)
    expect(await inbox.setArtwork([7], new File(['x'], 'cover.png'))).toBe(shown ?? detail)
  })

  it('saves tag changes as a job and reloads the Inbox when it is done', async () => {
    vi.useFakeTimers()
    const posted: unknown[] = []
    stubServer((method, url, body) => {
      if (method === 'POST') {
        posted.push([url, body])
        return Response.json({ ...job('queued', 0, 1), kind: 'edit_tags' })
      }
      if (url === '/api/jobs/5') return Response.json({ ...job('done', 1, 1), kind: 'edit_tags' })
      return Response.json({ count: 1, albums: [album] })
    })
    const inbox = useInboxStore()

    expect(
      await inbox.editTags([7], { album: 'Brothers in Arms (Remastered)', year: null }),
    ).toBeNull()
    expect(posted).toEqual([
      [
        '/api/inbox/edit',
        { track_ids: [7], changes: { album: 'Brothers in Arms (Remastered)', year: null } },
      ],
    ])
    expect(inbox.tagJobs.at(-1)?.status).toBe('queued')

    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(inbox.tagJobs.at(-1)?.status).toBe('done')
    expect(inbox.count).toBe(1)
  })

  it('adds songs to the Collection as a job, and reloads when it is done', async () => {
    vi.useFakeTimers()
    const posted: unknown[] = []
    let finished = false
    const adding = (status: Job['status'], done: number) => ({
      ...job(status, done, 1),
      kind: 'add_to_collection',
    })
    stubServer((method, url, body) => {
      if (method === 'POST') {
        posted.push([url, body])
        return Response.json(adding('queued', 0))
      }
      if (url === '/api/jobs/5') {
        finished = true
        return Response.json(adding('done', 1))
      }
      return Response.json(finished ? { count: 0, albums: [] } : { count: 1, albums: [album] })
    })
    const inbox = useInboxStore()
    await inbox.load()

    expect(await inbox.addToCollection([7])).toBeNull()
    expect(posted).toEqual([['/api/inbox/add-to-collection', { track_ids: [7] }]])
    expect([...inbox.adding]).toEqual([7])
    expect(inbox.count).toBe(1)

    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(inbox.adding.size).toBe(0)
    expect(inbox.count).toBe(0)
  })

  it('says when songs are being added already', async () => {
    const detail = 'These songs are being added to the Collection.'
    stubServer((method) =>
      method === 'POST' ? apiError(409, detail) : Response.json({ count: 1, albums: [album] }),
    )
    const inbox = useInboxStore()

    expect(await inbox.addToCollection([7])).toBe(detail)
    expect(await inbox.editTags([7], { title: 'X' })).toBe(detail)
    expect(await inbox.discard([7])).toBe(detail)
  })

  it('discards Tracks and says when it failed', async () => {
    stubServer((method) =>
      method === 'POST'
        ? apiError(404, 'Not in your Inbox.')
        : Response.json({ count: 1, albums: [album] }),
    )
    const inbox = useInboxStore()

    expect(await inbox.discard([7])).toBe("Couldn't discard the songs.")
    expect(inbox.count).toBe(1)
  })
})
