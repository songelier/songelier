import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { stubServer } from '@/stores/__tests__/fakeServer'
import { useFeaturesStore } from '@/stores/features'
import { useSessionStore } from '@/stores/session'
import PhoneApps from '../PhoneApps.vue'

// jsdom has no modal dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

const iPad = {
  id: 1,
  name: "Maud's iPad",
  created_at: '2026-12-01T10:00:00',
  last_used_at: null,
  works: true,
}

function button(wrapper: ReturnType<typeof mount>, text: string) {
  const found = wrapper.findAll('button').find((b) => b.text() === text)
  if (!found) throw new Error(`No button "${text}"`)
  return found
}

describe('PhoneApps', () => {
  let requests: { method: string; url: string }[]

  beforeEach(() => {
    setActivePinia(createPinia())
    requests = []
    stubServer((method, url, body) => {
      requests.push({ method, url })
      if (method === 'POST') {
        const name = (body as { name: string }).name
        return Response.json(
          {
            id: 2,
            name,
            created_at: '2026-12-12T10:00:00',
            last_used_at: null,
            works: true,
            key: 'SECRET',
          },
          { status: 201 },
        )
      }
      if (method === 'DELETE') return new Response(null, { status: 204 })
      return Response.json([iPad])
    })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('shows what to log in with, and the keys with when they were last used', async () => {
    useSessionStore().member = {
      username: 'maud',
      admin: false,
      color: 'cobalt',
      theme: 'system',
      preferences: {},
      email: null,
      email_confirmed: false,
    }
    const wrapper = mount(PhoneApps, { attachTo: document.body })
    await flushPromises()

    expect(wrapper.get('[data-testid=address]').text()).toBe(window.location.origin)
    expect(wrapper.get('[data-testid=username]').text()).toBe('maud')
    expect(wrapper.text()).toContain('an API key as the password')
    expect(wrapper.get('li').text()).toContain("Maud's iPad")
    expect(wrapper.get('li').text()).toContain('Last used: Never')
    wrapper.unmount()
  })

  it('shows a new key once, until the Member is done with it', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(async () => {})
    Object.assign(navigator, { clipboard: { writeText } })
    const wrapper = mount(PhoneApps, { attachTo: document.body })
    await flushPromises()

    await wrapper.get('input').setValue("Miles's iPhone")
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[data-testid=new-key]').text()).toBe('SECRET')
    expect(wrapper.text()).toContain('the only time the key is shown')
    expect(wrapper.findAll('li').map((li) => li.find('.font-bold').text())).toEqual([
      "Miles's iPhone",
      "Maud's iPad",
    ])
    await button(wrapper, 'Copy key').trigger('click')
    await flushPromises()
    expect(writeText).toHaveBeenCalledWith('SECRET')
    expect(button(wrapper, 'Copied').exists()).toBe(true)
    await button(wrapper, 'Done').trigger('click')
    expect(wrapper.find('[data-testid=new-key]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('revokes a key only once confirmed', async () => {
    const wrapper = mount(PhoneApps, { attachTo: document.body })
    await flushPromises()

    await button(wrapper, 'Revoke…').trigger('click')
    expect(document.body.textContent).toContain("Revoke Maud's iPad?")
    expect(requests.some((r) => r.method === 'DELETE')).toBe(false)
    const confirm = [...document.body.querySelectorAll('button')].find(
      (b) => b.textContent?.trim() === 'Revoke key',
    )!
    confirm.click()
    await flushPromises()

    expect(requests).toContainEqual({ method: 'DELETE', url: '/api/me/api-keys/1' })
    expect(wrapper.find('li').exists()).toBe(false)
    wrapper.unmount()
  })

  it('makes no more keys at the cap, and has room again after a revoke', async () => {
    useFeaturesStore().maxApiKeys = 1
    const wrapper = mount(PhoneApps, { attachTo: document.body })
    await flushPromises()

    expect(wrapper.get('[data-testid="full"]').text()).toBe(
      'You have 1 key, the most allowed. Revoke one you no longer use before making another.',
    )
    expect(wrapper.get('input').attributes('disabled')).toBeDefined()
    expect(button(wrapper, 'Create key').attributes('disabled')).toBeDefined()

    await button(wrapper, 'Revoke…').trigger('click')
    await button(wrapper, 'Revoke key').trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-testid="full"]').exists()).toBe(false)
    expect(wrapper.get('input').attributes('disabled')).toBeUndefined()
    wrapper.unmount()
  })

  it('says how many keys there are when there are more than allowed', async () => {
    useFeaturesStore().maxApiKeys = 1
    stubServer(() => Response.json([iPad, { ...iPad, id: 2, name: 'Car' }]))
    const wrapper = mount(PhoneApps, { attachTo: document.body })
    await flushPromises()

    expect(wrapper.get('[data-testid="full"]').text()).toBe(
      'You have 2 keys, and 1 is the most allowed. Revoke one you no longer use before making another.',
    )
    wrapper.unmount()
  })

  it('says when a key no longer works, and when phone apps are off', async () => {
    stubServer(() => Response.json([{ ...iPad, works: false }]))
    const wrapper = mount(PhoneApps, { attachTo: document.body })
    await flushPromises()
    expect(wrapper.get('li').text()).toContain('No longer works. Make a new key for this phone.')

    useFeaturesStore().phoneApps = false
    await flushPromises()

    expect(wrapper.text()).toContain('Phone apps are turned off on this Songelier.')
    expect(wrapper.find('form').exists()).toBe(false)
    expect(wrapper.get('li').text()).not.toContain('Make a new key')
    expect(button(wrapper, 'Revoke…').exists()).toBe(true)
    wrapper.unmount()
  })
})
