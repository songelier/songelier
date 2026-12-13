// Reads songs' tags away from the page, which stays quick meanwhile.
import { readSong } from './songTags'
import type { Reading } from './tagReader'

self.onmessage = async ({ data }: MessageEvent<{ id: number; file: File }>) => {
  const { id, file } = data
  let song = await readSong(file)
  let lost = false
  if (!song) {
    // Is it no song, or can the file not be reached, such as on a network
    // disk that is gone?
    try {
      await file.slice(0, 1).arrayBuffer()
      song = null
    } catch {
      lost = true
    }
  }
  self.postMessage({ id, reading: { song, lost } satisfies Reading })
}
