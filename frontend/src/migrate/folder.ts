// A folder on the Admin's computer, which Chrome and its relatives let a page
// read once they have chosen it. The browser can remember it, so that a
// Migration goes on after the page was closed.

// Not in TypeScript's own types, as only Chromium has them.
declare global {
  interface Window {
    showDirectoryPicker?: (options?: {
      id?: string
      mode?: 'read' | 'readwrite'
      startIn?: 'music'
    }) => Promise<FileSystemDirectoryHandle>
  }
  interface FileSystemHandle {
    requestPermission?(options: { mode: 'read' }): Promise<PermissionState>
  }
}

export interface FolderFile {
  /** With the folder's own name first: "Music/ABBA/Gold/01 Waterloo.m4a". */
  path: string
  file: File
}

export interface Listing {
  /** What Songelier plays. */
  songs: FolderFile[]
  /** Music, videos and audiobooks it doesn't play, and covers. */
  others: FolderFile[]
  /** The library file iTunes or Music made, if there is one. */
  library: FolderFile | null
  /** Files that aren't music. */
  ignored: number
  /** Files and folders that couldn't be read, though the rest could. */
  lost: string[]
}

// As in the server's storage/audio_files.py and migration/plan.py.
const SONGS = ['mp3', 'm4a', 'mp4', 'flac', 'ogg', 'oga', 'opus']
const OTHERS = [
  'aac',
  'wav',
  'aif',
  'aiff',
  'wma',
  'ape',
  'alac',
  'm4p',
  'mka',
  'm4v',
  'mov',
  'avi',
  'mkv',
  'mpg',
  'mpeg',
  'wmv',
  'm4b',
  'aa',
  'aax',
]
const COVERS = ['jpg', 'jpeg', 'png']
const AT_ONCE = 16

export const canReadFolders = (): boolean => !!window.showDirectoryPicker

/** Ask for a folder; null when they change their mind. */
export async function chooseFolder(): Promise<FileSystemDirectoryHandle | null> {
  try {
    return await window.showDirectoryPicker!({ id: 'migrate', mode: 'read', startIn: 'music' })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') return null
    throw error
  }
}

/** Whether a remembered folder may be read. The browser may ask, which takes
 * a click to have come first. */
export async function mayRead(folder: FileSystemDirectoryHandle): Promise<boolean> {
  return (await folder.requestPermission?.({ mode: 'read' })) === 'granted'
}

/** Whether the folder is there at all: its disk may have gone. */
export async function isThere(folder: FileSystemDirectoryHandle): Promise<boolean> {
  try {
    await folder.values().next()
    return true
  } catch {
    return false
  }
}

/** A way to a song by its path, as the listing gave it. Songs come Album by
 * Album, so the latest folder is kept. */
export function fileFinder(folder: FileSystemDirectoryHandle): (path: string) => Promise<File> {
  let latest = { path: folder.name, handle: folder }
  return async (path) => {
    const parts = path.split('/')
    const name = parts.pop()!
    const inside = parts.join('/')
    let { handle } = latest
    if (inside !== latest.path) {
      handle = folder
      for (const part of parts.slice(1)) handle = await handle.getDirectoryHandle(part)
      latest = { path: inside, handle }
    }
    return (await handle.getFileHandle(name)).getFile()
  }
}

function extension(name: string): string {
  return name.includes('.') ? name.split('.').pop()!.toLowerCase() : ''
}

