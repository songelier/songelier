// Sending the music, one song at a time, each with a checksum made here. The
// server keeps what has arrived, so this can stop at any moment and go on
// another day.
import { api, ApiError } from '@/api'
import { fileFinder, isThere } from './folder'
import { persistently } from './persistently'
import { FolderError, LOST } from './scan'

interface SongToSend {
  id: number
  path: string
  size: number
  /** A picture next to it, for its cover. */
  cover: string | null
}

type Trouble = 'gone' | 'unreadable'

/** Sent again this many times when it arrives damaged. */
const TRIES = 5
const DAMAGED = 'Songs keep being damaged on the way. Check the network, then go on.'

async function checksum(data: ArrayBuffer): Promise<string> {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', data))
  return Array.from(hash, (byte) => byte.toString(16).padStart(2, '0')).join('')
}

/** Send what hasn't arrived yet. `onAway` is told when the server can't be
 * reached, and when it is back. */
export async function sendSongs(
  migration: number,
  folder: FileSystemDirectoryHandle,
  onAway: (away: boolean) => void,
  signal: AbortSignal,
): Promise<void> {
  const at = `/migrations/${migration}/songs`
  const open = fileFinder(folder)

  /** The song read and packed, or why it can't be. */
  async function pack(song: SongToSend): Promise<FormData | Trouble> {
    try {
      const data = await (await open(song.path)).arrayBuffer()
      const body = new FormData()
      body.append('sha256', await checksum(data))
      body.append('file', new Blob([data]), 'song')
      if (song.cover) {
        // A song without its cover is better than none.
        const cover = await open(song.cover).catch(() => null)
        if (cover) body.append('cover', cover, 'cover')
      }
      return body
    } catch (error) {
      const gone = error instanceof DOMException && error.name === 'NotFoundError'
      return gone ? 'gone' : 'unreadable'
    }
  }

  async function send(song: SongToSend, body: FormData): Promise<void> {
    for (let tries = 1; ; tries++) {
      try {
        await persistently(() => api(`${at}/${song.id}`, { method: 'POST', body }), signal, onAway)
        return
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 409)) throw error
        if (tries === TRIES) throw new FolderError(DAMAGED)
      }
    }
  }

  /** Send songs, and give back those that can't be read. */
  async function sendAll(songs: SongToSend[]): Promise<[SongToSend, Trouble][]> {
    const troubled: [SongToSend, Trouble][] = []
    let next = songs[0] && pack(songs[0])
    for (const [i, song] of songs.entries()) {
      const packed = await next!
      signal.throwIfAborted()
      // The next one is read while this one is on its way.
      const after = songs[i + 1]
      next = after && pack(after)
      if (packed instanceof FormData) await send(song, packed)
      else if (await isThere(folder)) troubled.push([song, packed])
      else throw new FolderError(LOST)
      signal.throwIfAborted()
    }
    return troubled
  }

  const { songs } = await persistently(() => api<{ songs: SongToSend[] }>(at), signal, onAway)
  const troubled = await sendAll(songs)
  // A second chance in the end, then their Albums come in without them.
  for (const [song, reason] of await sendAll(troubled.map(([song]) => song))) {
    const body = { reason }
    await persistently(() => api(`${at}/${song.id}/skip`, { method: 'POST', body }), signal, onAway)
  }
}
