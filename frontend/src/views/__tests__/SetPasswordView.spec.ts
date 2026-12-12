import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { apiError, type Handler, stubServer } from '@/stores/__tests__/fakeServer'
import { useSessionStore } from '@/stores/session'
import SetPasswordView from '../SetPasswordView.vue'

const NO_LONGER_WORKS = 'This link no longer works. Ask an Admin for a new one.'
const anna = {
  username: 'anna',
  admin: false,
  email: null,
  email_confirmed: false,
  color: 'teal',
  theme: 'system',
  preferences: {},
} as const

async function open(handler: Handler) {
  const server = stubServer(handler)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/set-password', component: SetPasswordView },
    ],
  })
  await router.push('/set-password#abc')
  const wrapper = mount(SetPasswordView, { global: { plugins: [router] } })
  await flushPromises()
  async function choose(password: string, again = password) {
    const [, first, second] = wrapper.findAll('input')
    await first!.setValue(password)
    await second!.setValue(again)
    await wrapper.get('form').trigger('submit')
    await flushPromises()
  }
  return { server, router, wrapper, choose }
}

const invited: Handler = (_method, url) =>
  Response.json(url.endsWith('/open') ? { username: 'anna', invited: true } : anna)

describe('SetPasswordView', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('welcomes a new Member, who chooses a password and is logged in', async () => {
    const { server, router, wrapper, choose } = await open(invited)
    expect(wrapper.get('h2').text()).toBe('Welcome, anna')

    await choose('my own secret')

    expect(server.mock.lastCall![0]).toBe('/api/password-links/use')
    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({
      token: 'abc',
      password: 'my own secret',
    })
    expect(useSessionStore().member?.username).toBe('anna')
    expect(router.currentRoute.value.fullPath).toBe('/')
  })

  it('never puts the token in an address the server sees', async () => {
    const { server, choose } = await open(invited)
    await choose('my own secret')

    for (const [url] of server.mock.calls) expect(url).not.toContain('abc')
  })

  it('checks the password before using the link', async () => {
    const { server, wrapper, choose } = await open(invited)

    await choose('my own secret', 'my own secrets')
    expect(wrapper.get('[role="alert"]').text()).toBe("The passwords don't match.")
    await choose('short')
    expect(wrapper.get('[role="alert"]').text()).toBe('Passwords need at least 10 characters.')

    expect(server).toHaveBeenCalledTimes(1) // opening it
  })

  it("says when a link doesn't work, at first or by the time it is used", async () => {
    const gone = await open(() => apiError(404, NO_LONGER_WORKS))
    expect(gone.wrapper.text()).toContain(NO_LONGER_WORKS)
    expect(gone.wrapper.find('form').exists()).toBe(false)

    const late = await open((method, url, body) =>
      url.endsWith('/open') ? invited(method, url, body) : apiError(404, NO_LONGER_WORKS),
    )
    await late.choose('my own secret')
    expect(late.wrapper.text()).toContain(NO_LONGER_WORKS)
    expect(late.wrapper.find('form').exists()).toBe(false)
  })

  it('warns when someone else is logged in on this browser', async () => {
    useSessionStore().member = { ...anna, username: 'michael' }

    const { wrapper } = await open(invited)

    expect(wrapper.text()).toContain('michael is logged in here. This logs you in as anna instead.')
  })

  it('follows another link opened in the same tab', async () => {
    const { server, router } = await open(invited)

    await router.push('/set-password#def')
    await flushPromises()

    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({ token: 'def' })
  })
})
