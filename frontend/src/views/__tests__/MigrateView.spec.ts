import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { stubServer } from '@/stores/__tests__/fakeServer'
import type { FinishedMigration, Migration, Plan, PlannedAlbum, Report } from '@/stores/migration'
import { fakeFolder } from '@/migrate/__tests__/fakeFolder'
import MigrateView from '../MigrateView.vue'

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

const MIGRATION: Migration = {
  id: 7,
  folder: 'Music',
  status: 'scan',
  sending: null,
  started_by: 'miles',
  mine: true,
  member_id: null,
  scanned_at: '2026-12-13T10:00:00',
  files: 4,
  library_file: { path: 'Music/iTunes Library.xml', size: 9, modified: 1 },
  skip_folders: [],
  skip_albums: [],
  keep_names: [],
}

const album = (title: string, reasons: string[] = []): PlannedAlbum => ({
  key: title.toLowerCase(),
  title,
  artist: 'ABBA',
  songs: 2,
  there: 0,
  in_inbox: 0,
  size: 1e7,
  reasons,
})

const PLAN: Plan = {
  songs: 4,
  size: 2e7,
  albums: [album('Gold'), album('Arrival', ['No track number: Tiger'])],
  complete_albums: [],
  skipped_albums: [],
  folders: [
    { path: 'Music', songs: 4 },
    { path: 'Music/ABBA', songs: 4 },
    { path: 'Music/ABBA/Gold', songs: 2 },
  ],
  left_behind: [{ reason: 'Podcasts', names: ['Music/Podcasts/1.mp3'] }],
  other_files: 3,
  tidied: [{ old: 'ABBA ', new: 'ABBA', songs: 1 }],
  names: [
    { old: 'Abba', new: 'ABBA', songs: 3, kept: false },
    { old: 'Roxete', new: 'Roxette', songs: 1, kept: true },
  ],
  genres_cleared: 0,
  years: [],
  joined: [],
  no_cover: 1,
  no_year: 0,
  history: { played: 3, rated: 1, marked: 0, playlists: ['Summer'], smart_playlists: ['Recent'] },
}

const SENDING: Migration = {
  ...MIGRATION,
  status: 'upload',
  sending: {
    albums: 5,
    albums_done: 2,
    songs: 40,
    songs_done: 20,
    size: 4e9,
    size_done: 2e9,
    problems: 1,
    error: null,
  },
}

const REPORT: Report = {
  id: 3,
  folder: 'Music',
  watched: false,
  status: 'done',
  started_at: '2026-12-13T10:00:00',
  finished_at: '2026-12-14T10:00:00',
  plan: PLAN,
  outcome: {
    started_by: 'miles',
    member: 'maud',
    albums: [{ title: 'Gold', artist: 'ABBA', songs: 2 }],
    songs: 2,
    held_back: [{ title: 'Arrival', artist: 'ABBA', songs: 2 }],
    not_sent: [],
    removed: false,
    there: 12,
    better: [{ song: 'ABBA: Gold: Fernando', path: 'Music/2.flac', why: 'FLAC instead of MP3' }],
    replaced: [],
    not_replaced: [],
    problems: [{ song: 'Music/1.mp3', reason: 'It is no longer in the folder.' }],
    no_cover: [],
    no_year: ['ABBA: Gold'],
  },
  waiting: [{ title: 'Arrival', artist: 'ABBA', songs: 2 }],
  playlists: [
    { name: 'Summer', made: true, songs: 2, waiting: ['Tiger'], left_out: ['Waterloo'] },
    { name: 'Talks', made: false, songs: 0, waiting: [], left_out: ['Episode 1'] },
  ],
}
const { id, folder, finished_at } = REPORT
const FINISHED: FinishedMigration[] = [
  {
    id,
    folder,
    finished_at,
    watched: false,
    status: 'done',
    started_by: 'miles',
    albums: 1,
    songs: 2,
  },
]
// A round of the Watched folder.
const ROUND: Report = {
  ...REPORT,
  folder: 'lidarr',
  watched: true,
  outcome: {
    ...REPORT.outcome,
    member: null,
    there: 0,
    better: [],
    held_back: [],
    replaced: [{ song: 'ABBA: Gold: Dancing Queen', path: 'ABBA/Gold/01.flac', reason: null }],
    not_replaced: [
      {
        song: 'ABBA: Gold: Waterloo',
        path: 'ABBA/Gold/02.flac',
        reason: "Its tags differ from the song's in Songelier.",
      },
    ],
  },
  waiting: [],
  playlists: [],
}

