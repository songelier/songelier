// Looking through the chosen folder. What is found goes to the server in small
// portions, so that closing the page loses nothing: files that are there
// already, and haven't changed, aren't read again.
import { api, ApiError } from '@/api'
import { each, isThere, listFolder, type FolderFile } from './folder'
import type { Song } from './songTags'
import { startTagReader, type TagReader } from './tagReader'

export interface FileVersion {
  path: string
  size: number
  modified: number
}

export type Progress =
  { step: 'listing'; files: number } | { step: 'reading'; done: number; total: number }

/** What went wrong, for the Admin. */
export class ScanError extends Error {}

const LOST =
  "The folder can't be read any more. Check that its disk is still connected, then go on with the scan."
// Reading waits for a network disk more than for the computer.
const AT_ONCE = 8
const PORTION = 200
const SEND_EVERY_MS = 3000
// A short trip of the network or the server shouldn't stop a long scan.
const RETRY_AFTER_MS = [1000, 5000, 15000, 30000]

const versionOf = ({ path, file }: FolderFile): FileVersion => ({
  path,
  size: file.size,
  modified: file.lastModified,
})

async function persistently<T>(work: () => Promise<T>, signal: AbortSignal): Promise<T> {
  for (const wait of RETRY_AFTER_MS) {
    try {
      return await work()
    } catch (error) {
      if (error instanceof ApiError && error.status < 500) throw error
      await new Promise((resolve) => setTimeout(resolve, wait))
      signal.throwIfAborted()
    }
  }
  return work()
}

/** Scan the folder for a Migration. Resolves to how many files couldn't be
 * reached: they are tried again next time. */
export async function scan(
  migration: { id: number; library_file: FileVersion | null },
  folder: FileSystemDirectoryHandle,
  onProgress: (progress: Progress) => void,
  signal: AbortSignal,
  startReader: () => TagReader = startTagReader,
): Promise<number> {
  const at = `/migrations/${migration.id}`
  const post = (path: string, body: unknown) =>
    persistently(() => api(`${at}/${path}`, { method: 'POST', body }), signal)

  onProgress({ step: 'listing', files: 0 })
  const listing = await listFolder(
    folder,
    (files) => onProgress({ step: 'listing', files }),
    signal,
  ).catch((error) => {
    throw signal.aborted ? error : new ScanError(LOST)
  })

  const known = new Map(
    (await persistently(() => api<FileVersion[]>(`${at}/files`), signal)).map((f) => [f.path, f]),
  )
  const isNew = (found: FolderFile) => {
    const before = known.get(found.path)
    return before?.size !== found.file.size || before.modified !== found.file.lastModified
  }

  await sendLibrary(at, migration.library_file, listing.library, signal)
  const there = new Set([...listing.songs, ...listing.others].map((f) => f.path))
  const unsure = (path: string) =>
    listing.lost.some((lost) => path === lost || path.startsWith(`${lost}/`))
  const gone = [...known.keys()].filter((path) => !there.has(path) && !unsure(path))
  for (let i = 0; i < gone.length; i += PORTION) {
    await post('files', { gone: gone.slice(i, i + PORTION) })
  }
  const others = listing.others.filter(isNew).map(versionOf)
  for (let i = 0; i < others.length; i += PORTION) {
    await post('files', { files: others.slice(i, i + PORTION) })
  }

  // In the folder's own order, as disks read neighbours faster.
  const songs = listing.songs.filter(isNew)
  const total = listing.songs.length
  let done = total - songs.length
  let lost = listing.lost.length
  let portion: (FileVersion & Partial<Song>)[] = []
  let sentAt = Date.now()
  let sending = Promise.resolve()
  onProgress({ step: 'reading', done, total })

  /** One portion at a time, while the reading goes on. */
  function send(): Promise<void> {
    const files = portion
    portion = []
    sentAt = Date.now()
    sending = sending.then(() => (files.length ? post('files', { files }) : undefined))
    return sending
  }

  const reader = startReader()
  try {
    await each(songs, AT_ONCE, async (found) => {
      signal.throwIfAborted()
      const reading = await reader.read(found.file)
      if (reading.lost) {
        lost++
        if (!(await isThere(folder))) throw new ScanError(LOST)
      } else {
        portion.push({ ...versionOf(found), ...reading.song })
      }
      onProgress({ step: 'reading', done: ++done, total })
      if (portion.length >= PORTION || Date.now() - sentAt > SEND_EVERY_MS) await send()
    })
  } finally {
    reader.close()
    // Also when stopped: what has been read is kept.
    await send()
  }
  await post('scanned', { other_files: listing.ignored })
  return lost
}

async function sendLibrary(
  at: string,
  before: FileVersion | null,
  found: FolderFile | null,
  signal: AbortSignal,
): Promise<void> {
  if (!found) {
    if (before) {
      const body = { gone: [before.path] }
      await persistently(() => api(`${at}/files`, { method: 'POST', body }), signal)
    }
    return
  }
  const now = versionOf(found)
  if (
    before &&
    before.path === now.path &&
    before.size === now.size &&
    before.modified === now.modified
  ) {
    return
  }
  const body = new FormData()
  body.append('file', found.file)
  body.append('path', now.path)
  body.append('modified', String(now.modified))
  await persistently(() => api(`${at}/library`, { method: 'POST', body }), signal)
}
