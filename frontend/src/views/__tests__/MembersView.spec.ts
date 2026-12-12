import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { stubServer } from '@/stores/__tests__/fakeServer'
import type { MemberRow } from '@/stores/members'
import { useSessionStore } from '@/stores/session'
import MembersView from '../MembersView.vue'

// jsdom has no modal dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

function row(id: number, username: string, apiKeys: number, admin = false): MemberRow {
  return {
    id,
    username,
    admin,
    color: 'cobalt',
    created_at: '2026-12-01T10:00:00',
    last_seen_at: null,
    songs: 120,
    playlists: 0,
    imported: 0,
    inbox: 0,
    api_keys: apiKeys,
  }
}

async function setUp(members: MemberRow[]) {
  const requests: { method: string; url: string }[] = []
  stubServer((method, url) => {
    requests.push({ method, url })
    if (method === 'GET') return Response.json({ members })
    return Response.json({ ...members.find((m) => url.includes(`/${m.id}/`))!, api_keys: 0 })
  })
  useSessionStore().member = {
    username: 'michael',
    admin: true,
    color: 'cobalt',
    theme: 'system',
    preferences: {},
  }
  const page = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: page },
      { path: '/library', name: 'library', component: page },
    ],
  })
  const wrapper = mount(MembersView, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return { wrapper, requests }
}

function line(wrapper: Awaited<ReturnType<typeof setUp>>['wrapper'], name: string) {
  return wrapper.findAll('li').find((li) => li.find('.font-bold').text() === name)!
}

async function menuItem(
  wrapper: Awaited<ReturnType<typeof setUp>>['wrapper'],
  name: string,
  label: string,
) {
  await wrapper.get(`button[aria-label="More for ${name}"]`).trigger('click')
  return wrapper.findAll('[role="menuitem"]').find((i) => i.text().startsWith(label))!
}

function dialogButton(text: string): HTMLButtonElement {
  return [...document.body.querySelectorAll('dialog button')].find(
    (b) => b.textContent?.trim() === text,
  ) as HTMLButtonElement
}

describe('MembersView', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows how many API keys each Member has', async () => {
    const { wrapper } = await setUp([row(1, 'mette', 2), row(2, 'michael', 1, true)])

    expect(line(wrapper, 'mette').text()).toContain('120 songs, 2 API keys')
    expect(line(wrapper, 'michael').text()).toContain('1 API key')
    wrapper.unmount()
  })

  it("revokes a Member's API keys only once confirmed", async () => {
    const { wrapper, requests } = await setUp([row(1, 'mette', 2), row(2, 'michael', 0, true)])

    await (await menuItem(wrapper, 'mette', 'Revoke API keys…')).trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('Revoke mette’s API keys?')
    expect(document.body.textContent).toContain('2 API keys stop working at once')
    expect(requests.some((r) => r.method === 'POST')).toBe(false)

    dialogButton('Revoke keys').click()
    await flushPromises()

    expect(requests).toContainEqual({ method: 'POST', url: '/api/members/1/revoke-api-keys' })
    expect(line(wrapper, 'mette').text()).not.toContain('API key')
    expect(wrapper.text()).toContain('mette’s phone apps are logged out.')
    wrapper.unmount()
  })

  it('offers nothing to revoke for a Member without API keys', async () => {
    const { wrapper } = await setUp([row(1, 'mette', 0), row(2, 'michael', 0, true)])

    const item = await menuItem(wrapper, 'mette', 'Revoke API keys…')

    expect(item.attributes('aria-disabled')).toBe('true')
    expect(item.text()).toContain('mette has no API keys.')
    wrapper.unmount()
  })

  it('says a password reset also logs out their phone apps', async () => {
    const { wrapper } = await setUp([row(1, 'mette', 1), row(2, 'michael', 0, true)])

    await (await menuItem(wrapper, 'mette', 'Reset password…')).trigger('click')
    await flushPromises()

    expect(document.body.textContent).toContain('phone apps included: their API keys are revoked')
    wrapper.unmount()
  })
})
