import { afterEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'

import CoverSearch from '../CoverSearch.vue'
import { apiError, stubServer } from '@/stores/__tests__/fakeServer'

const found = {
  covers: [
    { id: 'a', width: 1200, height: 1200 },
    { id: 'b', width: 600, height: 584 },
  ],
}

function render(artist = 'Pet Shop Boys', album = 'Actually') {
  return mount(CoverSearch, { props: { artist, album } })
}

describe('CoverSearch', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('searches at once, and shows the covers found with their sizes', async () => {
    const server = stubServer(() => Response.json(found))

    const wrapper = render()
    await nextTick()
    expect(wrapper.text()).toContain('Searching MusicBrainz…')
    await flushPromises()

    expect(server.mock.calls[0]![0]).toBe('/api/covers/search')
    expect(JSON.parse(server.mock.calls[0]![1]!.body as string)).toEqual({
      artist: 'Pet Shop Boys',
      album: 'Actually',
    })
    expect(wrapper.findAll('li img').map((i) => i.attributes('src'))).toEqual([
      '/api/covers/a',
      '/api/covers/b',
    ])
    expect(wrapper.findAll('li span').map((s) => s.text())).toEqual(['1200 × 1200', '600 × 584'])
  })

  it('searches again by changed terms, with no artist for a Compilation', async () => {
    const server = stubServer(() => Response.json({ covers: [] }))
    const wrapper = render('', 'Actually (Remastered)')
    await flushPromises()
    expect(wrapper.text()).toContain('No covers found for “Actually (Remastered)”')

    const [, album] = wrapper.findAll('input')
    await album!.setValue('Actually')
    await album!.trigger('keydown', { key: 'Enter' })
    await flushPromises()

    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({
      artist: null,
      album: 'Actually',
    })
  })

  it('says plainly when the service cannot be reached', async () => {
    stubServer(() => apiError(502, "Can't reach MusicBrainz right now."))
    const wrapper = render()
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe("Can't reach MusicBrainz right now.")
  })

  it('hands over a picked cover as a picture file', async () => {
    stubServer((_, url) =>
      url === '/api/covers/search'
        ? Response.json(found)
        : new Response('png', { headers: { 'Content-Type': 'image/png' } }),
    )
    const wrapper = render()
    await flushPromises()

    await wrapper.findAll('li button')[0]!.trigger('click')
    await flushPromises()

    const [[file]] = wrapper.emitted('pick') as [[File]]
    expect([file.name, file.type]).toEqual(['cover.png', 'image/png'])
  })
})
