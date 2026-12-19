// The logged-in Member's Playlists: the list in the sidebar, and the one
// open on the Playlist page. Every change returns the Playlist as the server
// has it, which replaces what the page shows.
import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api, ApiError } from '@/api'
import type { SongRow } from '@/music'
import { inParts } from '@/parts'
import { addedToLibrary } from './songChanges'
import { type OwnData, toSongRow, type TrackRow, UNREACHABLE } from './trackList'

export interface PlaylistSummary {
  id: number
  name: string
  songs: number
  seconds: number
}

interface PlaylistOut extends PlaylistSummary {
  entries: (TrackRow & { entry_id: number })[]
}

export interface OpenPlaylist extends PlaylistSummary {
  /** In Playlist order; `entryId` tells repeats of a song apart. */
  rows: SongRow[]
}

/** Asked before adding songs a Playlist already holds: add them again,
 * skip them (adding only the others), or add nothing. */
export type DuplicateAnswer = 'add' | 'skip' | 'cancel'

export interface DuplicateQuestion {
  playlist: string
  /** Titles of the songs already in it. */
  repeats: string[]
  /** How many songs were being added. */
  songs: number
}

/** The name a new Playlist gets until it's renamed. */
export const NEW_PLAYLIST = 'New Playlist'

function failure(error: unknown, fallback: string): string {
  if (!(error instanceof ApiError)) return UNREACHABLE
  if (error.status === 404) return 'That Playlist is gone.'
  // Such as a Playlist with no room for more songs.
  return error.status === 400 ? error.message : fallback
}

