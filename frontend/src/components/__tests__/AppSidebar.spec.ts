import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import { Music } from '@lucide/vue'

import AppSidebar from '../AppSidebar.vue'
import { added } from '@/additions'
import { useSessionStore } from '@/stores/session'

const page = { template: '<div />' }

function setUp(playlists: { id: number; name: string }[] = []) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'library', component: page, meta: { scope: 'library', view: 'songs' } },
      {
        path: '/albums',
        name: 'library-albums',
        component: page,
        meta: { scope: 'library', view: 'albums' },
      },
      {
        path: '/collection',
        name: 'collection',
        component: page,
        meta: { scope: 'collection', view: 'songs' },
      },
      {
        path: '/collection/albums',
        name: 'collection-albums',
        component: page,
        meta: { scope: 'collection', view: 'albums' },
      },
      { path: '/playlists/:id', name: 'playlist', component: page },
      { path: '/import', name: 'import', component: page },
      { path: '/discover', name: 'discover', component: page },
    ],
  })
  const wrapper = mount(AppSidebar, {
    props: { playlists },
    global: { plugins: [router] },
    attachTo: document.body,
  })
  const link = (name: string) =>
    wrapper
      .findAll('a')
      .find((a) => a.text().startsWith(name))!
      .attributes('href')
  return { router, link, wrapper }
}

describe('AppSidebar', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('has what the build adds, under Music', async () => {
    const action = vi.fn<() => void>()
    added.links.push({ label: 'Music credits', icon: Music, action })
    try {
      const { wrapper } = setUp()
      const button = wrapper.get('nav[aria-label="Music"] li:last-child button')
      expect(button.text()).toBe('Music credits')

      await button.trigger('click')
      expect(action).toHaveBeenCalledOnce()
    } finally {
      added.links.length = 0
    }
  })

  it('keeps the view and search when switching between My Library and the Collection', async () => {
    const { router, link } = setUp()

    await router.push('/albums?q=pet')
    await flushPromises()

    expect(link('Collection')).toBe('/collection/albums?q=pet')
    expect(link('My Library')).toBe('/albums?q=pet')
  })

  it('remembers them while another page is open, such as a Playlist', async () => {
    const { router, link } = setUp()
    await router.push('/collection/albums?q=klf')
    await flushPromises()

    await router.push('/playlists/2')
    await flushPromises()

    expect(link('My Library')).toBe('/albums?q=klf')
    expect(link('Collection')).toBe('/collection/albums?q=klf')
  })

  it('starts from the view the Member saved, and saves the one chosen', async () => {
    useSessionStore().member = {
      username: 'miles',
      admin: true,
      color: 'cobalt',
      theme: 'system',
      email: null,
      email_confirmed: false,
      preferences: { view: 'albums' },
    }
    const { router, link } = setUp()
    await router.push('/import')
    await flushPromises()

    expect(link('My Library')).toBe('/albums')

    await router.push('/collection')
    await flushPromises()
    expect(useSessionStore().member!.preferences).toEqual({})
  })

  it('leads to the saved view also when it is set up before the Member is known', async () => {
    const { router, link } = setUp()
    await router.push('/import') // reloaded on a page that isn't a list
    useSessionStore().member = {
      username: 'miles',
      admin: true,
      color: 'cobalt',
      theme: 'system',
      email: null,
      email_confirmed: false,
      preferences: { view: 'albums' },
    }
    await flushPromises()

    expect(link('My Library')).toBe('/albums')
    expect(link('Collection')).toBe('/collection/albums')
  })

  it("offers each Playlist's menu, which goes to the Playlist to rename or delete it", async () => {
    const { router, wrapper } = setUp([{ id: 4, name: 'Mix' }])
    await router.push('/')

    await wrapper.get('button[aria-label="More for Mix"]').trigger('click')
    const items = wrapper.findAll('[role="menuitem"]')
    expect(items.map((i) => i.text())).toEqual(['Rename…', 'Delete Playlist…'])
    await items[1]!.trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.fullPath).toBe('/playlists/4?delete')
  })

  it('renames a Playlist in place, without leaving the page', async () => {
    const { router, wrapper } = setUp([{ id: 4, name: 'Mix' }])
    await router.push('/')

    await wrapper.get('button[aria-label="More for Mix"]').trigger('click')
    await wrapper.findAll('[role="menuitem"]')[0]!.trigger('click')
    await flushPromises()
    const field = wrapper.get('input[aria-label="Playlist name"]')
    expect((field.element as HTMLInputElement).value).toBe('Mix')
    expect(document.activeElement).toBe(field.element)
    await field.setValue('Road trip')
    await field.trigger('keydown', { key: 'Enter' })

    expect(wrapper.emitted('rename')).toEqual([[4, 'Road trip']])
    expect(wrapper.find('input[aria-label="Playlist name"]').exists()).toBe(false)
    expect(router.currentRoute.value.fullPath).toBe('/')
  })
})
