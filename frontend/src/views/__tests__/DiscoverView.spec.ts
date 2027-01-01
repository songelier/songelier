import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { DiscoverAlbum, DiscoverResults } from '@/discover'
import { apiError, stubServer } from '@/stores/__tests__/fakeServer'
import { useFeaturesStore } from '@/stores/features'
import { type Job, useJobsStore } from '@/stores/jobs'
import { usePlayerStore } from '@/stores/player'
import DiscoverView from '../DiscoverView.vue'

const page = { template: '<div />' }

const BY_SA = {
  name: 'CC BY-SA',
  url: 'https://creativecommons.org/licenses/by-sa/3.0/',
  fully_free: true,
}

function song(id: string, title: string, downloadable = true) {
  return {
    id,
    title,
    number: Number(id) % 100,
    disc: 1,
    seconds: 200,
    licence: BY_SA,
    playable: true,
    downloadable,
  }
}

const HARBOUR: DiscoverAlbum = {
  source: 'jamendo',
  source_name: 'Jamendo',
  id: '101',
  title: 'Harbour Lights',
  artist: 'The Lamps',
  year: 2019,
  genre: 'Rock',
  licences: [BY_SA],
  downloadable: true,
  page: 'https://www.jamendo.com/album/101',
  songs: [song('201', 'Low Tide'), song('202', 'High Water')],
}

const LOCKED: DiscoverAlbum = {
  ...HARBOUR,
  id: '102',
  title: 'Night Shift',
  downloadable: false,
  songs: [song('203', 'Neon', false)],
}

function job(status: Job['status'], done = 0): Job {
  return {
    id: 7,
    kind: 'discover',
    status,
    done,
    total: 2,
    result: {
      source: 'jamendo',
      album: '101',
      title: 'Harbour Lights',
      fetched: status === 'done',
      added: status === 'done' ? 2 : 0,
      skipped: [],
      ignored: [],
    },
    error: null,
  }
}

async function setUp(answer: Partial<DiscoverResults> | 'fail' = {}, at = '/discover') {
  const fetchMock = stubServer((method, url) => {
    if (answer === 'fail') return apiError(502, 'Not now.')
    if (method === 'POST') return Response.json(job('queued'), { status: 202 })
    if (url.startsWith('/api/jobs/')) return Response.json(job('running', 1))
    return Response.json({
      sources: [{ name: 'Jamendo', licensed: true }],
      genres: ['Jazz', 'Rock'],
      albums: [HARBOUR, LOCKED],
      unavailable: [],
      ...answer,
    })
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/import', name: 'import', component: page },
      { path: '/discover', name: 'discover', component: page },
      { path: '/discover/:source/:album', name: 'discover-album', component: page },
    ],
  })
  await router.push(at)
  const wrapper = mount(DiscoverView, { global: { plugins: [router] } })
  await flushPromises()
  return { wrapper, fetchMock }
}

