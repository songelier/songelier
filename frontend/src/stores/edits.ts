// Editing the shared metadata of Collection songs (ticket 15). The edit runs
// as a job on the server; the jobs store follows it, and the lists reload
// when it's done (see App.vue).
import { api, ApiError } from '@/api'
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
    const { tracks } = await api<{ tracks: TaggedSong[] }>('/collection/tags', {
      method: 'POST',
      body: { ids },
    })
    return { songs: tracks, error: null }
  } catch (error) {
    return { songs: null, error: message(error, "Couldn't load the songs' tags.") }
  }
}

/** Make a JPEG or PNG the cover of Collection songs, for every Member. */
export async function setCollectionArtwork(ids: number[], image: File): Promise<string | null> {
  const form = new FormData()
  for (const id of ids) form.append('track_ids', String(id))
  form.append('image', image)
  try {
    useJobsStore().follow(await api<Job>('/collection/artwork', { method: 'POST', body: form }))
    return null
  } catch (error) {
    return error instanceof ApiError && error.status === 400
      ? error.message
      : message(error, "Couldn't save the cover.")
  }
}

/** Start saving tag changes to Collection songs, for every Member. */
export async function editCollection(
  ids: number[],
  changes: TagChanges,
): Promise<{ job: Job; error: null } | { job: null; error: string }> {
  try {
    const job = await api<Job>('/collection/edit', {
      method: 'POST',
      body: { track_ids: ids, changes },
    })
    useJobsStore().follow(job)
    return { job, error: null }
  } catch (error) {
    return { job: null, error: message(error, "Couldn't save the changes.") }
  }
}
