import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'

import { api, ApiError } from '@/api'
import { useJobsStore, type Job } from './jobs'

export interface InboxTrack extends Tags {
  id: number
  seconds: number
  source_name: string
  has_artwork: boolean
  warnings: string[]
}

/** Tags a Member can edit on a song. */
export interface Tags {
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
}

export type TagChanges = Partial<Tags>

export interface InboxAlbum {
  album: string
  artist: string
  compilation: boolean
  warnings: string[]
  tracks: InboxTrack[]
}

export interface ImportResult {
  added: number
  /** Audio that couldn't be Imported, and why. */
  skipped: { name: string; reason: string }[]
  /** Other files, such as PDFs and cue sheets. */
  ignored: string[]
}

const UNREACHABLE = "Can't reach the server. Check that it's running, then try again."

function message(error: unknown, fallback: string): string {
  return error instanceof ApiError ? fallback : UNREACHABLE
}

/**
 * The logged-in Member's Inbox: Imported music waiting to be checked and added
 * to the Collection (ADR-0005). Actions return an error message, or null.
 */
export const useInboxStore = defineStore('inbox', () => {
  const albums = ref<InboxAlbum[]>([])
  const count = ref(0)
  /** Files being uploaded for an Import, and why the upload failed. */
  const uploading = ref(0)
  const importError = ref<string | null>(null)
  /** The latest Import job: while it runs, and its result. */
  const jobs = useJobsStore()
  const importJob = computed(
    () => (jobs.jobs.filter((job) => job.kind === 'import').at(-1) as Job<ImportResult>) ?? null,
  )
  /** Tag and cover edits being saved, newest last. */
  const tagJobs = computed(() =>
    jobs.jobs.filter((job) => job.kind === 'edit_tags' || job.kind === 'set_artwork'),
  )
  // Reload as Imports land songs and edits are saved, so the Inbox and the
  // sidebar count keep up.
  watch(
    () =>
      jobs.jobs
        .filter((job) => ['import', 'edit_tags', 'set_artwork'].includes(job.kind))
        .map((job) => `${job.id}:${job.status}:${job.done}`)
        .join(),
    (now, before) => now !== before && load(),
  )

  async function load(): Promise<void> {
    try {
      const inbox = await api<{ count: number; albums: InboxAlbum[] }>('/inbox')
      albums.value = inbox.albums
      count.value = inbox.count
    } catch {
      // Keep what is shown; the next action reloads.
    }
  }

  /**
   * Upload files (audio, cover images, zips) and start an Import. The jobs
   * store follows it from there, also if the Member leaves the Import page.
   */
  async function importFiles(files: File[]): Promise<void> {
    const form = new FormData()
    for (const file of files) form.append('files', file)
    uploading.value = files.length
    importError.value = null
    try {
      jobs.follow(await api<Job>('/inbox', { method: 'POST', body: form }))
    } catch (error) {
      importError.value = message(error, "Couldn't upload the files.")
    } finally {
      uploading.value = 0
    }
  }

  async function act(path: string, ids: number[], failure: string): Promise<string | null> {
    try {
      await api(path, { method: 'POST', body: { track_ids: ids } })
      return null
    } catch (error) {
      return message(error, failure)
    } finally {
      await load()
    }
  }

  /**
   * Save tag changes to Inbox songs: only the fields given change, and an
   * empty text or null number removes the tag. A job writes the files.
   */
  async function editTags(ids: number[], changes: TagChanges): Promise<string | null> {
    try {
      jobs.follow(
        await api<Job>('/inbox/edit', { method: 'POST', body: { track_ids: ids, changes } }),
      )
      return null
    } catch (error) {
      return message(error, "Couldn't save the changes.")
    }
  }

  /** Make a JPEG or PNG the cover of Inbox songs. A job writes the files. */
  async function setArtwork(ids: number[], image: File): Promise<string | null> {
    const form = new FormData()
    for (const id of ids) form.append('track_ids', String(id))
    form.append('image', image)
    try {
      jobs.follow(await api<Job>('/inbox/artwork', { method: 'POST', body: form }))
      return null
    } catch (error) {
      return error instanceof ApiError && error.status === 400
        ? error.message
        : message(error, "Couldn't save the cover.")
    }
  }

  function discard(ids: number[]): Promise<string | null> {
    return act('/inbox/discard', ids, "Couldn't discard the songs.")
  }

  function addToCollection(ids: number[]): Promise<string | null> {
    return act('/inbox/add-to-collection', ids, "Couldn't add the songs to the Collection.")
  }

  function reset(): void {
    albums.value = []
    count.value = 0
    uploading.value = 0
    importError.value = null
  }

  return {
    albums,
    count,
    uploading,
    importJob,
    importError,
    tagJobs,
    editTags,
    setArtwork,
    load,
    importFiles,
    discard,
    addToCollection,
    reset,
  }
})
