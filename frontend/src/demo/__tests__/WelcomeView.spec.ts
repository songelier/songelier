import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import WelcomeView from '@/demo/WelcomeView.vue'
import { useSessionStore } from '@/stores/session'
import { apiError, stubServer } from '@/stores/__tests__/fakeServer'

const MINUTE = 60 * 1000
const jane = { id: 2, username: 'jane.doe', admin: false, color: 'teal', theme: 'system' }

async function open(path = '/login') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'library', component: { template: '<div />' } },
      { path: '/playlists', name: 'playlists', component: { template: '<div />' } },
      { path: '/login', name: 'login', component: WelcomeView },
    ],
  })
  await router.push(path)
  const wrapper = mount(WelcomeView, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return { wrapper, router }
}

function card(wrapper: Awaited<ReturnType<typeof open>>['wrapper'], name: string) {
  return wrapper.get(`button[aria-label="Log in as ${name}"]`)
}

describe('WelcomeView', () => {
  let requests: string[]
  let status: Response | null

  beforeEach(() => {
    setActivePinia(createPinia())
    requests = []
    status = Response.json({
      last_reset: new Date(Date.now() - 5 * MINUTE).toISOString(),
      next_reset: new Date(Date.now() + 55 * MINUTE).toISOString(),
    })
    stubServer((method, url) => {
      requests.push(`${method} ${url}`)
      if (url === '/demo/status.json') return status ?? new Response(null, { status: 404 })
      if (url === '/demo/login/jane.doe') return new Response(null, { status: 204 })
      if (url === '/api/me') return Response.json(jane)
      return apiError(404, 'Not found')
    })
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows the family, each with their story', async () => {
    const { wrapper } = await open()

    const cards = wrapper.findAll('ul[aria-label="The Doe family"] button')
    expect(cards.map((c) => c.attributes('aria-label'))).toEqual([
      'Log in as John Doe',
      'Log in as Jane Doe',
      'Log in as Tiny Doe',
    ])
    expect(card(wrapper, 'Tiny Doe').text()).toContain('tiny.doe')
    expect(card(wrapper, 'Tiny Doe').text()).toContain('Chiptune and ukulele')
    expect(card(wrapper, 'Tiny Doe').text()).toContain('Be Tiny')
  })

  it('logs in as the one chosen, and goes on to where the visitor was going', async () => {
    const { wrapper, router } = await open('/login?redirect=/playlists')

    await card(wrapper, 'Jane Doe').trigger('click')
    await flushPromises()

    expect(requests).toContain('POST /demo/login/jane.doe')
    expect(useSessionStore().member?.username).toBe('jane.doe')
    expect(router.currentRoute.value.path).toBe('/playlists')
  })

  it('says when the demo was just put back, and when next', async () => {
    const { wrapper } = await open()

    expect(wrapper.get('[role="status"]').text()).toContain('The demo was put back at')
    expect(wrapper.text()).toMatch(/puts itself back every hour, next at \d/)
  })

  it("says nothing about times the server doesn't give", async () => {
    status = null
    const { wrapper } = await open()

    expect(wrapper.find('[role="status"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('puts itself back every hour.')
  })

  it('stays, and says so, when logging in fails', async () => {
    stubServer((_method, url) =>
      url === '/demo/status.json' ? Response.json({}) : new Response(null, { status: 502 }),
    )
    const { wrapper, router } = await open()

    await card(wrapper, 'John Doe').trigger('click')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe(
      "Couldn't log in just now. Try again in a moment.",
    )
    expect(router.currentRoute.value.path).toBe('/login')
  })
})
