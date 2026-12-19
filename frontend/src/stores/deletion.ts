// Deleting songs from the Collection, for everyone (Admins only):
// first a preview of whose Libraries and Playlists hold them, then the
// deletion itself, after which every list showing songs is loaded again.
import { api, ApiError } from '@/api'
import { songCount } from '@/music'
import { MOST_AT_ONCE } from '@/parts'
import { songsDeleted } from './songChanges'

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
  // The preview counts each Member's Playlists, which can't be added up from
  // parts, so this is the one change that isn't sent in parts.
  if (ids.length > MOST_AT_ONCE) {
    return {
      preview: null,
      error: `Delete at most ${songCount(MOST_AT_ONCE)} at a time.`,
    }
  }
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
  await songsDeleted(ids)
  return null
}
