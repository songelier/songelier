import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { DiscoverAlbum } from '@/discover'
import { apiError, stubServer } from '@/stores/__tests__/fakeServer'
import DiscoverView from '../DiscoverView.vue'

const page = { template: '<div />' }

const ALBUM: DiscoverAlbum = {
  id: 's1',
  title: 'Low Tide Letters',
  artist: 'The Harbour Lamps',
  year: 2024,
  genre: 'Folk',
  licence: 'CC BY',
  source: 'Jamendo',
  songs: 10,
  seconds: 2460,
}

async function setUp(fail = false) {
  const fetchMock = stubServer(() =>
    fail ? apiError(502, 'Not now.') : Response.json({ genres: ['Folk', 'Jazz'], albums: [ALBUM] }),
  )
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/import', name: 'import', component: page }],
  })
  const wrapper = mount(DiscoverView, { global: { plugins: [router] } })
  await flushPromises()
  return { wrapper, fetchMock }
}

describe('DiscoverView', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows what the server finds, with its cover through the server', async () => {
    const { wrapper } = await setUp()
    expect(wrapper.text()).toContain('Low Tide Letters')
    expect(wrapper.text()).toContain('10 songs, 41 minutes · Jamendo')
    expect(wrapper.get('img').attributes('src')).toBe('/api/discover/albums/s1/cover')
  })

  it('asks again for a genre and for licences free for anything', async () => {
    const { wrapper, fetchMock } = await setUp()
    const buttons = wrapper.findAll('[aria-pressed]')
    expect(buttons.map((b) => b.text())).toEqual(['Folk', 'Jazz'])

    await buttons[1]!.trigger('click')
    await flushPromises()
    expect(fetchMock.mock.lastCall![0]).toBe(
      '/api/discover/albums?search=&fully_free=false&genre=Jazz',
    )

    await wrapper.findAll('[role=radio]')[1]!.trigger('click')
    await flushPromises()
    expect(fetchMock.mock.lastCall![0]).toContain('fully_free=true')
  })

  it('marks an Album downloaded', async () => {
    const { wrapper } = await setUp()
    await wrapper.get('[aria-label="Download Low Tide Letters into my Inbox"]').trigger('click')
    expect(wrapper.find('[aria-label="Low Tide Letters is in my Inbox"]').exists()).toBe(true)
  })

  it("says when it couldn't search", async () => {
    const { wrapper } = await setUp(true)
    expect(wrapper.get('[role=alert]').text()).toContain("Couldn't search just now")
  })
})
