// The pieces of the layout for phones.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { Music } from '@lucide/vue'

import ActionSheet from '../ActionSheet.vue'
import AlbumBlocks from '../AlbumBlocks.vue'
import MenuButton, { type MenuItem } from '../MenuButton.vue'
import MiniPlayer from '../MiniPlayer.vue'
import NowPlaying from '../NowPlaying.vue'
import SongList from '../SongList.vue'
import TabBar from '../TabBar.vue'
import { added } from '@/additions'
import { isPhone } from '@/phone'
import type { SongRow } from '@/music'
import router from '@/router'
import { apiError, stubServer } from '@/stores/__tests__/fakeServer'
import { usePlayerStore } from '@/stores/player'
import { useSessionStore } from '@/stores/session'

// jsdom has no modal dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

const song = (id: number, more: Partial<SongRow> = {}): SongRow => ({
  id: String(id),
  title: `Song ${id}`,
  artist: 'Dire Straits',
  album: 'Brothers in Arms',
  albumKey: 'brothers in arms\u001fdire straits',
  albumArtist: 'Dire Straits',
  trackNumber: id,
  seconds: 200,
  rating: 0,
  plays: 0,
  inLibrary: true,
  ...more,
})

beforeEach(() => {
  setActivePinia(createPinia())
  isPhone.value = true
})
afterEach(() => {
  isPhone.value = false
  vi.unstubAllGlobals()
})

function button(wrapper: ReturnType<typeof mount>, name: string) {
  const found = wrapper
    .findAll('button')
    .find((b) => b.attributes('aria-label') === name || b.text() === name)
  if (!found) throw new Error(`No button "${name}" among: ${wrapper.text()}`)
  return found
}

describe('ActionSheet', () => {
  it('opens a submenu in place, goes back, and closes when something is chosen', async () => {
    const add = vi.fn<() => void>()
    const items: MenuItem[] = [
      { label: 'Play next', action: () => {} },
      { label: 'Add to Playlist', items: [{ label: 'Sunday', action: add }] },
    ]
    const sheet = mount(ActionSheet, { props: { items, label: 'Song 1' } })
    expect(sheet.text()).toContain('Song 1')

    await button(sheet, 'Add to Playlist').trigger('click')
    expect(sheet.text()).not.toContain('Play next')
    await sheet.get('header button').trigger('click')
    expect(sheet.text()).toContain('Play next')
    await button(sheet, 'Add to Playlist').trigger('click')
    await button(sheet, 'Sunday').trigger('click')

    expect(add).toHaveBeenCalledOnce()
    expect(sheet.emitted('close')).toEqual([[true]])
  })

  it('stays open for choices with a check mark, and ignores what is unavailable', async () => {
    const choose = vi.fn<() => void>()
    const items: MenuItem[] = [
      { label: 'Name', checked: true, action: choose },
      { label: 'Remove', unavailable: 'Not now.', action: choose },
    ]
    const sheet = mount(ActionSheet, { props: { items, label: 'Sort' } })

    await button(sheet, 'Name').trigger('click')
    await sheet.findAll('li button')[1]!.trigger('click')

    expect(choose).toHaveBeenCalledOnce()
    expect(sheet.emitted('close')).toBeUndefined()
    await button(sheet, 'Done').trigger('click')
    expect(sheet.emitted('close')).toHaveLength(1)
  })

  it('is what a "⋯" opens on a phone only', async () => {
    const props = { label: 'More', items: [{ label: 'Rename…', action: () => {} }] }
    const onPhone = mount(MenuButton, { props })
    await onPhone.get('button').trigger('click')
    expect(onPhone.findComponent(ActionSheet).exists()).toBe(true)

    isPhone.value = false
    const onDesktop = mount(MenuButton, { props })
    await onDesktop.get('button').trigger('click')
    expect(onDesktop.findComponent(ActionSheet).exists()).toBe(false)
    expect(onDesktop.find('[role="menu"]').exists()).toBe(true)
  })
})

describe('SongList', () => {
  const menu: MenuItem[] = [{ label: 'Play next', action: () => {} }]

  it('plays with one tap', async () => {
    const list = mount(SongList, { props: { songs: [song(1), song(2)], menu } })

    await list.findAll('li')[1]!.get('button').trigger('click')

    expect(list.emitted('play')).toEqual([['2']])
    expect(list.emitted('select')).toBeUndefined()
  })

  it('opens the actions for the song they were opened on, and only that', async () => {
    const list = mount(SongList, { props: { songs: [song(1), song(2)], menu } })

    await button(list, 'Actions for Song 2').trigger('click')
    await flushPromises()

    expect(list.emitted('select')).toEqual([['2', { toggle: false, range: false }]])
    expect(list.getComponent(ActionSheet).props('label')).toBe('Song 2')
  })

  it('tells places in a Playlist apart when a song is in it twice', async () => {
    const songs = [song(1, { entryId: 'a' }), song(1, { entryId: 'b' })]
    const list = mount(SongList, { props: { songs, menu } })

    await list.findAll('li')[1]!.get('button').trigger('click')

    expect(list.emitted('play')).toEqual([['b']])
  })

  it('adds a song from the Collection that is not in my Library', async () => {
    const songs = [song(1), song(2, { inLibrary: false })]
    const list = mount(SongList, { props: { songs, menu, collection: true } })

    expect(list.findAll('[aria-label="In my Library"]')).toHaveLength(1)
    await button(list, 'Add Song 2 to my Library').trigger('click')

    expect(list.emitted('addToLibrary')).toEqual([['2']])
  })
})

