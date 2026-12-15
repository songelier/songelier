import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import App from '../App.vue'
import AppSidebar from '../components/AppSidebar.vue'
import { isPhone } from '../phone'
import router from '../router'
import { useFeaturesStore } from '../stores/features'
import { useJobsStore } from '../stores/jobs'
import { usePlayerStore } from '../stores/player'
import { useSessionStore } from '../stores/session'
import { apiError, stubServer } from '../stores/__tests__/fakeServer'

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
  in_inbox: false,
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

it('has tabs and a small player on a phone, whose full player closes with Back', async () => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.open = true
  }
  // Nor does jsdom play anything.
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue()
  isPhone.value = true
  await router.push('/')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  expect(app.find('aside').exists()).toBe(false)
  expect(app.find('table').exists()).toBe(false)
  expect(app.get('nav').text()).toContain('Playlists')
  expect(app.find('[aria-label="Player"]').exists()).toBe(false)

  await app.get('ul[aria-label="Songs"] li button').trigger('click')
  await flushPromises()
  expect(usePlayerStore().nowPlaying?.title).toBe('Walk of Life')
  await app.get('[aria-label="Player"] button').trigger('click')
  await flushPromises()
  expect(app.find('dialog[aria-label="Player"]').exists()).toBe(true)

  router.back()
  await vi.waitFor(() => expect(app.find('dialog[aria-label="Player"]').exists()).toBe(false))
  expect(router.currentRoute.value.fullPath).toBe('/')

  app.unmount()
  isPhone.value = false
})

it('keeps a list when going back to it, and loads it afresh otherwise', async () => {
  await router.push('/collection/albums')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const loads = () =>
    vi
      .mocked(fetch)
      .mock.calls.filter(([url]) => String(url).startsWith('/api/collection?offset=0')).length
  expect(loads()).toBe(1)

  await app.get('article h2 a').trigger('click')
  await flushPromises()
  router.back()
  await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/collection/albums'))
  await flushPromises()
  expect(app.findAll('article')).toHaveLength(1)
  expect(loads()).toBe(1)

  await router.push('/')
  await router.push('/collection/albums')
  await flushPromises()
  expect(loads()).toBe(2)

  app.unmount()
})

it('shows an Album added on its own page when going back to the list', async () => {
  const answer = vi.mocked(fetch).getMockImplementation()!
  vi.mocked(fetch).mockImplementation(async (url, init) => {
    if (init?.method === 'POST') return Response.json({ added: 1 })
    if (String(url).startsWith('/api/collection/ids')) return Response.json({ ids: [1] })
    if (String(url).startsWith('/api/collection?'))
      return Response.json({
        total: 1,
        total_albums: 1,
        total_seconds: 252,
        tracks: [
          {
            ...song,
            in_library: false,
          },
        ],
      })
    return answer(url, init)
  })
  await router.push('/collection/albums')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const add = () => app.findAll('[aria-label^="Add "][aria-label$="to my Library"]')
  expect(add().length).toBeGreaterThan(0)

  await app.get('article h2 a').trigger('click')
  await flushPromises()
  await add()[0]!.trigger('click')
  await flushPromises()
  expect(add()).toHaveLength(0)
  router.back()
  await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/collection/albums'))
  await flushPromises()
  expect(app.findAll('article')).toHaveLength(1)
  expect(add()).toHaveLength(0)

  app.unmount()
})

it('says when an edit of the Collection failed, and loads what it did change', async () => {
  await router.push('/collection')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const loads = () =>
    vi
      .mocked(fetch)
      .mock.calls.filter(([url]) => String(url).startsWith('/api/collection?offset=0')).length
  const before = loads()
  const job = { id: 3, kind: 'edit_collection', done: 1, total: 2, result: null, error: null }

  useJobsStore().jobs = [{ ...job, status: 'running' }]
  await flushPromises()
  expect(app.find('[role="alert"]').exists()).toBe(false)
  useJobsStore().jobs = [{ ...job, status: 'failed', error: 'Read-only file system' }]
  await flushPromises()

  expect(app.get('[role="alert"]').text()).toContain(
    "Couldn't save the tags: Read-only file system",
  )
  expect(loads()).toBe(before + 1)
  await app.get('[role="alert"] button').trigger('click')
  expect(app.find('[role="alert"]').exists()).toBe(false)

  app.unmount()
})

it('says when something done in the sidebar failed', async () => {
  await router.push('/')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const sidebar = app.getComponent(AppSidebar)
  const alert = () => app.find('[role="alert"]')
  const answer = vi.mocked(fetch).getMockImplementation()!
  const failing = () => vi.mocked(fetch).mockImplementation(async () => apiError(500, 'Oops'))

  for (const [act, message] of [
    [() => sidebar.vm.$emit('dropSongs', 4, [1]), "Couldn't add the songs."],
    [() => sidebar.vm.$emit('dropSongs', null, [1]), "Couldn't make the Playlist."],
    [() => sidebar.vm.$emit('rename', 4, 'Road trip'), "Couldn't rename the Playlist."],
    [() => sidebar.vm.$emit('logOut'), "Couldn't log out. Try again."],
  ] as const) {
    failing()
    act()
    await flushPromises()
    expect(alert().text()).toBe(message)
  }

  // The next thing that works takes it away.
  vi.mocked(fetch).mockImplementation(async () =>
    Response.json({ id: 4, name: 'Road trip', songs: 0, seconds: 0, entries: [] }),
  )
  sidebar.vm.$emit('rename', 4, 'Road trip')
  await flushPromises()
  expect(alert().exists()).toBe(false)

  vi.mocked(fetch).mockImplementation(answer)
  app.unmount()
})
