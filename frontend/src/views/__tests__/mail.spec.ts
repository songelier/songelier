// The pages about email: asking for a reset link, and confirming an address.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { apiError, type Handler, stubServer } from '@/stores/__tests__/fakeServer'
import { useFeaturesStore } from '@/stores/features'
import { useSessionStore } from '@/stores/session'
import ConfirmEmailView from '../ConfirmEmailView.vue'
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

async function open(page: Component, handler: Handler, hash = '') {
  const server = stubServer((method, url, body) =>
    url === '/api/me/api-keys' ? Response.json([]) : handler(method, url, body),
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
afterEach(() => vi.unstubAllGlobals())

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

describe('ConfirmEmailView', () => {
  it("confirms the logged-in Member's address", async () => {
    useSessionStore().member = anna

    const { server, wrapper } = await open(
      ConfirmEmailView,
      () => Response.json({ ...anna, email_confirmed: true }),
      '#abc',
    )

    expect(server.mock.lastCall![0]).toBe('/api/me/email/confirm')
    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({ token: 'abc' })
    expect(wrapper.get('[role="status"]').text()).toContain('anna@example.com is confirmed.')
    expect(useSessionStore().member?.email_confirmed).toBe(true)
  })

  it('says who is logged in when the link is not for them', async () => {
    useSessionStore().member = anna

    const { wrapper } = await open(ConfirmEmailView, () => apiError(404, "It doesn't work."))

    expect(wrapper.get('[role="alert"]').text()).toBe("It doesn't work.")
    expect(wrapper.text()).toContain('You are logged in as anna.')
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
    const urls = page.server.mock.calls.map(([url]) => url)
    return { form, urls }
  }

  it('mails a link to confirm a new address', async () => {
    const { form, urls } = await save(
      (_method, url) =>
        url === '/api/me/email' ? Response.json(anna) : new Response(null, { status: 204 }),
      true,
    )

    expect(urls.at(-1)).toBe('/api/me/email/send-confirmation')
    expect(form.get('[role="status"]').text()).toContain("We've mailed a link to anna@example.com")
    expect(form.text().replace(/\s+/g, ' ')).toContain(
      "anna@example.com isn't confirmed yet. Mail me a link to confirm it.",
    )
  })

  it('only saves it without a mail server', async () => {
    const { form, urls } = await save(() => Response.json(anna), false)

    expect(urls).not.toContain('/api/me/email/send-confirmation')
    expect(form.get('[role="status"]').text()).toBe('Email address saved.')
    expect(form.text()).not.toContain('confirmed')
  })
})
