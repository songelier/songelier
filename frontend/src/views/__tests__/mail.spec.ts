// What an instance with a mail server asks: codes for logging in and for
// confirming an address, and a reset link.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { apiError, type Handler, stubServer } from '@/stores/__tests__/fakeServer'
import { useFeaturesStore } from '@/stores/features'
import { useSessionStore } from '@/stores/session'
import ForgotPasswordView from '../ForgotPasswordView.vue'
import LoginView from '../LoginView.vue'
import SettingsView from '../SettingsView.vue'

const anna = {
  username: 'anna',
  admin: false,
  email: 'anna@example.com',
  email_confirmed: false,
  color: 'teal',
  theme: 'system',
  preferences: {},
} as const

const sent = {
  token: 'abc',
  mailed_to: 'a…@example.com',
  expires_at: '2099-12-12T12:00:00',
}

async function open(page: Component, handler: Handler, hash = '') {
  const server = stubServer((method, url, body) =>
    ['/api/me/api-keys', '/api/me/logins'].includes(url)
      ? Response.json([])
      : handler(method, url, body),
  )
  const blank = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: blank },
      { path: '/login', name: 'login', component: blank },
      { path: '/settings', name: 'settings', component: blank },
      { path: '/forgot-password', name: 'forgot-password', component: blank },
    ],
  })
  await router.push(`/${hash}`)
  const wrapper = mount(page, { global: { plugins: [router] } })
  await flushPromises()
  return { server, wrapper }
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

describe('LoginView', () => {
  it('offers a reset link only with a mail server', async () => {
    const { wrapper } = await open(LoginView, () => Response.json({}))
    expect(wrapper.text()).toContain('Ask an Admin for a link')
    expect(wrapper.find('a').exists()).toBe(false)

    useFeaturesStore().mail = true
    await flushPromises()

    expect(wrapper.get('a').text()).toBe('Forgot your password?')
    expect(wrapper.get('a').attributes('href')).toBe('/forgot-password')
  })

  async function givePassword(code: Handler) {
    const page = await open(LoginView, (method, url, body) =>
      url === '/api/session' ? Response.json(sent, { status: 202 }) : code(method, url, body),
    )
    await page.wrapper.findAll('input')[0]!.setValue('anna')
    await page.wrapper.findAll('input')[1]!.setValue('my own secret')
    await submit(page.wrapper)
    return page
  }

  async function submit(wrapper: Awaited<ReturnType<typeof open>>['wrapper']) {
    await wrapper.get('form').trigger('submit')
    await flushPromises()
  }

  it('asks for the code that was mailed', async () => {
    const { server, wrapper } = await givePassword((_method, _url, body) =>
      (body as { code: string }).code === '123456'
        ? Response.json(anna)
        : apiError(400, "That isn't the code."),
    )
    expect(wrapper.text()).toContain("We've sent a code to a…@example.com.")
    expect(wrapper.get('input').attributes('autocomplete')).toBe('one-time-code')
    expect(useSessionStore().member).toBeNull()

    await wrapper.get('input').setValue('111111')
    await submit(wrapper)
    expect(wrapper.get('[role="alert"]').text()).toBe("That isn't the code.")

    await wrapper.get('input').setValue('123456')
    await submit(wrapper)
    expect(server.mock.lastCall![0]).toBe('/api/session/code')
    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({
      token: 'abc',
      code: '123456',
    })
    expect(useSessionStore().member?.username).toBe('anna')
    expect(sessionStorage.getItem('login-code')).toBeNull()
  })

  it('starts again when the code can no longer work', async () => {
    const { wrapper } = await givePassword(() => apiError(404, 'This code no longer works.'))

    await wrapper.get('input').setValue('123456')
    await submit(wrapper)

    expect(wrapper.get('[role="alert"]').text()).toContain('Log in again to get a new one.')
    expect(wrapper.findAll('input')).toHaveLength(2)
  })

  it('still asks for it when the page was reloaded meanwhile', async () => {
    await givePassword(() => apiError(500, 'Not asked.'))

    setActivePinia(createPinia())
    const { wrapper } = await open(LoginView, () => Response.json(anna))
    expect(wrapper.text()).toContain("We've sent a code to a…@example.com.")

    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Start again')!
      .trigger('click')
    expect(wrapper.findAll('input')).toHaveLength(2)
    expect(sessionStorage.getItem('login-code')).toBeNull()
  })

  it('forgets a code that has run out', async () => {
    sessionStorage.setItem(
      'login-code',
      JSON.stringify({ ...sent, expires_at: '2020-01-01T00:00:00' }),
    )

    const { wrapper } = await open(LoginView, () => Response.json(anna))

    expect(wrapper.findAll('input')).toHaveLength(2)
  })
})

describe('ForgotPasswordView', () => {
  it('asks for a link, without saying whether there is such a Member', async () => {
    const { server, wrapper } = await open(ForgotPasswordView, () =>
      Response.json(null, { status: 202 }),
    )

    await wrapper.get('input').setValue('anna')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(server.mock.lastCall![0]).toBe('/api/password-links/request')
    expect(wrapper.get('[role="status"]').text()).toContain('If anna has a confirmed email address')
  })

  it('says when too many were asked for', async () => {
    const { wrapper } = await open(ForgotPasswordView, () => apiError(429, 'Too many mails.'))

    await wrapper.get('input').setValue('anna')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe('Too many mails.')
  })
})

describe('SettingsView', () => {
  async function save(handler: Handler, mail: boolean) {
    useSessionStore().member = { ...anna, email: null }
    useFeaturesStore().mail = mail
    const page = await open(SettingsView, handler)
    const form = page.wrapper.get('form[aria-labelledby="email"]')
    await form.findAll('input')[0]!.setValue('anna@example.com')
    await form.findAll('input')[1]!.setValue('my own secret')
    await form.trigger('submit')
    await flushPromises()
    return { form, server: page.server }
  }

  const withCode =
    (answer: () => Response): Handler =>
    (_method, url) =>
      url === '/api/me/email'
        ? Response.json({ ...sent, mailed_to: 'anna@example.com' }, { status: 202 })
        : answer()

  it('saves an address once the code mailed there is typed in', async () => {
    const { form, server } = await save(
      withCode(() => Response.json({ ...anna, email_confirmed: true })),
      true,
    )
    expect(form.get('[role="status"]').text()).toContain("We've sent a code to anna@example.com.")
    expect(useSessionStore().member?.email).toBeNull()

    await form.get('input').setValue('123456')
    await form.trigger('submit')
    await flushPromises()

    expect(server.mock.lastCall![0]).toBe('/api/me/email/confirm')
    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({
      token: 'abc',
      code: '123456',
    })
    expect(form.get('[role="status"]').text()).toBe('anna@example.com is confirmed.')
    expect(useSessionStore().member?.email_confirmed).toBe(true)
  })

  it('allows another try, until the code can no longer work', async () => {
    let status = 400
    const { form } = await save(
      withCode(() => apiError(status, `No: ${status}.`)),
      true,
    )

    await form.trigger('submit')
    await flushPromises()
    expect(form.get('[role="alert"]').text()).toBe('No: 400.')
    expect(form.findAll('input')).toHaveLength(1)

    status = 404
    await form.trigger('submit')
    await flushPromises()
    expect(form.get('[role="alert"]').text()).toBe('No: 404.')
    expect(form.findAll('input')).toHaveLength(2)
  })

  it('saves it at once without a mail server', async () => {
    const { form } = await save(() => Response.json(anna), false)

    expect(form.get('[role="status"]').text()).toBe('Email address saved.')
    expect(form.text()).not.toContain('confirmed')
  })
})
