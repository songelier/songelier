// What a song says about itself, read in the browser. It has to be just what
// the server reads (storage/audio_files.py in the backend), as a Migration is
// planned from this. The songs in __tests__/songs keep the two together.
import { parseBlob, type IAudioMetadata } from 'music-metadata'

import { readAhead } from './readAhead'

/** The server's TrackMetadata. */
export interface SongTags {
  title: string
  artist: string
  album: string
  album_artist: string
  genre: string
  year: number | null
  track_number: number | null
  track_count: number | null
  disc_number: number | null
  disc_count: number | null
  compilation: boolean
  has_artwork: boolean
  seconds: number
  codec: string
}

export interface Song {
  tags: SongTags
  has_video: boolean
}

/** The server takes no longer ones. */
const LONGEST = 500

const CODECS: [RegExp, string][] = [
  [/ALAC/i, 'alac'],
  [/AAC|MPEG-4/i, 'aac'],
  // "MPEGLAYER3" when the MP3 has a WAVE file around it.
  [/layer ?3/i, 'mp3'],
  [/FLAC/i, 'flac'],
  [/opus/i, 'opus'],
  [/vorbis/i, 'vorbis'],
]

// Half a character, which can't be sent.
const BROKEN = /\p{Surrogate}/gu

/** The first value, as the server takes it. ID3 separates them by a NUL. */
function text(value: unknown): string {
  const first = Array.isArray(value) ? value[0] : value
  return String(first ?? '')
    .split('\0')[0]!
    .trim()
    .slice(0, LONGEST)
    .replace(BROKEN, '\ufffd')
}

function number(value: unknown): number | null {
  return Number.isInteger(value) && (value as number) > 0 && (value as number) < 10_000
    ? (value as number)
    : null
}

function isPicture(data: Uint8Array): boolean {
  const starts = (...bytes: number[]) => bytes.every((byte, i) => data[i] === byte)
  return starts(0xff, 0xd8, 0xff) || starts(0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a)
}

const APE_FOOTER = 32
const ID3V1 = 128

/** An MP3 without the APEv2 tag some programs put at its end, or null when it
 * has none. The server doesn't read it, and it would go before the others. */
async function withoutApe(file: Blob): Promise<Blob | null> {
  for (const after of [ID3V1, 0]) {
    const end = file.size - after
    const footer = new DataView(
      await file.slice(Math.max(0, end - APE_FOOTER), Math.max(0, end)).arrayBuffer(),
    )
    if (
      footer.byteLength < APE_FOOTER ||
      new TextDecoder().decode(footer).slice(0, 8) !== 'APETAGEX'
    )
      continue
    // Its length counts the footer, but not a header of the same size.
    const hasHeader = footer.getUint32(20, true) >>> 31
    const start = end - footer.getUint32(12, true) - (hasHeader ? APE_FOOTER : 0)
    if (start > 0) return new Blob([file.slice(0, start), file.slice(end)])
  }
  return null
}

/** Null when it isn't a song that can be played. */
export async function readSong(file: Blob): Promise<Song | null> {
  let read: IAudioMetadata
  try {
    read = await parseBlob(readAhead(file))
    if (read.format.tagTypes?.includes('APEv2')) {
      read = await parseBlob(readAhead((await withoutApe(file)) ?? file))
    }
  } catch {
    return null
  }
  const { common, format } = read
  const codec = CODECS.find(([name]) => name.test(format.codec ?? ''))?.[1]
  if (!codec) return null
  return {
    tags: {
      title: text(common.title),
      artist: text(common.artists ?? common.artist),
      album: text(common.album),
      album_artist: text(common.albumArtists ?? common.albumArtist),
      genre: text(common.genres),
      year: number(common.year),
      track_number: number(common.trackNumber),
      track_count: number(common.trackTotal),
      disc_number: number(common.discNumber),
      disc_count: number(common.discTotal),
      compilation: Boolean(common.compilation),
      has_artwork: (common.picture ?? []).some((picture) => isPicture(picture.data)),
      seconds: Number.isFinite(format.duration) ? format.duration! : 0,
      codec,
    },
    has_video: Boolean(format.hasVideo),
  }
}
