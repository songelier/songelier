import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { stubServer } from '@/stores/__tests__/fakeServer'
import type { Migration, Plan, PlannedAlbum } from '@/stores/migration'
import MigrateView from '../MigrateView.vue'

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

const MIGRATION: Migration = {
  id: 7,
  folder: 'Music',
  started_by: 'michael',
  mine: true,
  member_id: null,
  scanned_at: '2026-12-13T10:00:00',
  files: 4,
  library_file: { path: 'Music/iTunes Library.xml', size: 9, modified: 1 },
  skip_folders: [],
  skip_albums: [],
}

const album = (title: string, reasons: string[] = []): PlannedAlbum => ({
  key: title.toLowerCase(),
  title,
  artist: 'ABBA',
  songs: 2,
  size: 1e7,
  reasons,
})

const PLAN: Plan = {
  songs: 4,
  size: 2e7,
  albums: [album('Gold'), album('Arrival', ['No track number: Tiger'])],
  skipped_albums: [],
  folders: [
    { path: 'Music', songs: 4 },
    { path: 'Music/ABBA', songs: 4 },
    { path: 'Music/ABBA/Gold', songs: 2 },
  ],
  left_behind: [{ reason: 'Podcasts', names: ['Music/Podcasts/1.mp3'] }],
  other_files: 3,
  tidied: [{ old: 'ABBA ', new: 'ABBA', songs: 1 }],
  genres_cleared: 0,
  years: [],
  joined: [],
  no_cover: 1,
  no_year: 0,
  history: { played: 3, rated: 1, marked: 0, playlists: ['Summer'], smart_playlists: ['Recent'] },
}

describe('MigrateView', () => {
  let requests: { method: string; url: string; body?: unknown }[]

  beforeEach(() => {
    setActivePinia(createPinia())
    requests = []
    vi.stubGlobal('showDirectoryPicker', vi.fn())
  })
  afterEach(() => vi.unstubAllGlobals())

  async function open(migration: Migration | null, plan = PLAN) {
    stubServer((method, url, body) => {
      if (method !== 'GET') requests.push({ method, url, ...(body ? { body } : {}) })
      if (url === '/api/migrations/current') return Response.json({ migration })
      if (url === '/api/members') {
        return Response.json({ members: [{ id: 2, username: 'mette' }] })
      }
      if (url.endsWith('/plan')) return Response.json(plan)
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
    expect(page.text()).toContain('1 Album goes straight into the Collection')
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

  it("shows another Admin's Migration without letting them change it", async () => {
    const page = await open({ ...MIGRATION, mine: false, started_by: 'anna' })

    expect(page.text()).toContain('anna is migrating this folder')
    expect(page.text()).toContain('They wait in anna’s Inbox')
    expect(button(page, 'Look for changes')).toBeUndefined()
    const inputs = page.findAll<HTMLInputElement>('select, details input')
    expect(inputs.every((i) => i.element.disabled)).toBe(true)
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
