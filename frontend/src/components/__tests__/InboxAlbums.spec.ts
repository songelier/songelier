import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { useFeaturesStore } from '@/stores/features'
import type { InboxAlbum } from '@/stores/inbox'
import InboxAlbums from '../InboxAlbums.vue'

const night: InboxAlbum = {
  album: 'Night',
  artist: 'The Owls',
  compilation: false,
  held_back: false,
  for_member: null,
  warnings: [],
  tracks: [],
}

describe('InboxAlbums', () => {
  beforeEach(() => setActivePinia(createPinia()))

  function text(album: Partial<InboxAlbum>): string {
    return mount(InboxAlbums, {
      props: { albums: [{ ...night, ...album }], selectedIds: new Set<string>() },
    }).text()
  }

  it('offers to find a cover for an Album without one, where the server can', async () => {
    const find = () =>
      mount(InboxAlbums, {
        props: {
          albums: [{ ...night, warnings: ['No artwork'] }],
          selectedIds: new Set<string>(),
        },
      })
        .findAll('button')
        .find((b) => b.text() === 'Find cover…')

    expect(find()).toBeDefined()
    useFeaturesStore().coverSearch = false
    expect(find()).toBeUndefined()
  })

  it('says whose Library an Album goes into that a Migration held back', () => {
    expect(text({ held_back: true, for_member: 'maud' })).toContain(
      'Held back by a Migration. It goes into the Library of maud.',
    )
    expect(text({ held_back: true })).toContain("It goes into nobody's Library.")
    expect(text({})).not.toContain('Migration')
  })

  it('plays, adds, edits and discards an Album with its round buttons, and edits from its cover', async () => {
    const track = { id: 7, title: 'Ride', seconds: 180, source_name: 'ride.mp3', warnings: [] }
    const albums = [{ ...night, tracks: [track as never] }]
    const wrapper = mount(InboxAlbums, { props: { albums, selectedIds: new Set<string>() } })
    const press = (label: string) => wrapper.get(`button[aria-label="${label}"]`).trigger('click')

    await press('Play Night')
    await press('Add Night to the Collection')
    await press('Edit Night')
    await wrapper.get('article .cursor-pointer').trigger('click')
    expect(wrapper.emitted()).toMatchObject({
      play: [[[7], 'Night']],
      add: [[[7]]],
      edit: [[[7]], [[7]]],
    })

    await press('Discard Night')
    expect(wrapper.get('[role="group"]').text()).toContain('Discard 1 song')
    expect(wrapper.emitted('discard')).toBeUndefined()

    // On its way to the Collection: it plays, and nothing else.
    await wrapper.setProps({ adding: new Set([7]) })
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Cancel')!
      .trigger('click')
    expect(wrapper.find('[aria-label="Adding Night to the Collection"]').exists()).toBe(true)
    expect(wrapper.find('button[aria-label="Edit Night"]').exists()).toBe(false)
    await wrapper.get('article .group').trigger('click')
    expect(wrapper.emitted('edit')).toHaveLength(2)
  })
})
