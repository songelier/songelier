import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import DemoSettingsView from '@/demo/SettingsView.vue'
import { stubServer } from '@/stores/__tests__/fakeServer'
import { useSessionStore } from '@/stores/session'
import SettingsView from '@/views/SettingsView.vue'

const next = new Date(2026, 11, 19, 17, 0)

async function open(page: typeof SettingsView, status: Response | null) {
  stubServer((_method, url) => {
    if (url === '/demo/status.json') return status ?? new Response(null, { status: 404 })
    if (url === '/api/features') return Response.json({ phone_apps: true, mail: false })
    return Response.json([])
  })
  useSessionStore().member = {
    id: 2,
    username: 'jane.doe',
    admin: false,
    color: 'teal',
    theme: 'system',
  } as never
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<div />' } }],
  })
  await router.push('/')
  const wrapper = mount(page, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

describe('Settings in the demo', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('has no password or email forms, and says why', async () => {
    const page = await open(DemoSettingsView, null)

    expect(page.find('input[type="password"]').exists()).toBe(false)
    expect(page.find('input[type="email"]').exists()).toBe(false)
    expect(page.get('#account').text()).toBe('Password and email')
  })

  it('says in Phone apps when keys stop working, and that they are shared', async () => {
    const page = await open(
      DemoSettingsView,
      Response.json({ last_reset: next.toISOString(), next_reset: next.toISOString() }),
    )

    const note = page.get('[data-testid="demo-keys"]')
    expect(page.get('section[aria-labelledby="phone-apps"]').element.contains(note.element)).toBe(
      true,
    )
    expect(note.text()).toContain(
      `keys work until it is put back at ${next.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}.`,
    )
    expect(note.text()).toContain('Everyone visiting as this Member sees the same keys')
  })

  it('leaves the normal Settings as they are', async () => {
    const page = await open(SettingsView, null)

    expect(page.findAll('input[type="password"]').length).toBeGreaterThan(0)
    expect(page.find('[data-testid="demo-keys"]').exists()).toBe(false)
    expect(page.find('#account').exists()).toBe(false)
  })
})
