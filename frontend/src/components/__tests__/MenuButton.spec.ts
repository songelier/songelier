import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

import MenuButton, { type MenuItem } from '../MenuButton.vue'

function setUp() {
  const added = vi.fn<(name: string | null) => void>()
  const items: MenuItem[] = [
    { label: 'Play next', action: vi.fn<() => void>() },
    {
      label: 'Add to Playlist',
      divider: true,
      items: [
        { label: 'Sunday morning', action: () => added('Sunday morning') },
        { label: 'New Playlist from Selection', divider: true, action: () => added(null) },
      ],
    },
  ]
  const wrapper = mount(MenuButton, { props: { label: 'Actions', items }, attachTo: document.body })
  return { wrapper, added }
}

const items = (wrapper: ReturnType<typeof setUp>['wrapper']) =>
  wrapper.findAll('[role="menuitem"]').map((i) => i.text())

describe('MenuButton', () => {
  it('shows groups apart, and a submenu beside its item', async () => {
    const { wrapper, added } = setUp()
    await wrapper.get('button[aria-haspopup="menu"]').trigger('click')

    expect(wrapper.findAll('[role="separator"], hr')).toHaveLength(1)
    const playlist = wrapper.findAll('[role="menuitem"]')[1]!
    expect(playlist.attributes('aria-expanded')).toBe('false')

    await playlist.trigger('mouseenter')
    expect(items(wrapper)).toEqual([
      'Play next',
      'Add to Playlist ›',
      'Sunday morning',
      'New Playlist from Selection',
    ])

    await wrapper.findAll('[role="menuitem"]')[2]!.trigger('click')
    expect(added).toHaveBeenCalledWith('Sunday morning')
    expect(wrapper.find('[role="menu"]').exists()).toBe(false)
    wrapper.unmount()
  })

  it('opens and closes the submenu with the arrow keys', async () => {
    const { wrapper } = setUp()
    await wrapper.get('button[aria-haspopup="menu"]').trigger('click')
    const playlist = wrapper.findAll('[role="menuitem"]')[1]!
    ;(playlist.element as HTMLElement).focus()

    await playlist.trigger('keydown', { key: 'ArrowRight' })
    await wrapper.vm.$nextTick()
    expect(document.activeElement?.textContent?.trim()).toBe('Sunday morning')

    await wrapper.findAll('[role="menuitem"]')[2]!.trigger('keydown', { key: 'ArrowLeft' })
    expect(items(wrapper)).toEqual(['Play next', 'Add to Playlist ›'])
    expect(document.activeElement).toBe(playlist.element)
    wrapper.unmount()
  })
})
