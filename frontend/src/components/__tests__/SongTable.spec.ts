import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

import SongTable from '../SongTable.vue'
import type { SongRow } from '@/music'

function song(id: number): SongRow {
  return {
    id: String(id),
    title: `Song ${id}`,
    artist: 'Dire Straits',
    album: 'Brothers in Arms',
    albumKey: 'brothers in arms\u001fdire straits',
    albumArtist: 'Dire Straits',
    seconds: 200,
    rating: 0,
    plays: 0,
    inLibrary: true,
  }
}

function setUp(selected: string[] = []) {
  const playNext = vi.fn<() => void>()
  const wrapper = mount(SongTable, {
    props: {
      songs: [song(1), song(2)],
      selectedIds: new Set(selected),
      menu: [{ label: 'Play next', action: playNext }],
    },
    attachTo: document.body,
  })
  return { wrapper, playNext }
}

const menuItems = () =>
  [...document.querySelectorAll('[role="menuitem"]')].map((i) => i.textContent?.trim())

describe('SongTable row menu', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it("selects a row that isn't selected, then opens its menu from the ⋯", async () => {
    const { wrapper, playNext } = setUp(['1'])

    await wrapper.get('button[aria-label="Actions for Song 2"]').trigger('click')

    expect(wrapper.emitted('select')).toEqual([['2', { toggle: false, range: false }]])
    expect(menuItems()).toEqual(['Play next'])
    expect(wrapper.get('button[aria-label="Actions for Song 2"]').attributes('aria-expanded')).toBe(
      'true',
    )
    ;(document.querySelector('[role="menuitem"]') as HTMLElement).click()
    expect(playNext).toHaveBeenCalled()
  })

  it('keeps the selection when the row is part of it, and opens on right-click', async () => {
    const { wrapper } = setUp(['1', '2'])

    await wrapper.findAll('tbody tr')[1]!.trigger('contextmenu', { clientX: 300, clientY: 200 })

    expect(wrapper.emitted('select')).toBeUndefined()
    expect(menuItems()).toEqual(['Play next'])
  })

  it('opens with Shift+F10 or the menu key on a ⋯', async () => {
    const { wrapper } = setUp()

    await wrapper.get('button[aria-label="Actions for Song 1"]').trigger('keydown', {
      key: 'F10',
      shiftKey: true,
    })

    expect(menuItems()).toEqual(['Play next'])
    expect(document.activeElement?.getAttribute('role')).toBe('menuitem')
  })

  it('has no ⋯ without a menu', () => {
    const wrapper = mount(SongTable, { props: { songs: [song(1)] } })

    expect(wrapper.find('.row-menu').exists()).toBe(false)
  })
})

describe('SongTable columns', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  function table(columns?: import('@/columns').ColumnKey[]) {
    return mount(SongTable, {
      props: { songs: [song(1)], columns, chooseColumns: true },
      attachTo: document.body,
    })
  }

  const headers = (wrapper: ReturnType<typeof table>) =>
    wrapper
      .findAll('thead th')
      .map((th) => th.text().trim())
      .filter(Boolean)

  it('shows the columns chosen, in their order', () => {
    const wrapper = table(['title', 'track_number', 'disc_number', 'artist'])

    expect(headers(wrapper)).toEqual(['Name', 'Track', 'Disc', 'Artist'])
  })

  it('lists every column but Name with a check mark, and toggles one', async () => {
    const wrapper = table(['title', 'seconds', 'artist'])

    await wrapper.get('button[aria-label="Choose columns"]').trigger('click')
    const items = [...document.querySelectorAll('[role="menuitemcheckbox"]')]
    expect(items.map((i) => i.textContent?.trim())).toEqual([
      'Track',
      'Disc',
      'Time',
      'Artist',
      'Album',
      'Rating',
      'Plays',
      'Imported by',
      'Date Imported',
    ])
    expect(items.filter((i) => i.getAttribute('aria-checked') === 'true')).toHaveLength(2)

    ;(items[0] as HTMLElement).click()
    expect(wrapper.emitted('columns')).toEqual([[['title', 'track_number', 'seconds', 'artist']]])
    expect(document.querySelector('[role="menu"]')).not.toBeNull() // stays open
  })

  it('opens the same menu on right-clicking a header, with Reset columns', async () => {
    const wrapper = table()

    await wrapper.get('thead').trigger('contextmenu', { clientX: 200, clientY: 40 })
    const reset = [...document.querySelectorAll('[role="menuitem"]')].find(
      (i) => i.textContent?.trim() === 'Reset columns',
    ) as HTMLElement
    reset.click()

    expect(wrapper.emitted('columns')).toEqual([[null]])
  })
})
