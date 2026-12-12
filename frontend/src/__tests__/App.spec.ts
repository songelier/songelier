import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import App from '../App.vue'
import router from '../router'
import { useFeaturesStore } from '../stores/features'
import { useSessionStore } from '../stores/session'
import { stubServer } from '../stores/__tests__/fakeServer'

const song = {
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
  imported_by: 'michael',
  imported_at: '2026-12-11T09:00:00',
  in_library: true,
  rating: 0,
  mark: null,
  plays: 0,
  added_at: '2026-12-11T09:00:00',
}

beforeEach(() => {
  setActivePinia(createPinia())
  stubServer((_method, url) => {
    if (url === '/api/me')
      return Response.json({ username: 'michael', admin: true, color: 'cobalt', theme: 'system' })
    if (url === '/api/inbox') return Response.json({ count: 0, albums: [] })
    if (url === '/api/health') return Response.json({ status: 'ok' })
    if (url === '/api/playlists') return Response.json({ playlists: [] })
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

it('shows each view of a list afresh when switching between them', async () => {
  await router.push('/')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const albumBlocks = () => app.findAll('article').length
  const sortableColumns = () => app.findAll('thead button').length

  expect(sortableColumns()).toBeGreaterThan(0)
  await router.push('/albums')
  await flushPromises()
  expect(albumBlocks()).toBe(1)
  await router.push('/')
  await flushPromises()
  expect(albumBlocks()).toBe(0)
  expect(sortableColumns()).toBeGreaterThan(0)
  await router.push('/collection')
  await flushPromises()
  expect(app.text()).toContain('Imported by')

  app.unmount()
})

it('jumps to the search box with / or Cmd/Ctrl+F', async () => {
  await router.push('/')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const box = app.get<HTMLInputElement>('input[type="search"]').element
  const press = (
    key: string,
    options: KeyboardEventInit = {},
    target: EventTarget = document.body,
  ) => {
    const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...options })
    target.dispatchEvent(event)
    return event
  }

  expect(press('/').defaultPrevented).toBe(true)
  expect(document.activeElement).toBe(box)

  box.blur()
  expect(press('f', { metaKey: true }).defaultPrevented).toBe(true)
  expect(document.activeElement).toBe(box)
  box.blur()
  press('f', { ctrlKey: true })
  expect(document.activeElement).toBe(box)

  // "/" typed into a field is just a character.
  expect(press('/', {}, box).defaultPrevented).toBe(false)

  app.unmount()
})

it('asks for an email address that works, on an instance that sends mail', async () => {
  await router.push('/')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const notice = () => app.findAll('a').find((a) => a.attributes('href') === '/settings#email')
  expect(notice()).toBeUndefined()

  useFeaturesStore().mail = true
  await flushPromises()
  expect(notice()!.text()).toBe('Add your email address')

  const session = useSessionStore()
  session.member = { ...session.member!, email: 'm@example.com' }
  await flushPromises()
  expect(notice()!.text()).toBe('Confirm that m@example.com is your address')

  session.member = { ...session.member!, email_confirmed: true }
  await flushPromises()
  expect(notice()).toBeUndefined()

  app.unmount()
})
