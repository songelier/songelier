import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { apiError, stubServer } from '@/stores/__tests__/fakeServer'
import type { Login } from '@/stores/logins'
import LoggedInDevices from '../LoggedInDevices.vue'

const login = (id: string, device: string, here = false): Login => ({
  id,
  device,
  here,
  last_used_at: new Date().toISOString().replace('Z', ''),
})

describe('LoggedInDevices', () => {
  let logins: Login[]
  let refuse: number | null
  beforeEach(() => {
    setActivePinia(createPinia())
    refuse = null
    logins = [
      login('a', 'Safari on Mac', true),
      login('b', 'Safari on iPhone'),
      login('c', 'Chrome on Windows'),
    ]
    stubServer((method, url) => {
      if (method === 'GET') return Response.json(logins)
      if (refuse) return apiError(refuse, 'No.')
      logins = logins.filter((l) => (method === 'POST' ? l.here : !url.endsWith(`/${l.id}`)))
      return new Response(null, { status: 204 })
    })
  })
  afterEach(() => vi.unstubAllGlobals())

  async function open() {
    const wrapper = mount(LoggedInDevices)
    await flushPromises()
    const press = async (text: string) => {
      await wrapper
        .findAll('button')
        .find((b) => (b.attributes('aria-label') ?? b.text()) === text)!
        .trigger('click')
      await flushPromises()
    }
    const devices = () => wrapper.findAll('li').map((li) => li.get('.font-bold').text())
    return { wrapper, press, devices }
  }

  it('lists the devices, and offers to log out the others', async () => {
    const { wrapper, press, devices } = await open()
    expect(wrapper.findAll('li')[0]!.text()).toContain('This device')
    expect(wrapper.findAll('li')[0]!.find('button').exists()).toBe(false)
    expect(wrapper.findAll('li')[1]!.text()).toContain('Last used: Today')

    await press('Log out Safari on iPhone')

    expect(devices()).toEqual(['Safari on Mac', 'Chrome on Windows'])
    expect(wrapper.get('[role="status"]').text()).toBe('Safari on iPhone is logged out.')
  })

  it('logs out all others at once', async () => {
    const { wrapper, press, devices } = await open()

    await press('Log out all other devices')

    expect(devices()).toEqual(['Safari on Mac'])
    expect(wrapper.get('[role="status"]').text()).toBe('You are only logged in here now.')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('says when it failed, and not when the device was logged out already', async () => {
    const { wrapper, press } = await open()
    refuse = 500
    await press('Log out Safari on iPhone')
    expect(wrapper.get('[role="alert"]').text()).toBe("Couldn't log that device out.")

    refuse = 404
    await press('Log out Safari on iPhone')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(wrapper.find('[role="status"]').exists()).toBe(true)
  })
})
