import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { InboxAlbum } from '@/stores/inbox'
import InboxAlbums from '../InboxAlbums.vue'

describe('InboxAlbums', () => {
  function text(album: Partial<InboxAlbum>): string {
    const night: InboxAlbum = {
      album: 'Night',
      artist: 'The Owls',
      compilation: false,
      held_back: false,
      for_member: null,
      warnings: [],
      tracks: [],
    }
    return mount(InboxAlbums, {
      props: { albums: [{ ...night, ...album }], selectedIds: new Set<string>() },
    }).text()
  }

  it('says whose Library an Album goes into that a Migration held back', () => {
    expect(text({ held_back: true, for_member: 'mette' })).toContain(
      'Held back by a Migration. It goes into the Library of mette.',
    )
    expect(text({ held_back: true })).toContain("It goes into nobody's Library.")
    expect(text({})).not.toContain('Migration')
  })
})
