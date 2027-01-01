import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { DiscoverAlbum } from '@/discover'
import { apiError, stubServer } from '@/stores/__tests__/fakeServer'
import { type Job, useJobsStore } from '@/stores/jobs'
import { usePlayerStore } from '@/stores/player'
import DiscoverAlbumView from '../DiscoverAlbumView.vue'

const page = { template: '<div />' }

const BY_SA = {
  name: 'CC BY-SA',
  url: 'https://creativecommons.org/licenses/by-sa/3.0/',
  fully_free: true,
}
const BY_NC_ND = {
  name: 'CC BY-NC-ND',
  url: 'https://creativecommons.org/licenses/by-nc-nd/3.0/',
  fully_free: false,
}

const HARBOUR: DiscoverAlbum = {
  source: 'jamendo',
  source_name: 'Jamendo',
  id: '101',
  title: 'Harbour Lights',
  artist: 'The Lamps',
  year: 2019,
  genre: 'Rock',
  licences: [BY_SA, BY_NC_ND],
  downloadable: true,
  page: 'https://www.jamendo.com/album/101',
  songs: [
    {
      id: '201',
      title: 'Low Tide',
      number: 1,
      disc: 1,
      seconds: 200,
      licence: BY_SA,
      playable: true,
      downloadable: true,
    },
    {
      id: '202',
      title: 'High Water',
      number: 2,
      disc: 1,
      seconds: 185,
      licence: BY_SA,
      playable: true,
      downloadable: true,
    },
    {
      id: '203',
      title: 'Dawn',
      number: 3,
      disc: 1,
      seconds: 160,
      licence: BY_NC_ND,
      playable: true,
      downloadable: false,
    },
  ],
}

function job(status: Job['status'], song?: string, title = 'Harbour Lights'): Job {
  return {
    id: song ? 8 : 7,
    kind: 'discover',
    status,
    done: 0,
    total: 1,
    result: {
      source: 'jamendo',
      album: '101',
      ...(song ? { song } : {}),
      title,
      fetched: status === 'done',
      added: status === 'done' ? 1 : 0,
      skipped: [],
      ignored: [],
    },
    error: null,
  }
}

async function setUp(gone = false, album: DiscoverAlbum = HARBOUR) {
  const fetchMock = stubServer((method, url) => {
    if (gone) return apiError(404, 'That Album is gone.')
    if (method === 'POST') {
      const song = url.match(/songs\/(\d+)\//)?.[1]
      return Response.json(job('queued', song, song ? 'High Water' : undefined), { status: 202 })
    }
    if (url.startsWith('/api/jobs/')) return Response.json(job('running'))
    return Response.json(album)
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/import', name: 'import', component: page },
      { path: '/discover', name: 'discover', component: page },
      { path: '/discover/:source/:album', name: 'discover-album', component: page },
    ],
  })
  await router.push('/discover/jamendo/101')
  const wrapper = mount(DiscoverAlbumView, {
    props: { source: 'jamendo', albumId: '101' },
    global: { plugins: [router] },
  })
  await flushPromises()
  return { wrapper, fetchMock, router }
}