describe('MigrateView', () => {
  let requests: { method: string; url: string; body?: unknown }[]

  beforeEach(() => {
    setActivePinia(createPinia())
    requests = []
    vi.stubGlobal('showDirectoryPicker', vi.fn())
  })
  afterEach(() => vi.unstubAllGlobals())

  async function open(
    migration: Migration | null,
    { plan = PLAN, finished = [] as FinishedMigration[], report = REPORT } = {},
  ) {
    stubServer((method, url, body) => {
      if (method !== 'GET') requests.push({ method, url, ...(body ? { body } : {}) })
      if (url === '/api/migrations/current') return Response.json({ migration })
      if (url === '/api/members') {
        return Response.json({ members: [{ id: 2, username: 'maud' }] })
      }
      if (url.endsWith('/plan')) return Response.json(plan)
      if (url.endsWith('/report')) return Response.json(report)
      if (url === '/api/migrations') return Response.json({ migrations: finished })
      if (method === 'DELETE') {
        migration = null
        return new Response(null, { status: 204 })
      }
      return Response.json(migration)
    })
    const page = mount(MigrateView, { attachTo: document.body })
    await flushPromises()
    return page
  }

  const button = (page: Awaited<ReturnType<typeof open>>, text: string) =>
    page.findAll('button').find((b) => b.text().includes(text))

  it('says which browsers can, in one that cannot', async () => {
    vi.stubGlobal('showDirectoryPicker', undefined)

    const page = await open(null)

    expect(page.text()).toContain('Open this page in Chrome or Edge')
    expect(button(page, 'Choose folder')).toBeUndefined()
  })

  it('says how to allow it in Brave', async () => {
    vi.stubGlobal('showDirectoryPicker', undefined)
    vi.stubGlobal('navigator', { brave: {} })

    expect((await open(null)).text()).toContain('brave://flags')
  })

  it('shows what goes in, what is held back and why, and what stays', async () => {
    const page = await open(MIGRATION)

    expect(page.text()).toContain('4 songs in 2 Albums, 20 MB')
    expect(page.text()).toContain('1 new Album goes straight into the Collection')
    expect(page.text()).toContain('No track number: Tiger')
    expect(page.text()).toContain('Left behind')
    // Without a Member, what is lost is said.
    expect(page.text()).toContain(
      'Without a Member these are left behind: the plays of 3 songs, the ratings of 1 song and 1 playlist.',
    )
  })

  it('gives the music to a Member', async () => {
    const page = await open(MIGRATION)

    await page.get('select').setValue(2)
    await flushPromises()

    expect(requests).toEqual([
      { method: 'PATCH', url: '/api/migrations/7', body: { member_id: 2 } },
    ])
    expect(page.text()).not.toContain('Without a Member')
  })

  it('leaves out an Album, or a folder with all in it', async () => {
    const page = await open(MIGRATION)

    await page.get('details input[type=checkbox]').setValue(false)
    await flushPromises()
    const folders = page.findAll('details').find((d) => d.text().startsWith('Folders'))!
    ;(folders.element as HTMLDetailsElement).open = true
    await folders.trigger('toggle')
    await folders.get('[aria-label="Folders in Music"]').trigger('click')
    await folders.get('[aria-label="Folders in ABBA"]').trigger('click')
    const boxes = () => folders.findAll<HTMLInputElement>('input').map((i) => i.element)
    expect(boxes()).toHaveLength(3)
    await folders.findAll('input')[1]!.setValue(false)
    await flushPromises()

    expect(requests.map((r) => r.body)).toEqual([
      { skip_albums: ['arrival'] },
      { skip_folders: ['Music/ABBA'] },
    ])
    expect(boxes().map((b) => [b.checked, b.disabled])).toEqual([
      [true, false],
      [false, false],
      [false, true],
    ])
  })

  it("keeps an artist's name as it is when its correction is unticked", async () => {
    const page = await open({ ...MIGRATION, keep_names: ['Roxete'] })

    for (const title of ['Put right on the way', "Artists' names"]) {
      const section = page.findAll('details').find((d) => d.text().startsWith(title))!
      ;(section.element as HTMLDetailsElement).open = true
      await section.trigger('toggle')
    }
    const names = page
      .findAll<HTMLInputElement>('label input[type=checkbox]')
      .filter((box) => box.element.parentElement!.textContent!.includes('→'))
    expect(names.map((n) => [n.element.parentElement!.textContent, n.element.checked])).toEqual([
      ['Abba → ABBA, 3 songs', true],
      ['Roxete → Roxette, 1 song', false],
    ])
    await names[0]!.setValue(false)
    await names[1]!.setValue(true)
    await flushPromises()

    expect(requests.map((r) => r.body)).toEqual([
      { keep_names: ['Roxete', 'Abba'] },
      { keep_names: ['Abba'] },
    ])
  })

  it("shows another Admin's Migration without letting them change it", async () => {
    const page = await open({ ...MIGRATION, mine: false, started_by: 'anna' })

    expect(page.text()).toContain('anna is migrating this folder')
    expect(page.text()).toContain('They wait in anna’s Inbox')
    expect(button(page, 'Look for changes')).toBeUndefined()
    const inputs = page.findAll<HTMLInputElement>('select, details input')
    expect(inputs.every((i) => i.element.disabled)).toBe(true)
  })

  it('says what will be moved before it starts', async () => {
    const page = await open(MIGRATION)

    await button(page, 'Move the music in')!.trigger('click')

    expect(page.get('dialog').text()).toContain('2 Albums with 4 songs, 20 MB')
    expect(page.get('dialog').text()).toContain('1 Album is held back: it goes into your Inbox')
    expect(requests).toEqual([])
  })

  it('sends the music, and then shows the report', async () => {
    const page = await open(MIGRATION)
    const chosen = fakeFolder('Music', { '1.mp3': new File(['moon'], 'song') })
    vi.stubGlobal('showDirectoryPicker', async () => chosen.handle)
    let arrive = () => {}
    const arrived = new Promise<void>((resolve) => (arrive = resolve))
    let now: Migration | null = SENDING
    stubServer(async (method, url) => {
      if (url.endsWith('/upload')) return Response.json(SENDING)
      if (url.endsWith('/current')) return Response.json({ migration: now })
      if (url === '/api/migrations') return Response.json({ migrations: FINISHED })
      if (url.endsWith('/report')) return Response.json(REPORT)
      if (method === 'GET') {
        const song = { id: 1, path: 'Music/1.mp3', size: 4, cover: null }
        return Response.json({ songs: [song] })
      }
      await arrived
      now = null
      return Response.json({ problem: null })
    })

    await button(page, 'Move the music in')!.trigger('click')
    await button(page, 'Move it in')!.trigger('click')
    await vi.waitFor(() => expect(page.text()).toContain('Sending the music…'))

    // The review has done its work.
    expect(page.text()).not.toContain('Nothing has been sent yet')
    expect(button(page, 'Move the music in')).toBeUndefined()
    expect(button(page, 'Pause')).toBeDefined()

    arrive()
    await vi.waitFor(() => expect(button(page, 'Choose folder')).toBeDefined())
    expect(page.text()).toContain('Earlier Migrations')
  })

  it('shows what is in the Collection already, and what that gets', async () => {
    const page = await open(MIGRATION, {
      plan: {
        ...PLAN,
        songs: 2,
        albums: [{ ...album('Gold'), there: 17 }],
        complete_albums: [
          { ...album('Voulez-Vous'), songs: 0, there: 10 },
          { ...album('Ring Ring'), songs: 0, there: 3, in_inbox: 3 },
        ],
      },
    })

    expect(page.text()).toContain(
      '30 songs are in Songelier already, 3 of them still waiting in an Inbox.',
    )
    expect(page.text()).toContain('1 Album gets its missing songs.')
    const section = page
      .findAll('details')
      .find((d) => d.text().startsWith('In Songelier already'))!
    expect(section.text()).toContain('3 Albums, get 2 songs')
    ;(section.element as HTMLDetailsElement).open = true
    await section.trigger('toggle')
    expect(section.text()).toContain('17 songs there, gets 2 more')
    expect(section.text()).toContain('all 10 songs there')
    expect(section.text()).toContain('all 3 songs in the Inbox')
  })

  it('can start with nothing to send, for the Library and the history', async () => {
    const complete_albums = [{ ...album('Gold'), songs: 0, there: 19 }]
    const page = await open(MIGRATION, {
      plan: { ...PLAN, songs: 0, size: 0, albums: [], complete_albums },
    })

    expect(page.text()).toContain('No new songs')
    await button(page, 'Move the music in')!.trigger('click')

    expect(page.get('dialog').text()).toContain(
      "19 songs are in Songelier already and aren't sent again.",
    )
    expect(page.get('dialog').text()).not.toContain('This can take hours')
  })

  it('cannot start without a finished scan, or music to move', async () => {
    const unfinished = await open({ ...MIGRATION, scanned_at: null })
    expect(button(unfinished, 'Move the music in')).toBeUndefined()

    const page = await open(MIGRATION, { plan: { ...PLAN, albums: [] } })
    expect(button(page, 'Move the music in')).toBeUndefined()
  })

  it('shows how far the music is, to go on with', async () => {
    const page = await open(SENDING)

    expect(page.text()).toContain('Paused')
    expect(page.text()).toContain('2 of 5 Albums arrived')
    expect(page.text()).toContain('20 of 40 songs sent, 2.0 GB of 4.0 GB')
    expect(page.text()).toContain("1 song couldn't be moved")
    expect(page.get('[role=progressbar]').attributes('aria-valuenow')).toBe('50')
    expect(button(page, 'Go on')).toBeDefined()
    // Too late to change or discard it.
    expect(page.get('select').element.disabled).toBe(true)
    expect(button(page, 'Discard…')).toBeUndefined()
  })

  it.each([
    ['Stop and keep', true],
    ['Stop and remove', false],
  ])('stops for good after asking: %s', async (answer, keep) => {
    const page = await open(SENDING)

    await button(page, 'Stop…')!.trigger('click')
    expect(page.get('dialog').text()).toContain('2 Albums have arrived')
    await button(page, answer)!.trigger('click')
    await flushPromises()

    expect(requests).toEqual([{ method: 'POST', url: '/api/migrations/7/stop', body: { keep } }])
  })

  it('lets another Admin follow and stop it, but not go on with it', async () => {
    const page = await open({ ...SENDING, mine: false, started_by: 'anna' })

    expect(page.text()).toContain('Moving the music in.')
    expect(button(page, 'Go on')).toBeUndefined()
    expect(button(page, 'Stop…')).toBeDefined()
  })

  it('keeps the reports of earlier ones', async () => {
    const page = await open(null, { finished: FINISHED })

    const earlier = page.get('details')
    expect(earlier.text()).toContain('by miles: 1 Album')
    ;(earlier.element as HTMLDetailsElement).open = true
    await earlier.trigger('toggle')
    await flushPromises()

    expect(earlier.text()).toContain(
      '2 songs in 1 Album came into the Collection and the Library of maud.',
    )
    expect(earlier.text()).toContain(
      '12 songs were in the Collection already, and joined the Library of maud.',
    )
    expect(earlier.text()).toContain('Better files on the computer')
    expect(earlier.text()).toContain('1 Album held back went into the Inbox of miles.')
    expect(earlier.text()).toContain('Still waiting in the Inbox of miles')
    expect(earlier.text()).toContain('It is no longer in the folder.')
    expect(earlier.get('a').attributes('href')).toBe('/api/migrations/3/report.txt')
    expect(button(page, 'Choose folder')).toBeDefined()

    const playlists = earlier.findAll('details').find((d) => d.text().startsWith('Playlists'))!
    ;(playlists.element as HTMLDetailsElement).open = true
    await playlists.trigger('toggle')
    expect(playlists.text()).toContain('2 songs, and 1 to come from the Inbox')
    expect(playlists.text()).toContain('Left out: Waterloo')
    expect(playlists.text()).toContain('Not made, as none of its songs came along')
  })

  it('shows what the Watched folder brought in', async () => {
    const finished = [{ ...FINISHED[0]!, folder: 'lidarr', watched: true }]
    const page = await open(null, { finished, report: ROUND })

    const earlier = page.get('details')
    expect(earlier.text()).toContain('The Watched folder')
    expect(earlier.text()).not.toContain('by miles')
    ;(earlier.element as HTMLDetailsElement).open = true
    await earlier.trigger('toggle')
    await flushPromises()

    expect(earlier.text()).toContain(
      '2 songs in 1 Album came into the Collection. 1 song got a better file.',
    )
    expect(earlier.text()).toContain('Better files')
    expect(earlier.text()).toContain('New files that were left alone')
  })

  it('discards the scan after asking', async () => {
    const page = await open(MIGRATION)

    await button(page, 'Discard…')!.trigger('click')
    expect(requests).toEqual([])
    await page.get('dialog').findAll('button')[1]!.trigger('click')
    await flushPromises()

    expect(requests).toEqual([{ method: 'DELETE', url: '/api/migrations/7' }])
    expect(button(page, 'Choose folder')).toBeDefined()
  })
})
