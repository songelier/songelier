// Discover: music to find, hear and download into the Inbox (ADR-0013). The
// page asks this server (api/discover.py in the backend), which asks its
// sources, such as Jamendo; the browser never talks to them itself.

import type { RouteLocationRaw } from 'vue-router'

import { api } from '@/api'
import type { SongRow } from '@/music'
import type { Job } from '@/stores/jobs'

export interface Licence {
  /** Such as "CC BY-NC-SA". */
  name: string
  url: string
  /** It allows selling and changing the music, not only listening. */
  fully_free: boolean
}

export interface DiscoverSong {
  id: string
  title: string
  /** Its place on its disc. */
  number: number
  disc: number
  seconds: number
  /** Null from a source without licences (ADR-0014). */
  licence: Licence | null
  playable: boolean
  downloadable: boolean
}

export interface DiscoverAlbum {
  /** The source's key, such as "jamendo", and its name, such as "Jamendo". */
  source: string
  source_name: string
  id: string
  title: string
  artist: string
  year: number | null
  genre: string
  licences: Licence[]
  downloadable: boolean
  /** The Album's page at the source, which it asks to be linked to. */
  page: string
  songs: DiscoverSong[]
}

export interface DiscoverSource {
  /** Such as "Jamendo". */
  name: string
  /** Its songs come under licences, such as Creative Commons ones. */
  licensed: boolean
}

export interface DiscoverResults {
  sources: DiscoverSource[]
  genres: string[]
  albums: DiscoverAlbum[]
  /** Sources that couldn't be reached, by name. */
  unavailable: string[]
}

/** What the licences allow, in a few words. */
export const LICENCES: Record<string, string> = {
  CC0: 'No rights reserved: free for anything.',
  'CC BY': 'Free for anything, naming the artist.',
  'CC BY-SA': 'Free for anything, naming the artist; changes shared alike.',
  'CC BY-NC': 'Free to share and change, naming the artist, but not to sell.',
  'CC BY-NC-SA': 'Not to sell, naming the artist; changes shared alike.',
  'CC BY-ND': 'Free to share, naming the artist, but not to change.',
  'CC BY-NC-ND': 'Free to share, naming the artist, but not to sell or change.',
  'Free Art License': 'Free for anything, naming the artist; changes shared alike.',
}

export function findAlbums(
  search: string,
  genre: string | null,
  fullyFree: boolean,
): Promise<DiscoverResults> {
  const query = new URLSearchParams({ search, fully_free: String(fullyFree) })
  if (genre) query.set('genre', genre)
  return api<DiscoverResults>(`/discover/albums?${query}`)
}

function albumPath(album: Pick<DiscoverAlbum, 'source' | 'id'>): string {
  return `/discover/${encodeURIComponent(album.source)}/albums/${encodeURIComponent(album.id)}`
}

/** One Album with its songs, as its source has it now. */
export function findAlbum(source: string, id: string): Promise<DiscoverAlbum> {
  return api<DiscoverAlbum>(albumPath({ source, id }))
}

/** The page of an Album found, with its songs. */
export function discoverAlbumRoute(album: Pick<DiscoverAlbum, 'source' | 'id'>): RouteLocationRaw {
  return { name: 'discover-album', params: { source: album.source, album: album.id } }
}

export function discoverCoverUrl(album: DiscoverAlbum): string {
  return `/api${albumPath(album)}/cover`
}

/** Start downloading an Album, or one of its songs, into my Inbox: the job
 * doing it. */
export function download(album: DiscoverAlbum, song?: DiscoverSong): Promise<Job> {
  const what = song ? `${albumPath(album)}/songs/${encodeURIComponent(song.id)}` : albumPath(album)
  return api<Job>(`${what}/download`, { method: 'POST' })
}

/** Whether a download job is for this Album, all of it, or brings this song
 * of it: by itself or with the whole Album. */
export function isDownloadOf(job: Job, album: DiscoverAlbum, song?: DiscoverSong): boolean {
  const result = job.result as { source?: string; album?: string; song?: string } | null
  if (job.kind !== 'discover' || result?.source !== album.source || result.album !== album.id) {
    return false
  }
  return result.song === undefined || result.song === song?.id
}

/** The id the player knows a song that can be heard first by. */
export function previewId(album: DiscoverAlbum, song: DiscoverSong): string {
  return `discover:${album.source}:${song.id}`
}

/** The songs that can be heard first, as the player takes them. */
export function previewRows(album: DiscoverAlbum): SongRow[] {
  const source = encodeURIComponent(album.source)
  return album.songs
    .filter((song) => song.playable)
    .map((song) => ({
      id: previewId(album, song),
      title: song.title,
      artist: album.artist,
      album: album.title,
      year: album.year,
      trackNumber: song.number,
      discNumber: song.disc,
      seconds: song.seconds,
      rating: 0,
      plays: 0,
      preview: {
        streamUrl: `/api/discover/${source}/songs/${encodeURIComponent(song.id)}/stream`,
        coverUrl: discoverCoverUrl(album),
      },
    }))
}
