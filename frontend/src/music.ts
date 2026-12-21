// Shapes the UI components display, and how they are worded.

import { ref } from 'vue'

export type Mark = 'loved' | 'disliked'

export interface SongRow {
  id: string
  title: string
  artist: string
  album: string
  /** Which Album the song is on, as Albums are grouped (see albumGroups). */
  albumKey?: string
  /** Whose Album it is: the album artist, or "Compilations". */
  albumArtist?: string
  year?: number | null
  discNumber?: number | null
  trackNumber?: number | null
  seconds: number
  rating: number
  /** Loved or disliked by the current Member, besides the rating. */
  mark?: Mark | null
  plays: number
  /** Whether the file has embedded artwork (see artworkUrl). */
  hasArtwork?: boolean
  /** Collection view: who Imported the Track (empty once they are removed). */
  importedBy?: string
  /** Collection view: when it was added to the Collection (ISO date and time). */
  importedAt?: string
  /** Collection view: whether the Track is in the current Member's Library. */
  inLibrary?: boolean
  /** A place in a Playlist, which tells repeats of a song apart. */
  entryId?: string
  /** Still in the Member's own Inbox: playing from there. */
  inInbox?: boolean
  /** Not here at all but at a source of Discover's, played to hear it first. */
  preview?: { streamUrl: string; coverUrl: string }
}

/** What identifies a row in a list: its Playlist entry, or else its song. */
export function rowKey(song: SongRow): string {
  return song.entryId ?? song.id
}

export interface NowPlaying {
  title: string
  artist: string
  album: string
  seconds: number
  elapsed: number
  /** The small cover, for the player bars. */
  artworkUrl?: string
}

export type SortKey =
  | 'title'
  | 'seconds'
  | 'artist'
  | 'album'
  | 'rating'
  | 'plays'
  | 'imported_by'
  | 'imported_at'
  | 'track_number'
  | 'disc_number'

export interface SortState {
  key: SortKey
  descending: boolean
}

/** How a song table is sorted in view: a column, or a Playlist's own order
 * ("position", its "#" column). */
export type ViewSortKey = SortKey | 'position'

export interface ViewSort {
  key: ViewSortKey
  descending: boolean
}

/** "4:12" for 252 seconds. */
export function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = String(Math.floor(seconds % 60)).padStart(2, '0')
  return `${m}:${s}`
}

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

/** "11 Dec 2026", in the browser's own date style. */
export function formatDate(iso: string): string {
  return dateFormat.format(new Date(iso))
}

/**
 * Bumped when covers are replaced. The server already tells browsers to
 * check back, but a page reuses a picture it shows without asking: a new
 * version in the address makes it fetch the new cover.
 */
export const coverVersion = ref(0)

/**
 * The most pixels a cover is fetched at, so a page of Albums doesn't load
 * megabytes. Screens have up to 3 pixels per CSS pixel.
 */
const COVER_PIXELS = {
  /** In the player bars. */
  small: 160,
  /** An Album among others, and the lock screen. */
  medium: 512,
  /** The full player on a phone. */
  large: 1200,
}
export type CoverSize = keyof typeof COVER_PIXELS

/** The address of a song's cover. */
export function coverUrl(id: number | string, size: CoverSize): string {
  const version = coverVersion.value ? `&v=${coverVersion.value}` : ''
  return `/api/tracks/${id}/artwork?size=${COVER_PIXELS[size]}${version}`
}

/**
 * Covers that couldn't be loaded, such as a source's Album without one, so
 * every place that shows them falls back to its placeholder instead of a
 * broken picture. A cover that fails at one size fails at all of them.
 */
const missingCovers = ref(new Set<string>())

function coverKey(url: string): string {
  const address = new URL(url, 'http://songelier')
  address.searchParams.delete('size')
  return address.pathname + address.search
}

/** Remembers that the cover at an address couldn't be loaded. */
export function coverMissing(url: string | undefined): void {
  if (!url || isCoverMissing(url)) return
  missingCovers.value = new Set(missingCovers.value).add(coverKey(url))
}

/** Whether the cover at an address couldn't be loaded. */
export function isCoverMissing(url: string): boolean {
  return missingCovers.value.has(coverKey(url))
}

/** The embedded artwork of a song, if it has any that loads. */
export function artworkUrl(
  song: Pick<SongRow, 'id' | 'hasArtwork' | 'preview'>,
  size: CoverSize,
): string | undefined {
  const url = song.preview
    ? song.preview.coverUrl
    : song.hasArtwork
      ? coverUrl(song.id, size)
      : undefined
  return url && !isCoverMissing(url) ? url : undefined
}

/** "1 song", "12 songs". */
export function songCount(count: number): string {
  return `${count.toLocaleString()} ${count === 1 ? 'song' : 'songs'}`
}

/** How long a list plays: "4 minutes", "2.5 hours". */
export function listLength(seconds: number): string {
  if (seconds >= 3600) return `${(seconds / 3600).toFixed(1)} hours`
  const minutes = Math.max(1, Math.round(seconds / 60))
  return `${minutes} ${minutes === 1 ? 'minute' : 'minutes'}`
}

/** An artist's key: the album artist half of an album key. */
export function artistKeyOf(albumKey: string): string {
  return albumKey.slice(albumKey.indexOf('\u001f') + 1)
}

/** Songs that follow each other on the same Album, as one group. */
export function albumGroups(songs: SongRow[]): { key: string; songs: SongRow[] }[] {
  const groups: { key: string; songs: SongRow[] }[] = []
  for (const song of songs) {
    const key = song.albumKey ?? ''
    const last = groups.at(-1)
    if (last && last.key === key) last.songs.push(song)
    else groups.push({ key, songs: [song] })
  }
  return groups
}
