// A folder as the browser gives it, made of names and contents.

export type Contents = { [name: string]: File | Contents }

export function song(size = 100, lastModified = 1): File {
  return new File(['x'.repeat(size)], 'song', { lastModified })
}

export interface FakeFolder {
  handle: FileSystemDirectoryHandle
  /** The disk is gone: nothing in it can be read any more. */
  unplug(): void
}

export function fakeFolder(name: string, contents: Contents): FakeFolder {
  let there = true
  const check = () => {
    if (!there) throw new DOMException('Gone', 'NotFoundError')
  }
  function file(key: string, value: File): object {
    return {
      kind: 'file',
      name: key,
      getFile: async () => {
        check()
        if (key.startsWith('locked')) throw new DOMException('No', 'NotReadableError')
        return value
      },
    }
  }
  function directory(called: string, inside: Contents): object {
    const entry = (key: string) => {
      check()
      const value = inside[key]
      if (!value) throw new DOMException('Gone', 'NotFoundError')
      return value instanceof File ? file(key, value) : directory(key, value)
    }
    return {
      kind: 'directory',
      name: called,
      async *values() {
        check()
        for (const key of Object.keys(inside)) yield entry(key)
      },
      getDirectoryHandle: async (key: string) => entry(key),
      getFileHandle: async (key: string) => entry(key),
    }
  }
  return {
    handle: directory(name, contents) as FileSystemDirectoryHandle,
    unplug: () => (there = false),
  }
}

export const LIBRARY = `<?xml version="1.0"?>
<plist version="1.0"><dict><key>Application Version</key><string>12.8</string>`

export function libraryFile(lastModified: number, padding = 0): File {
  return new File([LIBRARY + ' '.repeat(padding)], 'library', { lastModified })
}
