// Preferences of another shape than the app saves (#62) leave the pages working.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import App from '@/App.vue'
import router from '@/router'
import { stubServer } from '@/stores/__tests__/fakeServer'

const broken = {
  view: 'nowhere',
  inbox_view: 7,
  columns: { 'library.wide': 5, 'playlists.wide': ['constructor'] },
  sort: { library: { key: 'nonsense', descending: 'yes' }, playlists: 'position' },
}

const song = {
  id: 3,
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
  imported_at: '2026-12-11T10:00:00',
  in_library: true,
  in_inbox: false,
  rating: 0,
  mark: null,
  plays: 0,
  added_at: '2026-12-11T10:00:00',
}

let server: ReturnType<typeof stubServer>

beforeEach(() => {
  setActivePinia(createPinia())
  server = stubServer((_method, url) => {
    if (url === '/api/me') {
      return Response.json({
        username: 'miles',
        admin: false,
        color: 'cobalt',
        theme: 'system',
        preferences: broken,
      })
    }
    if (url === '/api/playlists') return Response.json({ playlists: [] })
    if (url === '/api/inbox') return Response.json({ count: 0, albums: [] })
    return Response.json({ total: 1, total_albums: 1, total_seconds: 252, tracks: [song] })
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

it('shows My Library as if nothing were chosen', async () => {
  await router.push('/')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()

  expect(app.text()).toContain('Walk of Life')
  const headers = app.findAll('th').map((th) => th.text())
  expect(headers).toEqual(expect.arrayContaining(['Name', 'Time', 'Artist', 'Album']))
  const asked = server.mock.calls.map(([url]) => url)
  expect(asked.some((url) => url.includes('nonsense'))).toBe(false)

  app.unmount()
})