describe('DiscoverView', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it("shows what the sources have, linking to the Album's page there", async () => {
    const { wrapper } = await setUp()
    expect(wrapper.text()).toContain('Music its artists share under Creative Commons licences.')
    const harbour = wrapper.findAll('li')[0]!
    expect(harbour.text()).toContain('Harbour Lights')
    expect(harbour.text()).toContain('2 songs, 7 minutes · Jamendo')
    expect(harbour.get('img').attributes('src')).toBe('/api/discover/jamendo/albums/101/cover')
    expect(harbour.get('a[href="https://www.jamendo.com/album/101"]').text()).toBe('Jamendo')
    expect(harbour.get(`a[href="${BY_SA.url}"]`).text()).toBe('CC BY-SA')
    // The cover and the title open the Album's own page, with its songs.
    const links = harbour.findAll('a[href="/discover/jamendo/101"]')
    expect(links.map((link) => link.text())).toEqual(['', 'Harbour Lights'])
  })

  it('names the sources when some of them have no licences', async () => {
    const elsewhere = {
      ...HARBOUR,
      source: 'elsewhere',
      source_name: 'Elsewhere',
      licences: [],
      songs: HARBOUR.songs.map((one) => ({ ...one, licence: null })),
    }
    const { wrapper } = await setUp({
      sources: [
        { name: 'Jamendo', licensed: true },
        { name: 'Elsewhere', licensed: false },
      ],
      albums: [elsewhere],
    })
    expect(wrapper.text()).toContain(
      'Music from Jamendo and Elsewhere, with its licence where its artists share it under one.',
    )
    const album = wrapper.get('li')
    expect(album.text()).toContain('2 songs, 7 minutes · Elsewhere')
    expect(album.find('a[title^="Free"]').exists()).toBe(false)
  })

  it('asks again for a genre and for licences free for anything', async () => {
    const { wrapper, fetchMock } = await setUp()
    const buttons = wrapper.findAll('[aria-pressed]')
    expect(buttons.map((b) => b.text())).toEqual(['Jazz', 'Rock'])

    await buttons[1]!.trigger('click')
    await flushPromises()
    expect(fetchMock.mock.lastCall![0]).toBe(
      '/api/discover/albums?search=&fully_free=false&genre=Rock',
    )

    await wrapper.findAll('[role=radio]')[1]!.trigger('click')
    await flushPromises()
    expect(fetchMock.mock.lastCall![0]).toContain('fully_free=true')
  })

  it("plays an Album's songs from the source", async () => {
    const { wrapper } = await setUp()
    const player = usePlayerStore()
    const playList = vi.spyOn(player, 'playList').mockResolvedValue()

    await wrapper.get('[aria-label="Play Harbour Lights"]').trigger('click')

    const [rows, first, name] = playList.mock.lastCall!
    expect(rows.map((r) => r.preview?.streamUrl)).toEqual([
      '/api/discover/jamendo/songs/201/stream',
      '/api/discover/jamendo/songs/202/stream',
    ])
    expect(first).toBe('discover:jamendo:201')
    expect(name).toBe('Harbour Lights on Jamendo')
  })

  it('downloads an Album into my Inbox, and says when it is there', async () => {
    const { wrapper, fetchMock } = await setUp()
    await wrapper.get('[aria-label="Download Harbour Lights into my Inbox"]').trigger('click')
    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/discover/jamendo/albums/101/download',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(wrapper.find('[aria-label="Downloading Harbour Lights"]').exists()).toBe(true)

    useJobsStore().follow(job('done', 2))
    await flushPromises()
    expect(wrapper.find('[aria-label="Harbour Lights is in my Inbox"]').exists()).toBe(true)
    expect(wrapper.get('[role=status]').text()).toBe('Harbour Lights is in your Inbox: 2 songs.')
  })

  it("can't download what its artist doesn't allow", async () => {
    const { wrapper } = await setUp()
    expect(wrapper.find('[aria-label="Night Shift can\'t be downloaded"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Download Night Shift into my Inbox"]').exists()).toBe(false)
  })

  it('names the sources it could not reach', async () => {
    const { wrapper } = await setUp({ unavailable: ['Jamendo'] })
    expect(wrapper.text()).toContain("Couldn't reach Jamendo just now")
  })

  it('searches for an artist whose name it is given', async () => {
    const { fetchMock } = await setUp({}, '/discover?search=The+Lamps')
    expect(fetchMock.mock.calls[0]![0]).toBe(
      '/api/discover/albums?search=The+Lamps&fully_free=false',
    )
  })

  it("says when it couldn't search", async () => {
    const { wrapper } = await setUp('fail')
    expect(wrapper.get('[role=alert]').text()).toContain("Couldn't search just now")
  })

  it("says when Discover isn't set up", async () => {
    const { wrapper } = await setUp()
    useFeaturesStore().discover = false
    await flushPromises()
    expect(wrapper.text()).toContain("Discover isn't set up on this server.")
    expect(wrapper.find('li').exists()).toBe(false)
  })
})