describe('AlbumBlocks on a phone', () => {
  const show = (filter?: { album: string }) =>
    mount(AlbumBlocks, {
      props: { songs: [song(1), song(2)], scope: 'library', filter, songMenu: [] },
      global: { plugins: [router] },
    })

  it('shows several Albums as covers, each leading to its page', () => {
    const grid = show()

    expect(grid.findAll('a')).toHaveLength(1)
    expect(grid.get('a').attributes('href')).toContain('/albums/brothers%20in%20arms')
    expect(grid.text()).not.toContain('Song 1')
  })

  it("shows one Album's songs, and plays all of it", async () => {
    const page = show({ album: song(1).albumKey! })

    expect(page.findAllComponents(SongList)).toHaveLength(1)
    await button(page, 'Play Brothers in Arms').trigger('click')
    expect(page.emitted('playAlbum')).toEqual([[song(1).albumKey]])
  })
})

describe('TabBar', () => {
  it('keeps the rest under More: Members for Admins only', async () => {
    useSessionStore().member = null
    const labels = async (admin: boolean) => {
      const bar = mount(TabBar, {
        props: { memberName: 'anna', admin, inboxCount: 3 },
        global: { plugins: [router] },
      })
      await bar.get('button').trigger('click')
      return bar.findAll('dialog li').map((li) => li.text())
    }

    expect(await labels(true)).toEqual([
      'Import music (3 in your Inbox)',
      'Discover music',
      'Settings',
      'Members',
      'Migrate music',
      'Log out',
    ])
    expect(await labels(false)).not.toContain('Members')
  })

  it('has what the build adds, after Import and Discover', async () => {
    const action = vi.fn<() => void>()
    added.links.push({ label: 'Music credits', icon: Music, action })
    try {
      const bar = mount(TabBar, { props: { memberName: 'anna' }, global: { plugins: [router] } })
      await bar.get('button').trigger('click')
      const item = bar.findAll('dialog li')[2]!
      expect(item.text()).toBe('Music credits')

      await item.get('button').trigger('click')
      expect(action).toHaveBeenCalledOnce()
    } finally {
      added.links.length = 0
    }
  })
})

describe('NowPlaying', () => {
  async function open(refuse: boolean, row: Partial<SongRow> = {}) {
    stubServer((method) => {
      if (method === 'GET') return apiError(500, 'Not now.')
      return refuse ? apiError(500, 'No.') : Response.json({ rating: 4, mark: null })
    })
    const player = usePlayerStore()
    player.playList([song(1, { rating: 2, ...row }), song(2)], '1', 'My Library')
    const wrapper = mount(NowPlaying, { global: { plugins: [router] } })
    await flushPromises()
    return { wrapper, player }
  }
  const stars = (wrapper: ReturnType<typeof mount>) =>
    wrapper.get('[role="slider"]').attributes('aria-valuenow')

  it('rates the song that plays, and takes it back if that fails', async () => {
    for (const refuse of [false, true]) {
      const { wrapper } = await open(refuse)
      await wrapper.findAll('[role="slider"] svg')[3]!.trigger('click')
      await flushPromises()
      expect(stars(wrapper)).toBe(refuse ? '2' : '4')
      expect(wrapper.find('[role="alert"]').exists()).toBe(refuse)
    }
  })

  it("shows the placeholder, there and in the mini player, when the cover can't be loaded", async () => {
    const { wrapper, player } = await open(false, { hasArtwork: true })
    const mini = mount(MiniPlayer)
    expect(mini.find('img').exists()).toBe(true)

    await wrapper.get('img').trigger('error')

    expect(wrapper.find('img').exists()).toBe(false)
    expect(mini.find('img').exists()).toBe(false)
    expect(player.nowPlaying?.artworkUrl).toBeUndefined()
  })

  it('has no rating for a song that is not in my Library', async () => {
    const { wrapper } = await open(false, { inLibrary: false })

    expect(wrapper.find('[role="slider"]').exists()).toBe(false)
  })

  it('plays a song from Up Next with one tap', async () => {
    const { wrapper, player } = await open(false)

    await button(wrapper, 'Up Next').trigger('click')
    await wrapper.get('#up-next li[data-key]').trigger('click')

    expect(player.current?.id).toBe('2')
  })
})