/** All files in the folder and those inside it. */
export async function listFolder(
  folder: FileSystemDirectoryHandle,
  onProgress: (files: number) => void,
  signal: AbortSignal,
): Promise<Listing> {
  const listing: Listing = { songs: [], others: [], library: null, ignored: 0, lost: [] }
  const libraries: FolderFile[] = []
  let count = 0

  /** Go on without something that can't be read, unless nothing can. */
  async function unlessLost(path: string, work: () => Promise<void>): Promise<void> {
    try {
      await work()
    } catch (error) {
      if (signal.aborted || !(await isThere(folder))) throw error
      listing.lost.push(path)
    }
  }

  async function look(directory: FileSystemDirectoryHandle, path: string): Promise<void> {
    const folders: FileSystemDirectoryHandle[] = []
    const wanted: FileSystemFileHandle[] = []
    const covers: FileSystemFileHandle[] = []
    for await (const entry of directory.values()) {
      signal.throwIfAborted()
      // Hidden files, such as the ones a Mac leaves beside every song.
      if (entry.name.startsWith('.')) continue
      const kind = extension(entry.name)
      if (entry.kind === 'directory') folders.push(entry)
      else if (SONGS.includes(kind) || OTHERS.includes(kind) || kind === 'xml') wanted.push(entry)
      else if (COVERS.includes(kind)) covers.push(entry)
      else listing.ignored++
    }
    // Pictures only matter next to songs.
    if (wanted.some((entry) => SONGS.includes(extension(entry.name)))) wanted.push(...covers)
    else listing.ignored += covers.length

    await each(wanted, AT_ONCE, (entry) =>
      unlessLost(`${path}/${entry.name}`, async () => {
        signal.throwIfAborted()
        const found = { path: `${path}/${entry.name}`, file: await entry.getFile() }
        const kind = extension(entry.name)
        if (SONGS.includes(kind)) listing.songs.push(found)
        else if (kind !== 'xml') listing.others.push(found)
        else if (await isLibrary(found.file)) libraries.push(found)
        else listing.ignored++
        onProgress(++count)
      }),
    )
    for (const inside of folders) {
      const at = `${path}/${inside.name}`
      await unlessLost(at, () => look(inside, at))
    }
  }

  await look(folder, folder.name)
  listing.library = currentLibrary(libraries)
  return listing
}

/** Do something with every item, a few at a time. */
export async function each<T>(
  items: T[],
  atOnce: number,
  work: (item: T) => Promise<void>,
): Promise<void> {
  let next = 0
  const worker = async () => {
    while (next < items.length) await work(items[next++]!)
  }
  await Promise.all(Array.from({ length: Math.min(atOnce, items.length) }, worker))
}

async function isLibrary(file: File): Promise<boolean> {
  const start = await file.slice(0, 2000).text()
  return start.includes('<plist') && start.includes('<key>Application Version</key>')
}

/** The newest, leaving out much smaller ones: an exported playlist looks the
 * same, and older versions of iTunes left files under another name. */
function currentLibrary(found: FolderFile[]): FolderFile | null {
  const largest = Math.max(...found.map((f) => f.file.size))
  return (
    found
      .filter((f) => f.file.size >= largest / 2)
      .sort((a, b) => b.file.lastModified - a.file.lastModified)[0] ?? null
  )
}

// The remembered folder, with the Migration it is for.

interface Remembered {
  migration: number
  folder: FileSystemDirectoryHandle
}

function done<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

async function store(mode: IDBTransactionMode): Promise<IDBObjectStore> {
  const opening = indexedDB.open('songelier-migrate', 1)
  opening.onupgradeneeded = () => opening.result.createObjectStore('folder')
  return (await done(opening)).transaction('folder', mode).objectStore('folder')
}

/** Not being able to only means choosing the folder again. */
export async function rememberFolder(remembered: Remembered | null): Promise<void> {
  try {
    const folders = await store('readwrite')
    if (remembered) await done(folders.put(remembered, 'chosen'))
    else await done(folders.delete('chosen'))
  } catch {
    // A private window, for example.
  }
}

export async function rememberedFolder(
  migration: number,
): Promise<FileSystemDirectoryHandle | null> {
  try {
    const found: Remembered | undefined = await done((await store('readonly')).get('chosen'))
    return found?.migration === migration ? found.folder : null
  } catch {
    return null
  }
}
