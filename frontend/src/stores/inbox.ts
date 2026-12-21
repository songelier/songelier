import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'

import { api, ApiError, uploadRefusal } from '@/api'
import type { SongRow } from '@/music'
import { inParts, MOST_IN_A_FORM } from '@/parts'
import { isActive, useJobsStore, type Job } from './jobs'
import { songsDiscarded } from './songChanges'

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

/** An Inbox song as the player shows it. A song without a title shows its
 * file's name, as in the Inbox. */
export function inboxSongRow(track: InboxTrack): SongRow {
  return {
    id: String(track.id),
    title: track.title || track.source_name,
    artist: track.artist,
    album: track.album,
    year: track.year,
    discNumber: track.disc_number,
    trackNumber: track.track_number,
    seconds: track.seconds,
    rating: 0,
    plays: 0,
    hasArtwork: track.has_artwork,
    inInbox: true,
  }
}

export interface InboxAlbum {
  album: string
  artist: string
  compilation: boolean
  /** By a Migration, for the Admin who ran it to put right. */
  held_back: boolean
  /** Whose Library a held-back one goes into; null for nobody's. */
  for_member: string | null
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

/** Jobs that change what's in the Inbox. */
const INBOX_JOBS = ['import', 'edit_tags', 'set_artwork', 'add_to_collection', 'discover']

const UNREACHABLE = "Can't reach the server. Check that it's running, then try again."

function message(error: unknown, fallback: string): string {
  if (!(error instanceof ApiError)) return UNREACHABLE
  // 409: the songs are being added to the Collection already.
  return error.status === 409 ? error.message : fallback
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
  /** Songs being added to the Collection, newest last, and which they are:
   * they stay in the Inbox until the job has moved their files. */
  const addJobs = computed(() => jobs.jobs.filter((job) => job.kind === 'add_to_collection'))
  const idsOfAddJob = ref<Record<number, number[]>>({})
  const adding = computed(
    () => new Set(addJobs.value.filter(isActive).flatMap((job) => idsOfAddJob.value[job.id] ?? [])),
  )
  // Reload as Imports land songs, edits are saved and songs are added, so the
  // Inbox and the sidebar count keep up.
  watch(
    () =>
      jobs.jobs
        .filter((job) => INBOX_JOBS.includes(job.kind))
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
      importError.value = uploadRefusal(error) ?? message(error, "Couldn't upload the files.")
    } finally {
      uploading.value = 0
    }
  }

  /**
   * Save tag changes to Inbox songs: only the fields given change, and an
   * empty text or null number removes the tag. A job writes the files.
   */
  async function editTags(ids: number[], changes: TagChanges): Promise<string | null> {
    try {
      for (const part of inParts(ids)) {
        const body = { track_ids: part, changes }
        jobs.follow(await api<Job>('/inbox/edit', { method: 'POST', body }))
      }
      return null
    } catch (error) {
      return message(error, "Couldn't save the changes.")
    }
  }

  /** Make a JPEG or PNG the cover of Inbox songs. A job writes the files. */
  async function setArtwork(ids: number[], image: File): Promise<string | null> {
    try {
      for (const part of inParts(ids, MOST_IN_A_FORM)) {
        const form = new FormData()
        for (const id of part) form.append('track_ids', String(id))
        form.append('image', image)
        jobs.follow(await api<Job>('/inbox/artwork', { method: 'POST', body: form }))
      }
      return null
    } catch (error) {
      return uploadRefusal(error) ?? message(error, "Couldn't save the cover.")
    }
  }

  async function discard(ids: number[]): Promise<string | null> {
    try {
      for (const part of inParts(ids)) {
        await api('/inbox/discard', { method: 'POST', body: { track_ids: part } })
        songsDiscarded(part)
      }
      return null
    } catch (error) {
      return message(error, "Couldn't discard the songs.")
    } finally {
      await load()
    }
  }

  /** Start adding songs to the Collection. A job moves their files. */
  async function addToCollection(ids: number[]): Promise<string | null> {
    try {
      for (const part of inParts(ids)) {
        const job = await api<Job>('/inbox/add-to-collection', {
          method: 'POST',
          body: { track_ids: part },
        })
        idsOfAddJob.value[job.id] = part
        jobs.follow(job)
      }
      return null
    } catch (error) {
      await load()
      return message(error, "Couldn't add the songs to the Collection.")
    }
  }

  function reset(): void {
    albums.value = []
    count.value = 0
    uploading.value = 0
    importError.value = null
    idsOfAddJob.value = {}
  }

  return {
    albums,
    count,
    uploading,
    importJob,
    importError,
    tagJobs,
    addJobs,
    adding,
    editTags,
    setArtwork,
    load,
    importFiles,
    discard,
    addToCollection,
    reset,
  }
})