export const usePlaylistsStore = defineStore('playlists', () => {
  const playlists = ref<PlaylistSummary[]>([])
  const open = ref<OpenPlaylist | null>(null)
  const error = ref<string | null>(null)
  // The question being asked (App.vue shows it), and how to answer it.
  const duplicates = ref<DuplicateQuestion | null>(null)
  let answer: (choice: DuplicateAnswer) => void = () => {}

  /** Keep the sidebar and the open page in step with an answer. */
  function apply(answer: PlaylistOut): OpenPlaylist {
    const { entries, ...summary } = answer
    const others = playlists.value.filter((p) => p.id !== summary.id)
    playlists.value = [...others, summary].sort(
      (a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }) || a.id - b.id,
    )
    const shown = {
      ...summary,
      rows: entries.map((e) => ({ ...toSongRow(e), entryId: String(e.entry_id) })),
    }
    if (open.value?.id === summary.id) open.value = shown
    return shown
  }

  async function change(
    path: string,
    body: unknown,
    fallback: string,
    method = 'POST',
  ): Promise<OpenPlaylist | null> {
    error.value = null
    try {
      return apply(await api<PlaylistOut>(path, { method, body }))
    } catch (e) {
      error.value = failure(e, fallback)
      return null
    }
  }

  async function load(): Promise<void> {
    try {
      playlists.value = (await api<{ playlists: PlaylistSummary[] }>('/playlists')).playlists
    } catch (e) {
      error.value = failure(e, "Couldn't load your Playlists.")
    }
  }

  /** Load the Playlists again, and the open one, whose songs changed. */
  async function reload(): Promise<void> {
    await Promise.all([load(), open.value && openPlaylist(open.value.id)])
  }

  // The Playlist asked for last: a slow answer for an earlier one is dropped.
  let wanted: number | null = null

  /** Open a Playlist on its page. */
  async function openPlaylist(id: number): Promise<void> {
    wanted = id
    if (open.value?.id !== id) open.value = null
    error.value = null
    try {
      const answer = await api<PlaylistOut>(`/playlists/${id}`)
      if (wanted === id) open.value = apply(answer)
    } catch (e) {
      if (wanted !== id) return
      error.value = failure(e, "Couldn't load the Playlist.")
      if (e instanceof ApiError && e.status === 404) {
        playlists.value = playlists.value.filter((p) => p.id !== id)
      }
    }
  }

  /** A new Playlist, with songs; a big selection goes in parts, the first
   * making the Playlist. */
  async function create(name: string, trackIds: number[] = []): Promise<OpenPlaylist | null> {
    const [first, ...rest] = inParts(trackIds)
    let made = await change('/playlists', { name, track_ids: first }, "Couldn't make the Playlist.")
    if (made) addedToLibrary(first!)
    for (const part of rest) {
      if (!made) break
      const more = await change(
        `/playlists/${made.id}/add`,
        { track_ids: part },
        "Couldn't add the songs.",
      )
      if (!more) break
      made = more
      addedToLibrary(part)
    }
    return made
  }

  function rename(id: number, name: string): Promise<OpenPlaylist | null> {
    return change(`/playlists/${id}`, { name }, "Couldn't rename the Playlist.", 'PATCH')
  }

  async function remove(id: number): Promise<boolean> {
    error.value = null
    try {
      await api(`/playlists/${id}`, { method: 'DELETE' })
    } catch (e) {
      error.value = failure(e, "Couldn't delete the Playlist.")
      return false
    }
    playlists.value = playlists.value.filter((p) => p.id !== id)
    if (open.value?.id === id) open.value = null
    return true
  }

  /** Add songs above an entry, or at the end. Adds them to my Library too. */
  /** A Playlist's name and songs, by track id with their titles. */
  async function songsIn(id: number): Promise<{ name: string; songs: Map<number, string> } | null> {
    const shown = open.value?.id === id ? open.value : null
    if (shown)
      return { name: shown.name, songs: new Map(shown.rows.map((r) => [Number(r.id), r.title])) }
    try {
      const { name, entries } = await api<PlaylistOut>(`/playlists/${id}`)
      return { name, songs: new Map(entries.map((e) => [e.id, e.title])) }
    } catch (e) {
      error.value = failure(e, "Couldn't add the songs.")
      return null
    }
  }

  function answerDuplicates(choice: DuplicateAnswer): void {
    answer(choice)
  }

  /** Add songs to a Playlist, asking first if some are in it already: a
   * Playlist may hold a song twice, but rarely means to. */
  async function addSongs(
    id: number,
    trackIds: number[],
    before: string | null = null,
  ): Promise<OpenPlaylist | null> {
    error.value = null
    const playlist = await songsIn(id)
    if (!playlist) return null
    const present = playlist.songs
    const repeats = trackIds.filter((t) => present.has(t))
    if (repeats.length) {
      const choice = await new Promise<DuplicateAnswer>((resolve) => {
        answer = resolve
        duplicates.value = {
          playlist: playlist.name,
          repeats: [...new Set(repeats)].map((t) => present.get(t)!),
          songs: trackIds.length,
        }
      })
      duplicates.value = null
      if (choice === 'cancel') return null
      if (choice === 'skip') trackIds = trackIds.filter((t) => !present.has(t))
      if (!trackIds.length) return null
    }
    // In parts, each above the same entry, so they keep their order.
    let added: OpenPlaylist | null = null
    for (const part of inParts(trackIds)) {
      const body = { track_ids: part, before: before && Number(before) }
      added = await change(`/playlists/${id}/add`, body, "Couldn't add the songs.")
      if (!added) break
      addedToLibrary(part)
    }
    return added
  }

  async function removeEntries(id: number, entryIds: string[]): Promise<OpenPlaylist | null> {
    let changed: OpenPlaylist | null = null
    for (const part of inParts(entryIds.map(Number))) {
      const body = { entry_ids: part }
      changed = await change(`/playlists/${id}/remove`, body, "Couldn't remove the songs.")
      if (!changed) break
    }
    return changed
  }

  /** Move entries, keeping their order, above another entry or to the end. */
  async function move(
    id: number,
    entryIds: string[],
    before: string | null,
  ): Promise<OpenPlaylist | null> {
    let changed: OpenPlaylist | null = null
    for (const part of inParts(entryIds.map(Number))) {
      const body = { entry_ids: part, before: before && Number(before) }
      changed = await change(`/playlists/${id}/move`, body, "Couldn't move the songs.")
      if (!changed) break
    }
    return changed
  }

  /** A rating, mark or play count changed: show it on every copy of the song. */
  function showOwnData(trackId: string, data: Partial<OwnData>) {
    for (const row of open.value?.rows ?? []) if (row.id === trackId) Object.assign(row, data)
  }

  function reset(): void {
    wanted = null
    playlists.value = []
    open.value = null
    error.value = null
  }

  return {
    playlists,
    open,
    error,
    load,
    reload,
    openPlaylist,
    create,
    rename,
    remove,
    addSongs,
    duplicates,
    answerDuplicates,
    removeEntries,
    move,
    showOwnData,
    reset,
  }
})
