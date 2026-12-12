import { describe, expect, it, vi } from 'vitest'

import type { MenuItem } from '@/components/MenuButton.vue'
import type { SongRow } from '@/music'
import { songActions, type SongActions } from '@/songActions'

function song(id: number, inLibrary: boolean): SongRow {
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
    inLibrary,
  }
}

function base(): SongActions {
  return {
    playNext: vi.fn<() => void>(),
    addToUpNext: vi.fn<() => void>(),
    playlists: [{ id: 7, name: 'Sunday morning' }],
    addToPlaylist: vi.fn<(id: number | null) => void>(),
  }
}

/** The menu as text: "—" before a new group, submenus in brackets. */
function shown(items: MenuItem[]): string[] {
  return items.map(
    (i) => `${i.divider ? '— ' : ''}${i.label}${i.items ? ` [${shown(i.items).join(', ')}]` : ''}`,
  )
}

describe('songActions', () => {
  it('offers everything that applies to one Collection song, in groups', () => {
    const actions = {
      ...base(),
      addToLibrary: vi.fn<() => void>(),
      removeFromLibrary: vi.fn<() => void>(),
    }

    const menu = songActions([song(1, false)], {
      ...actions,
      showAlbum: vi.fn<() => void>(),
      showArtist: vi.fn<() => void>(),
      edit: vi.fn<() => void>(),
      delete: vi.fn<() => void>(),
    })

    expect(shown(menu)).toEqual([
      'Play next',
      'Add to Up Next',
      '— Add to Playlist [Sunday morning, — New Playlist from Selection]',
      'Add to my Library',
      '— Show Album',
      'Show Artist',
      '— Edit…',
      'Delete from the Collection…',
    ])
  })

  it('leaves out what no selected song needs, and showing one song for several', () => {
    const menu = songActions([song(1, true), song(2, true)], {
      ...base(),
      addToLibrary: vi.fn<() => void>(),
      removeFromLibrary: vi.fn<() => void>(),
      showAlbum: vi.fn<() => void>(),
    })

    expect(shown(menu)).toEqual([
      'Play next',
      'Add to Up Next',
      '— Add to Playlist [Sunday morning, — New Playlist from Selection]',
      'Remove from my Library',
    ])
  })

  it('adds the songs to the Playlist chosen, or a new one', () => {
    const actions = base()
    const playlist = songActions([song(1, true)], actions)[2]!

    playlist.items![0]!.action!()
    playlist.items![1]!.action!()

    expect(actions.addToPlaylist).toHaveBeenNthCalledWith(1, 7)
    expect(actions.addToPlaylist).toHaveBeenNthCalledWith(2, null)
  })

  it("offers moving songs in a Playlist's own order, in a group of their own", () => {
    const menu = songActions([song(1, true)], {
      ...base(),
      moveDown: vi.fn<() => void>(),
      removeFromPlaylist: vi.fn<() => void>(),
    })

    expect(shown(menu).slice(-2)).toEqual(['— Move down', '— Remove from Playlist'])
  })
})
