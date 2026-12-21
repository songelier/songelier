// Discover, a prototype: finding Creative Commons music to bring into the
// Inbox. The page asks this server (api/discover.py in the backend), which asks
// a source; so far its only source is made up.

import { api } from '@/api'

/** The Creative Commons licences music may come under. */
export type Licence = 'CC0' | 'CC BY' | 'CC BY-SA' | 'CC BY-NC' | 'CC BY-NC-SA' | 'CC BY-ND'

export interface DiscoverAlbum {
  id: string
  title: string
  artist: string
  year: number
  genre: string
  licence: Licence
  /** Where it comes from, such as "Jamendo". */
  source: string
  songs: number
  seconds: number
}

export interface DiscoverResults {
  genres: string[]
  albums: DiscoverAlbum[]
}

export const LICENCES: Record<Licence, string> = {
  CC0: 'No rights reserved: free for anything.',
  'CC BY': 'Free for anything, naming the artist.',
  'CC BY-SA': 'Free for anything, naming the artist; changes shared alike.',
  'CC BY-NC': 'Free to share and change, naming the artist, but not to sell.',
  'CC BY-NC-SA': 'Not to sell, naming the artist; changes shared alike.',
  'CC BY-ND': 'Free to share, naming the artist, but not to change.',
}

/** Licences that allow selling and changing the music, not only listening. */
export function isFullyFree(licence: Licence): boolean {
  return ['CC0', 'CC BY', 'CC BY-SA'].includes(licence)
}

export function findAlbums(search: string, genre: string | null, fullyFree: boolean) {
  const query = new URLSearchParams({ search, fully_free: String(fullyFree) })
  if (genre) query.set('genre', genre)
  return api<DiscoverResults>(`/discover/albums?${query}`)
}

export function discoverCoverUrl(album: DiscoverAlbum): string {
  return `/api/discover/albums/${encodeURIComponent(album.id)}/cover`
}
