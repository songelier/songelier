// Deleting songs from the Collection, for everyone (Admins only, ticket 16):
// first a preview of whose Libraries and Playlists hold them, then the
// deletion itself, after which every list showing songs is loaded again.
import { api, ApiError } from '@/api'
import { useBrowseStores } from './browse'
import { usePlayerStore } from './player'
import { usePlaylistsStore } from './playlists'
import { everyTrackList } from './trackList'

/** A Member whose Library holds some of the songs. */
export interface Holder {
  username: string
  songs: number
  /** Their Playlists holding any of the songs. */
  playlists: number
}

export interface DeletionPreview {
  songs: number
  members: Holder[]
}

function message(error: unknown, fallback: string): string {
  if (!(error instanceof ApiError)) {
    return "Can't reach the server. Check that it's running, then try again."
  }
  return error.status < 500 ? error.message : fallback
}

export async function previewDeletion(
  ids: number[],
): Promise<{ preview: DeletionPreview; error: null } | { preview: null; error: string }> {
  try {
    const preview = await api<DeletionPreview>('/collection/delete/preview', {
      method: 'POST',
      body: { track_ids: ids },
    })
    return { preview, error: null }
  } catch (error) {
    return { preview: null, error: message(error, "Couldn't check where the songs are.") }
  }
}

/** Delete the songs; null when done, or why not. */
export async function deleteFromCollection(ids: number[]): Promise<string | null> {
  try {
    await api('/collection/delete', { method: 'POST', body: { track_ids: ids, confirm: true } })
  } catch (error) {
    return message(error, "Couldn't delete the songs.")
  }
  usePlayerStore().forget(ids.map(String))
  const playlists = usePlaylistsStore()
  await Promise.all([
    ...[...everyTrackList(), ...useBrowseStores()].filter((l) => l.loaded).map((l) => l.load()),
    playlists.load(),
    playlists.open ? playlists.openPlaylist(playlists.open.id) : null,
  ])
  return null
}
