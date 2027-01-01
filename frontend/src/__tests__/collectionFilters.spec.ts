import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import App from '../App.vue'
import router from '../router'
import { stubServer } from '../stores/__tests__/fakeServer'

let asked: string[]
/** The last list of songs or artists asked for. */
const lastList = () =>
  asked.filter((url) => /^\/api\/(collection|library)(\/artists)?\?/.test(url)).at(-1)

beforeEach(() => {
  setActivePinia(createPinia())
  asked = []
  stubServer((_method, url) => {
    asked.push(url)
    if (url === '/api/me')
      return Response.json({ username: 'miles', admin: true, color: 'cobalt', theme: 'system' })
    if (url === '/api/inbox') return Response.json({ count: 0, albums: [] })
    if (url === '/api/health') return Response.json({ status: 'ok' })
    if (url === '/api/playlists') return Response.json({ playlists: [] })
    if (url.startsWith('/api/collection/artists')) return Response.json({ total: 0, artists: [] })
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

it('filters the Collection in every view until the filters are turned off', async () => {
  await router.push('/collection')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  const chip = (text: string) => app.findAll('button[aria-pressed]').find((b) => b.text() === text)!
  const query = () => router.currentRoute.value.query

  await chip('Not in my Library').trigger('click')
  await flushPromises()
  expect(query()['not-in-library']).toBe('1')
  expect(lastList()).toContain('not_in_library=true')
  expect(app.text()).toContain('Everything in the Collection is in your Library')

  await chip('30 days').trigger('click')
  await flushPromises()
  expect(query()).toMatchObject({ 'not-in-library': '1', added: '30' })
  expect(lastList()).toContain('added_days=30')
  expect(app.text()).toContain(
    'Everything that came into the Collection in the last 30 days is in your Library',
  )
  // The spans exclude each other.
  await chip('7 days').trigger('click')
  await flushPromises()
  expect(query().added).toBe('7')
  expect(chip('30 days').attributes('aria-pressed')).toBe('false')

  const artists = app.findAll('[role="radio"]').find((b) => b.text() === 'Artists')!
  await artists.trigger('click')
  await flushPromises()
  expect(router.currentRoute.value.name).toBe('collection-artists')
  expect(lastList()).toMatch(/^\/api\/collection\/artists\?.*not_in_library=true/)
  expect(lastList()).toContain('added_days=7')

  await chip('Not in my Library').trigger('click')
  await flushPromises()
  await chip('7 days').trigger('click')
  await flushPromises()
  expect(query()).toEqual({})
  expect(lastList()).not.toMatch(/not_in_library|added_days/)

  app.unmount()
})

it("doesn't filter My Library", async () => {
  await router.push('/?not-in-library=1&added=7')
  const app = mount(App, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()

  expect(app.find('[role="group"][aria-label="Filters"]').exists()).toBe(false)
  expect(lastList()).toMatch(/^\/api\/library\?/)
  expect(lastList()).not.toMatch(/not_in_library|added_days/)

  app.unmount()
})
