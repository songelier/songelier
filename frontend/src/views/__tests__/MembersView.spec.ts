import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { stubServer } from '@/stores/__tests__/fakeServer'
import { useFeaturesStore } from '@/stores/features'
import type { MemberRow, NewLink } from '@/stores/members'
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
    email: null,
    email_confirmed: false,
    invited: false,
    can_log_in: true,
    link_expires_at: null,
  }
}

const NEXT_WEEK = '2099-12-19T14:30:00'

async function setUp(members: MemberRow[], answer: Partial<NewLink> = {}) {
  const requests: { method: string; url: string; body?: unknown }[] = []
  stubServer((method, url, body) => {
    requests.push(body === undefined ? { method, url } : { method, url, body })
    if (method === 'GET') return Response.json({ members })
    if (url === '/api/members' || url.endsWith('/link')) {
      const member = members.find((m) => url.includes(`/${m.id}/`)) ?? {
        ...row(9, 'anna', 0),
        invited: true,
        can_log_in: false,
        link_expires_at: NEXT_WEEK,
      }
      return Response.json({
        member,
        link: '/set-password#abc',
        expires_at: NEXT_WEEK,
        mailed_to: null,
        mail_problem: null,
        ...answer,
      })
    }
    return Response.json({ ...members.find((m) => url.includes(`/${m.id}/`))!, api_keys: 0 })
  })
  useSessionStore().member = {
    username: 'michael',
    admin: true,
    color: 'cobalt',
    theme: 'system',
    preferences: {},
    email: null,
    email_confirmed: false,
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

  it('adds a Member and gives the link to send them', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>()
    Object.assign(navigator, { clipboard: { writeText } })
    const { wrapper, requests } = await setUp([row(2, 'michael', 0, true)])

    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Add Member')!
      .trigger('click')
    await wrapper.findAll('dialog input')[0]!.setValue(' anna ')
    await wrapper.findAll('dialog input')[1]!.setValue('anna@example.com')
    await wrapper.get('dialog form').trigger('submit')
    await flushPromises()

    expect(requests).toContainEqual({
      method: 'POST',
      url: '/api/members',
      body: { username: 'anna', email: 'anna@example.com', admin: false, send: false },
    })
    const link = `${window.location.origin}/set-password#abc`
    expect(wrapper.get('dialog h2').text()).toBe('Send anna this link')
    expect(wrapper.get('[data-testid="link"]').text()).toBe(link)
    dialogButton('Copy link').click()
    await flushPromises()
    expect(writeText).toHaveBeenCalledWith(link)
    expect(line(wrapper, 'anna').text()).toContain('Invited')
    expect(line(wrapper, 'anna').text()).toContain('Invite link works until')

    dialogButton('Done').click()
    await flushPromises()
    expect(wrapper.find('[data-testid="link"]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('makes a reset link, which logs them out at once only if asked', async () => {
    const { wrapper, requests } = await setUp([row(1, 'mette', 1), row(2, 'michael', 0, true)])

    for (const logOut of [false, true]) {
      await (await menuItem(wrapper, 'mette', 'Reset password…')).trigger('click')
      await flushPromises()
      expect(wrapper.get('dialog').text()).toContain('Nothing changes until they use it.')
      expect(wrapper.get('dialog').text()).toContain('other devices and phone apps')
      if (logOut) await wrapper.get('dialog input[type="checkbox"]').setValue(true)
      await wrapper.get('dialog form').trigger('submit')
      await flushPromises()

      expect(requests.at(-1)).toEqual({
        method: 'POST',
        url: '/api/members/1/link',
        body: { log_out: logOut, send: false },
      })
      dialogButton('Done').click()
      await flushPromises()
    }
    wrapper.unmount()
  })

  it('shows whose link has expired, and offers a new one', async () => {
    const past = '2020-01-01T00:00:00'
    const { wrapper } = await setUp([
      { ...row(1, 'anna', 0), invited: true, can_log_in: false, link_expires_at: past },
      { ...row(2, 'mette', 0), link_expires_at: past },
      row(3, 'michael', 0, true),
    ])

    expect(line(wrapper, 'anna').text()).toContain("Can't log in: the invite link has expired")
    expect(line(wrapper, 'mette').text()).not.toContain('link')
    expect((await menuItem(wrapper, 'anna', 'New invite link…')).exists()).toBe(true)
    wrapper.unmount()
  })

  it("doesn't count an invited Admin as the one there must be", async () => {
    const { wrapper } = await setUp([
      { ...row(1, 'anna', 0, true), invited: true, can_log_in: false },
      row(2, 'michael', 0, true),
    ])

    const item = await menuItem(wrapper, 'michael', 'Remove Admin')

    expect(item.attributes('aria-disabled')).toBe('true')
    wrapper.unmount()
  })

  describe('with a mail server', () => {
    const confirmed = { ...row(1, 'mette', 0), email: 'm@example.com', email_confirmed: true }
    const me = row(2, 'michael', 0, true)
    const sent = { link: null, mailed_to: 'm@example.com' }
    beforeEach(() => (useFeaturesStore().mail = true))

    it('mails an invite link, and says where it went', async () => {
      const { wrapper, requests } = await setUp([me], { ...sent, mailed_to: 'anna@example.com' })

      await wrapper
        .findAll('button')
        .find((b) => b.text() === 'Add Member')!
        .trigger('click')
      await wrapper.findAll('dialog input')[0]!.setValue('anna')
      expect(wrapper.get('dialog').text()).not.toContain('Mail them')
      expect(wrapper.get('dialog [type="submit"]').attributes('disabled')).toBeDefined()
      await wrapper.findAll('dialog input')[1]!.setValue('anna@example.com')
      expect(wrapper.get('dialog').text()).toContain('Mail them the invite link')
      await wrapper.get('dialog form').trigger('submit')
      await flushPromises()

      expect(requests.at(-1)!.body).toMatchObject({ send: true })
      expect(wrapper.find('dialog').exists()).toBe(false)
      expect(wrapper.get('[role="status"]').text()).toContain(
        'The link for anna was sent to anna@example.com.',
      )
      wrapper.unmount()
    })

    it('mails a reset link, unless they are logged out everywhere', async () => {
      const { wrapper, requests } = await setUp([confirmed, me], sent)

      await (await menuItem(wrapper, 'mette', 'Reset password…')).trigger('click')
      await flushPromises()
      expect(wrapper.get('dialog').text()).toContain('Mail it to m@example.com')
      const logOut = wrapper.findAll('dialog input[type="checkbox"]')[0]!
      await logOut.setValue(true)
      expect(wrapper.get('dialog').text()).not.toContain('Mail it to')
      await logOut.setValue(false)
      await wrapper.get('dialog form').trigger('submit')
      await flushPromises()

      expect(requests.at(-1)!.body).toEqual({ log_out: false, send: true })
      wrapper.unmount()
    })

    it("shows who can't log in for lack of an address", async () => {
      const { wrapper } = await setUp([
        confirmed,
        row(3, 'oscar', 0),
        { ...row(4, 'anna', 0), invited: true, can_log_in: false, link_expires_at: NEXT_WEEK },
      ])

      const without = "Can't log in without an email address"
      expect(line(wrapper, 'oscar').text()).toContain(without)
      for (const name of ['mette', 'anna']) {
        expect(line(wrapper, name).text()).not.toContain(without)
      }
      wrapper.unmount()
    })

    it("doesn't offer it for an address that isn't confirmed", async () => {
      const { wrapper, requests } = await setUp([{ ...confirmed, email_confirmed: false }, me])
      expect(line(wrapper, 'mette').text()).toContain('m@example.com (not confirmed)')

      await (await menuItem(wrapper, 'mette', 'Reset password…')).trigger('click')
      await flushPromises()
      expect(wrapper.get('dialog').text()).toContain("haven't confirmed their email address")
      await wrapper.get('dialog form').trigger('submit')
      await flushPromises()

      expect(requests.at(-1)!.body).toEqual({ log_out: false, send: false })
      wrapper.unmount()
    })

    it('gives the link after all when the mail fails', async () => {
      const { wrapper } = await setUp([confirmed, me], {
        mail_problem: "The mail server can't be reached.",
      })

      await (await menuItem(wrapper, 'mette', 'Reset password…')).trigger('click')
      await flushPromises()
      await wrapper.get('dialog form').trigger('submit')
      await flushPromises()

      expect(wrapper.get('dialog [role="alert"]').text()).toContain(
        "The mail server can't be reached.",
      )
      expect(wrapper.get('[data-testid="link"]').text()).toContain('/set-password#abc')
      wrapper.unmount()
    })
  })
})
