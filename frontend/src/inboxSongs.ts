// The Inbox as one list of songs, across its Albums. There, songs whose tags
// split them over several Albums, such as a compilation's, are side by side.
import type { InboxAlbum, InboxTrack } from '@/stores/inbox'

export interface InboxSong {
  track: InboxTrack
  /** Whose Album it is on: the album artist, the artist or "Compilations". */
  albumArtist: string
  /** For one that a Migration held back: where it goes. */
  heldBack: string
}

export type InboxSortKey = 'title' | 'track_number' | 'seconds' | 'artist' | 'album' | 'albumArtist'

export interface InboxSort {
  key: InboxSortKey
  descending: boolean
}

const collator = new Intl.Collator(undefined, { sensitivity: 'base', numeric: true })

function compare(a: string | number, b: string | number): number {
  return typeof a === 'number' && typeof b === 'number'
    ? a - b
    : collator.compare(String(a), String(b))
}

function valueOf(song: InboxSong, key: InboxSortKey): string | number {
  if (key === 'albumArtist') return song.albumArtist
  if (key === 'title') return songName(song.track)
  return song.track[key] ?? 0
}

/** Its title, or the name of its file until it has one. */
export function songName(track: InboxTrack): string {
  return track.title || track.source_name
}

/** The songs of all Albums in one list. Songs that are alike in what it's
 * sorted by are in the order of their Album. */
export function inboxSongs(albums: InboxAlbum[], sort: InboxSort): InboxSong[] {
  const songs = albums.flatMap((album) =>
    album.tracks.map((track) => ({
      track,
      albumArtist: album.artist,
      heldBack: !album.held_back
        ? ''
        : album.for_member
          ? `Held back, for the Library of ${album.for_member}`
          : "Held back, for nobody's Library",
    })),
  )
  const direction = sort.descending ? -1 : 1
  return songs.sort(
    (a, b) =>
      direction * compare(valueOf(a, sort.key), valueOf(b, sort.key)) ||
      compare(a.track.album, b.track.album) ||
      (a.track.disc_number ?? 1) - (b.track.disc_number ?? 1) ||
      (a.track.track_number ?? 0) - (b.track.track_number ?? 0) ||
      compare(songName(a.track), songName(b.track)),
  )
}