describe('DiscoverAlbumView', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('shows the Album, its licences and its songs', async () => {
    const { wrapper, fetchMock } = await setUp()
    expect(fetchMock.mock.calls[0]![0]).toBe('/api/discover/jamendo/albums/101')
    expect(wrapper.get('h2').text()).toBe('Harbour Lights')
    expect(wrapper.text()).toContain('Rock, 2019')
    expect(wrapper.get('[role=status]').text()).toBe('3 songs, 9 minutes')
    expect(wrapper.get('a[href="https://www.jamendo.com/album/101"]').text()).toBe('On Jamendo')
    // The artist leads to more of theirs.
    expect(wrapper.get('a[href="/discover?search=The+Lamps"]').text()).toBe('The Lamps')

    const songs = wrapper.findAll('tbody tr')
    expect(songs.map((row) => row.get('button').text())).toEqual(['Low Tide', 'High Water', 'Dawn'])
    expect(songs[1]!.text()).toContain('3:05')
    // Its songs have different licences, so each shows its own.
    expect(songs[2]!.get(`a[href="${BY_NC_ND.url}"]`).text()).toBe('CC BY-NC-ND')
  })

  it('shows an Album from a source without licences', async () => {
    const bare = {
      ...HARBOUR,
      licences: [],
      songs: HARBOUR.songs.map((song) => ({ ...song, licence: null })),
    }
    const { wrapper } = await setUp(false, bare)
    expect(wrapper.findAll('tbody tr')).toHaveLength(3)
    expect(wrapper.find('a[href*="creativecommons.org"]').exists()).toBe(false)
  })

  it('shows the songs by disc when there are several', async () => {
    const two = {
      ...HARBOUR,
      songs: HARBOUR.songs.map((song, n) => ({ ...song, disc: n < 2 ? 1 : 2 })),
    }
    const { wrapper } = await setUp(false, two)
    expect(wrapper.findAll('tr.disc').map((row) => row.text())).toEqual(['Disc 1', 'Disc 2'])
    const discs = wrapper.findAll('tbody:not(:has(.disc))')
    expect(discs.map((part) => part.findAll('tr').length)).toEqual([2, 1])
  })

  it('names no disc when there is one', async () => {
    const { wrapper } = await setUp()
    expect(wrapper.find('tr.disc').exists()).toBe(false)
  })

  it('plays the Album from a song', async () => {
    const { wrapper } = await setUp()
    const playList = vi.spyOn(usePlayerStore(), 'playList').mockResolvedValue()

    await wrapper.get('[aria-label="Play High Water"]').trigger('click')

    const [rows, first, name] = playList.mock.lastCall!
    expect(rows).toHaveLength(3)
    expect(first).toBe('discover:jamendo:202')
    expect(name).toBe('Harbour Lights on Jamendo')
  })

  it('downloads one song into my Inbox, and says when it is there', async () => {
    const { wrapper, fetchMock } = await setUp()
    await wrapper.get('[aria-label="Download High Water into my Inbox"]').trigger('click')
    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/discover/jamendo/albums/101/songs/202/download',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(wrapper.find('[aria-label="Downloading High Water"]').exists()).toBe(true)
    // Not the others, nor the whole Album.
    expect(wrapper.find('[aria-label="Download Low Tide into my Inbox"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Download Harbour Lights into my Inbox"]').exists()).toBe(true)

    useJobsStore().follow(job('done', '202', 'High Water'))
    await flushPromises()
    expect(wrapper.find('[aria-label="High Water is in my Inbox"]').exists()).toBe(true)
    expect(wrapper.get('[role=status]').text()).toBe('High Water is in your Inbox.')
  })

  it('shows the songs of a whole Album downloading with it', async () => {
    const { wrapper } = await setUp()
    useJobsStore().follow(job('running'))
    await flushPromises()

    expect(wrapper.find('[aria-label="Downloading Harbour Lights"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Downloading Low Tide"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Downloading High Water"]').exists()).toBe(true)
  })

  it("can't download a song its artist doesn't allow", async () => {
    const { wrapper } = await setUp()
    expect(wrapper.find('[aria-label="Dawn can\'t be downloaded"]').exists()).toBe(true)
    expect(wrapper.find('[aria-label="Download Dawn into my Inbox"]').exists()).toBe(false)
  })

  it('leads back to Discover, also when its address was opened directly', async () => {
    const { wrapper, router } = await setUp()
    const back = wrapper.get('button[aria-label="Back to Discover"]')
    expect(back.text()).toBe('Discover')
    await back.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('discover')
  })

  it('says when the Album is gone', async () => {
    const { wrapper } = await setUp(true)
    expect(wrapper.get('[role=alert]').text()).toBe('That Album is gone.')
  })
})
