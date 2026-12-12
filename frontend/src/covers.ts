// Covers found online for an Album, through the server (ticket 26, ADR-0006).
import { api, ApiError } from '@/api'
import { UNREACHABLE } from '@/stores/trackList'

export interface FoundCover {
  id: string
  width: number
  height: number
}

/** The picture of a cover found, at the size it would be saved. */
export function foundCoverUrl(id: string): string {
  return `/api/covers/${id}`
}

/** Search by album artist (or artist) and album; no artist for a Compilation.
 * Returns the covers found, largest first, or what went wrong. */
export async function findCovers(
  artist: string,
  album: string,
): Promise<{ covers: FoundCover[] } | { error: string }> {
  try {
    const body = { artist: artist.trim() || null, album: album.trim() }
    return await api<{ covers: FoundCover[] }>('/covers/search', { method: 'POST', body })
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : UNREACHABLE }
  }
}

/** A cover found, as a file to save like an uploaded picture. */
export async function foundCoverFile(id: string): Promise<File | null> {
  try {
    const response = await fetch(foundCoverUrl(id))
    if (!response.ok) return null
    const type = response.headers.get('Content-Type')?.split(';')[0] ?? 'image/jpeg'
    const name = type === 'image/png' ? 'cover.png' : 'cover.jpg'
    return new File([await response.blob()], name, { type })
  } catch {
    return null
  }
}
