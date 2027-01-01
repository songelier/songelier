import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import App from '../App.vue'
import router from '../router'
import { apiError, stubServer } from '../stores/__tests__/fakeServer'

const ARTIST = {
  key: 'dire straits',
  name: 'Dire Straits',
  albums: 1,
  songs: 1,
  seconds: 252,
  in_library: 0,
}

const SONG = {
  id: 1,
  title: 'Walk of Life',
  artist: 'Dire Straits',
  album: 'Brothers in Arms',
  album_key: 'brothers in arms\u001fdire straits',
  album_artist: 'Dire Straits',
  year: 1985,
  disc_number: 1,
  track_number: 3,
  seconds: 252,
  has_artwork: false,
  imported_by: 'miles',
  imported_at: '2026-12-11T09:00:00',
  in_library: false,
  in_inbox: false,
  rating: 0,
  mark: null,
  plays: 0,
  added_at: null,
}

beforeEach(() => {
  setActivePinia(createPinia())
  stubServer((_method, url) => {
    if (url === '/api/me')
      return Response.json({ username: 'miles', admin: true, color: 'cobalt', theme: 'system' })
    if (url === '/api/inbox') return Response.json({ count: 0, albums: [] })
    if (url === '/api/health') return Response.json({ status: 'ok' })
    if (url === '/api/playlists') return Response.json({ playlists: [] })
    if (url.startsWith('/api/collection/artists'))
      return Response.json({ total: 1, artists: [ARTIST] })
    if (url.startsWith('/api/discover/')) return apiError(404, 'That Album is gone.')
    return Response.json({ total: 1, total_albums: 1, total_seconds: 252, tracks: [SONG] })
  })
  vi.stubGlobal(
    'IntersectionObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  )
})
afterEach(() => vi.unstubAllGlobals())

it('leads back from an artist to where they were found, by its name', async () => {
  await router.push('/collection')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const back = () => app.find('button[aria-label^="Back"]')
  expect(back().exists()).toBe(false) // a list has filters there instead

  await router.push('/collection/artists')
  await router.push('/collection/artists/dire%20straits')
  await flushPromises()
  expect(back().attributes('aria-label')).toBe('Back to Artists')
  expect(back().text()).toBe('Artists')

  await router.push('/collection/albums/brothers%20in%20arms%1Fdire%20straits')
  await flushPromises()
  // From one artist to one of their Albums: back to the artist.
  expect(back().text()).toBe('Back')

  // An Album that Discover found: back to what was searched for there.
  await router.push('/discover?search=The+Lamps')
  await router.push('/discover/jamendo/101')
  await flushPromises()
  expect(back().text()).toBe('Discover')

  app.unmount()
})
