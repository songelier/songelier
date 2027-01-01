import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import type { RouteLocationRaw } from 'vue-router'

import { api } from '@/api'
import { discoverAlbumRoute } from '@/discover'

/** A background job on the server, such as an Import. */
export interface Job<Result = unknown> {
  id: number
  kind: string
  status: 'queued' | 'running' | 'done' | 'failed'
  done: number
  total: number
  result: Result | null
  error: string | null
}

/** How often running jobs are checked on. The first look comes sooner: a
 * small Import is often done by then. */
export const POLL_MS = 1000
export const FIRST_POLL_MS = 250

export function isActive(job: Job | null | undefined): boolean {
  return job?.status === 'queued' || job?.status === 'running'
}

function songs(n: number): string {
  return `${n} ${n === 1 ? 'song' : 'songs'}`
}

/** What a running job is doing, in words: "Importing 18 of 40 songs". */
export function describeJob(job: Job): string {
  if (job.kind === 'import') {
    if (job.status === 'queued') return 'Waiting to start an Import'
    if (!job.total) return 'Unpacking'
    return `Importing ${Math.min(job.done + 1, job.total)} of ${songs(job.total)}`
  }
  if (job.kind === 'edit_tags' || job.kind === 'edit_collection') {
    if (job.status === 'queued') return 'Waiting to save tags'
    return `Saving tags for ${Math.min(job.done + 1, job.total || 1)} of ${songs(job.total || 1)}`
  }
  if (job.kind === 'set_artwork') {
    if (job.status === 'queued') return 'Waiting to save the cover'
    return `Saving the cover for ${Math.min(job.done + 1, job.total || 1)} of ${songs(job.total || 1)}`
  }
  if (job.kind === 'add_to_collection') {
    if (job.status === 'queued') return 'Waiting to add songs to the Collection'
    return `Adding ${Math.min(job.done + 1, job.total || 1)} of ${songs(job.total || 1)} to the Collection`
  }
  if (job.kind === 'discover') {
    const result = job.result as DownloadResult | null
    const title = result?.title ?? 'an Album'
    if (job.status === 'queued') return `Waiting to download ${title}`
    if (!result?.fetched) {
      if (!job.total || result?.song) return `Downloading ${title}`
      return `Downloading ${Math.min(job.done + 1, job.total)} of ${songs(job.total)} of ${title}`
    }
    return `Putting ${title} in your Inbox`
  }
  return job.status === 'queued' ? 'Waiting to start' : 'Working'
}

/** What a download from Discover says, besides an Import's result. */
export interface DownloadResult {
  source: string
  album: string
  /** The one song downloaded, if not the whole Album. */
  song?: string
  /** The Album's, or that song's. */
  title: string
  /** The songs are fetched; then they are Imported. */
  fetched: boolean
  added: number
  skipped: { name: string; reason: string }[]
}

/** Where the Member sees a job's work and result. */
export function jobRoute(job: Job): RouteLocationRaw | null {
  if (job.kind === 'discover') {
    const result = job.result as DownloadResult | null
    return result
      ? discoverAlbumRoute({ source: result.source, id: result.album })
      : { name: 'discover' }
  }
  return ['import', 'edit_tags', 'add_to_collection'].includes(job.kind) ? { name: 'import' } : null
}

/**
 * The logged-in Member's background jobs, followed until they finish: those
 * started here, and those already running when the app opens (such as an
 * Import that was running when the page reloaded).
 */
export const useJobsStore = defineStore('jobs', () => {
  /** Jobs followed since login, oldest first, finished ones included. */
  const jobs = ref<Job[]>([])
  const active = computed(() => jobs.value.filter(isActive))
  let polling = false
  // Bumped on reset, so answers about the previous Member's jobs are dropped.
  let generation = 0

  function put(job: Job): void {
    const index = jobs.value.findIndex((j) => j.id === job.id)
    if (index >= 0) jobs.value[index] = job
    else jobs.value = [...jobs.value, job].sort((a, b) => a.id - b.id)
  }

  /** Follow a job until it finishes. */
  function follow(job: Job): void {
    put(job)
    void poll()
  }

  /** Follow the Member's jobs that are already running on the server. */
  async function resume(): Promise<void> {
    const asked = generation
    try {
      const { jobs: running } = await api<{ jobs: Job[] }>('/jobs?active=true')
      if (asked !== generation) return
      running.forEach(put)
    } catch {
      return
    }
    void poll()
  }

  async function poll(): Promise<void> {
    if (polling) return
    polling = true
    const started = generation
    let wait = FIRST_POLL_MS
    try {
      while (started === generation && active.value.length) {
        await new Promise((resolve) => setTimeout(resolve, wait))
        wait = POLL_MS
        for (const job of active.value) {
          try {
            const latest = await api<Job>(`/jobs/${job.id}`)
            if (started === generation) put(latest)
          } catch {
            // Try again on the next round.
          }
        }
      }
    } finally {
      polling = false
    }
    // Someone else logged in meanwhile and has jobs of their own to follow.
    if (started !== generation && active.value.length) void poll()
  }

  function reset(): void {
    generation += 1
    jobs.value = []
  }

  return { jobs, active, follow, resume, reset }
})
