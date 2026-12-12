// The menu of actions on the selected songs, the same in every song list:
// a row's "⋯", right-clicking a row, and the bar's Actions button.
// Each page passes what its songs can do; actions that don't apply to these
// songs are left out.
import { useRouter } from 'vue-router'

import type { MenuItem } from '@/components/MenuButton.vue'
import type { SongRow } from '@/music'
import { isPhone } from '@/phone'
import { NEW_PLAYLIST, usePlaylistsStore } from '@/stores/playlists'

export interface SongActions {
  playNext: () => void
  addToUpNext: () => void
  /** My Playlists, to add the songs to; null makes a new one of them. */
  playlists: { id: number; name: string }[]
  addToPlaylist: (id: number | null) => void
  /** Offered when some of the songs aren't in my Library. */
  addToLibrary?: () => void
  /** Offered when some of the songs are in my Library. */
  removeFromLibrary?: () => void
  /** Offered for one song. */
  showAlbum?: () => void
  showArtist?: () => void
  /** A Playlist's own order: the keyboard way to reorder. */
  moveUp?: () => void
  moveDown?: () => void
  edit?: () => void
  removeFromPlaylist?: () => void
  /** Admins in the Collection. */
  delete?: () => void
}

/** Menu items in groups, leaving out those that don't apply (false or
 * undefined) and empty groups, with a divider before each later group. */
export function grouped(groups: (MenuItem | false | undefined)[][]): MenuItem[] {
  return groups
    .map((group) => group.filter((item): item is MenuItem => !!item))
    .filter((group) => group.length)
    .flatMap((group, n) => group.map((item, i) => (n && !i ? { ...item, divider: true } : item)))
}

export function songActions(rows: SongRow[], a: SongActions): MenuItem[] {
  const one = rows.length === 1
  const groups: (MenuItem | false | undefined)[][] = [
    [
      { label: 'Play next', action: a.playNext },
      { label: 'Add to Up Next', action: a.addToUpNext },
    ],
    [
      {
        label: 'Add to Playlist',
        items: [
          ...a.playlists.map((p) => ({ label: p.name, action: () => a.addToPlaylist(p.id) })),
          {
            label: isPhone.value ? 'New Playlist with this song' : 'New Playlist from Selection',
            divider: a.playlists.length > 0,
            action: () => a.addToPlaylist(null),
          },
        ],
      },
      a.addToLibrary &&
        rows.some((r) => !r.inLibrary) && { label: 'Add to my Library', action: a.addToLibrary },
      a.removeFromLibrary &&
        rows.some((r) => r.inLibrary) && {
          label: 'Remove from my Library',
          danger: true,
          action: a.removeFromLibrary,
        },
    ],
    [
      one && a.showAlbum && { label: 'Show Album', action: a.showAlbum },
      one && a.showArtist && { label: 'Show Artist', action: a.showArtist },
    ],
    [
      a.moveUp && { label: 'Move up', action: a.moveUp },
      a.moveDown && { label: 'Move down', action: a.moveDown },
    ],
    [
      a.edit && { label: 'Edit…', action: a.edit },
      a.removeFromPlaylist && {
        label: 'Remove from Playlist',
        danger: true,
        action: a.removeFromPlaylist,
      },
      a.delete && { label: 'Delete from the Collection…', danger: true, action: a.delete },
    ],
  ]
  return grouped(groups)
}

/** Adding songs to a Playlist, or making a new one of them, which opens to
 * be named. Resolves to null, or why it didn't work. */
export function useAddToPlaylist() {
  const playlists = usePlaylistsStore()
  const router = useRouter()
  return async (id: number | null, trackIds: number[]): Promise<string | null> => {
    if (id === null) {
      const made = await playlists.create(NEW_PLAYLIST, trackIds)
      if (made) router.push({ name: 'playlist', params: { id: made.id }, query: { rename: null } })
    } else {
      await playlists.addSongs(id, trackIds)
    }
    return playlists.error
  }
}
