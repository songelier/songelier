// Editing the shared metadata of Collection songs. The edit runs
// as a job on the server; the jobs store follows it, and the lists reload
// when it's done (see App.vue).
import { api, ApiError, uploadRefusal } from '@/api'
import { inParts, MOST_IN_A_FORM } from '@/parts'
import type { TagChanges, Tags } from './inbox'
import { useJobsStore, type Job } from './jobs'

export type TaggedSong = Tags & { id: number }

function message(error: unknown, fallback: string): string {
  return error instanceof ApiError
    ? fallback
    : "Can't reach the server. Check that it's running, then try again."
}

/** Every editable tag of the songs, for the editor. */
export async function collectionTags(
  ids: number[],
): Promise<{ songs: TaggedSong[]; error: null } | { songs: null; error: string }> {
  try {
    const songs: TaggedSong[] = []
    for (const part of inParts(ids)) {
      const { tracks } = await api<{ tracks: TaggedSong[] }>('/collection/tags', {
        method: 'POST',
        body: { ids: part },
      })
      songs.push(...tracks)
    }
    return { songs, error: null }
  } catch (error) {
    return { songs: null, error: message(error, "Couldn't load the songs' tags.") }
  }
}

/** Make a JPEG or PNG the cover of Collection songs, for every Member. */
export async function setCollectionArtwork(ids: number[], image: File): Promise<string | null> {
  try {
    for (const part of inParts(ids, MOST_IN_A_FORM)) {
      const form = new FormData()
      for (const id of part) form.append('track_ids', String(id))
      form.append('image', image)
      useJobsStore().follow(await api<Job>('/collection/artwork', { method: 'POST', body: form }))
    }
    return null
  } catch (error) {
    return uploadRefusal(error) ?? message(error, "Couldn't save the cover.")
  }
}

/** Start saving tag changes to Collection songs, for every Member; the job
 * of the last part, for a big selection. */
export async function editCollection(
  ids: number[],
  changes: TagChanges,
): Promise<{ job: Job; error: null } | { job: null; error: string }> {
  try {
    let job: Job | null = null
    for (const part of inParts(ids)) {
      job = await api<Job>('/collection/edit', {
        method: 'POST',
        body: { track_ids: part, changes },
      })
      useJobsStore().follow(job)
    }
    return { job: job!, error: null }
  } catch (error) {
    return { job: null, error: message(error, "Couldn't save the changes.") }
  }
}
