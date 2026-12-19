// Changes to songs. The same song is in several places at once: the song
// lists, the open Playlist and the player. Whatever changes one goes through
// here, which tells them all, so no place is forgotten. Each store knows how
// to show a change. Actions return an error, or null.
import { api, ApiError } from '@/api'
import { coverVersion, type SongRow } from '@/music'
import { inParts } from '@/parts'
import { useBrowseStores, useLibraryArtistsStore } from './browse'
import { usePlayerStore } from './player'
import { usePlaylistsStore } from './playlists'
import {
  everyTrackList,
  filterParams,
  type OwnData,
  type SongFilter,
  UNREACHABLE,
} from './trackList'

/** Everything known here of songs, in all of the places. */
function everyCopy(): SongRow[][] {
  return [
    [...usePlayerStore().songs.values()],
    usePlaylistsStore().open?.rows ?? [],
    ...everyTrackList().map((list) => list.rows),
  ]
}

// --- My Library ---------------------------------------------------------------

export async function addToLibrary(ids: number[]): Promise<string | null> {
  const added: number[] = []
  try {
    for (const part of inParts(ids)) {
      await api('/library/add', { method: 'POST', body: { track_ids: part } })
      added.push(...part)
    }
  } catch {
    return UNREACHABLE
  } finally {
    if (added.length) addedToLibrary(added)
  }
  return null
}

export async function removeFromLibrary(ids: number[]): Promise<string | null> {
  const removed: number[] = []
  try {
    for (const part of inParts(ids)) {
      await api('/library/remove', { method: 'POST', body: { track_ids: part } })
      removed.push(...part)
    }
  } catch {
    return UNREACHABLE
  } finally {
    if (removed.length) showRemoved(removed)
  }
  return null
}

function showRemoved(ids: number[]): void {
  for (const list of everyTrackList()) list.noteRemoved(ids)
  void useLibraryArtistsStore().reload()
  usePlayerStore().noteRemoved(ids)
  // The server took them out of my Playlists too.
  void usePlaylistsStore().reload()
}

/** Add every song of an Album or artist to my Library. */
export async function addAllToLibrary(songs: SongFilter): Promise<string | null> {
  const ids = await idsOf('collection', songs)
  return ids ? addToLibrary(ids) : UNREACHABLE
}

/** Remove every song of an Album or artist from my Library. */
export async function removeAllFromLibrary(songs: SongFilter): Promise<string | null> {
  const ids = await idsOf('library', songs)
  return ids ? removeFromLibrary(ids) : UNREACHABLE
}

async function idsOf(scope: 'library' | 'collection', songs: SongFilter): Promise<number[] | null> {
  try {
    return (await api<{ ids: number[] }>(`/${scope}/ids?${filterParams(songs)}`)).ids
  } catch {
    return null
  }
}

/** Songs are in my Library now, also by way of a Playlist. Those known to be
 * there already change nothing. */
export function addedToLibrary(ids: number[]): void {
  const there = new Set(
    everyCopy().flatMap((rows) => rows.filter((row) => row.inLibrary).map((row) => row.id)),
  )
  const added = ids.filter((id) => !there.has(String(id)))
  if (!added.length) return
  for (const list of everyTrackList()) list.noteAdded(added)
  void useLibraryArtistsStore().reload()
  usePlayerStore().noteAdded(added)
}

// --- A Member's own data --------------------------------------------------------

/** Show a rating, mark or play count wherever the song is. */
export function showOwnData(id: string, data: Partial<OwnData>): void {
  for (const list of everyTrackList()) list.showOwnData(id, data)
  usePlaylistsStore().showOwnData(id, data)
  usePlayerStore().showOwnData(id, data)
}

/** Rate a song or mark it loved or disliked. Shown at once, and put back if
 * the server refuses. */
export async function setOwnData(
  id: string,
  change: Partial<Pick<OwnData, 'rating' | 'mark'>>,
): Promise<string | null> {
  const song = everyCopy()
    .flat()
    .find((row) => row.id === id)
  const before = song && { rating: song.rating, mark: song.mark ?? null }
  showOwnData(id, change)
  try {
    showOwnData(id, await api<OwnData>(`/library/${id}`, { method: 'PATCH', body: change }))
    return null
  } catch (error) {
    if (before) showOwnData(id, before)
    return error instanceof ApiError && error.status === 404
      ? 'Only songs in your Library can be rated.'
      : UNREACHABLE
  }
}

// --- The Collection ---------------------------------------------------------------

/** Load every list in use again, with its search and order, and as much of it
 * as there was. */
async function reloadLists(): Promise<void> {
  await Promise.all([
    ...[...everyTrackList(), ...useBrowseStores()].map((list) => list.reload()),
    usePlaylistsStore().reload(),
  ])
}

/** Songs joined the Collection, or have other tags or covers. New covers get a
 * new address, so pictures already on the page are fetched again. */
export async function songsSaved({ covers = false } = {}): Promise<void> {
  if (covers) coverVersion.value++
  await Promise.all([reloadLists(), usePlayerStore().refresh()])
}

/** Songs are gone from the Inbox: only the player can have them, playing
 * from there. */
export function songsDiscarded(ids: number[]): void {
  usePlayerStore().forget(ids.map(String))
}

/** Songs are gone from the Collection. */
export async function songsDeleted(ids: number[]): Promise<void> {
  usePlayerStore().forget(ids.map(String))
  await reloadLists()
}
