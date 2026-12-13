// The page's side of tagWorker.ts.
import type { Song } from './songTags'

export interface Reading {
  /** Null when the file holds no song that can be played. */
  song: Song | null
  /** The file itself couldn't be read, which says nothing about the song. */
  lost: boolean
}

export interface TagReader {
  read(file: File): Promise<Reading>
  close(): void
}

export function startTagReader(): TagReader {
  const worker = new Worker(new URL('./tagWorker.ts', import.meta.url), { type: 'module' })
  const waiting = new Map<number, { resolve: (r: Reading) => void; reject: (e: Error) => void }>()
  let last = 0
  worker.onmessage = ({ data }: MessageEvent<{ id: number; reading: Reading }>) => {
    waiting.get(data.id)?.resolve(data.reading)
    waiting.delete(data.id)
  }
  worker.onerror = () => {
    for (const { reject } of waiting.values()) reject(new Error('The songs could not be read.'))
    waiting.clear()
  }
  return {
    read(file) {
      return new Promise((resolve, reject) => {
        waiting.set(++last, { resolve, reject })
        worker.postMessage({ id: last, file })
      })
    },
    close: () => worker.terminate(),
  }
}
