import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import App from '@/App.vue'
import router from '@/router'
import { stubServer } from '@/stores/__tests__/fakeServer'

const mix = { id: 4, name: 'Mix', songs: 0, seconds: 0 }

// jsdom has no dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

beforeEach(() => {
  setActivePinia(createPinia())
  stubServer((_method, url) => {
    if (url === '/api/me')
      return Response.json({ username: 'michael', admin: true, color: 'cobalt', theme: 'system' })
    if (url === '/api/playlists') return Response.json({ playlists: [mix] })
    if (url === '/api/playlists/4') return Response.json({ ...mix, entries: [] })
    if (url === '/api/inbox') return Response.json({ count: 0, albums: [] })
    return Response.json({ total: 0, total_albums: 0, total_seconds: 0, tracks: [] })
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

it("asks about deleting from the sidebar's menu, also the Playlist opened last", async () => {
  await router.push('/playlists/4')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const asks = () => app.text().includes('Delete the Playlist “Mix”?')
  expect(asks()).toBe(false)

  await router.push('/')
  await flushPromises()
  await router.push('/playlists/4?delete')
  await flushPromises()

  expect(asks()).toBe(true)
  expect(router.currentRoute.value.fullPath).toBe('/playlists/4')

  app.unmount()
})
