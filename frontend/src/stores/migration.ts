// Moving a music collection in from a folder on the Admin's computer. The scan
// runs here, so that it goes on while they use the rest of the app.
import { defineStore } from 'pinia'
import { markRaw, ref, shallowRef } from 'vue'

import { api, ApiError } from '@/api'
import { chooseFolder, mayRead, rememberedFolder, rememberFolder } from '@/migrate/folder'
import { scan, ScanError, type FileVersion, type Progress } from '@/migrate/scan'
import { UNREACHABLE } from './trackList'

export interface Migration {
  id: number
  folder: string
  started_by: string | null
  /** Only the Admin who started it can go on with it. */
  mine: boolean
  /** Whose Library the music goes into; null for nobody's. */
  member_id: number | null
  /** When the whole folder had been looked through; null until then. */
  scanned_at: string | null
  files: number
  library_file: FileVersion | null
  skip_folders: string[]
  skip_albums: string[]
}

export interface PlannedAlbum {
  key: string
  title: string
  artist: string
  songs: number
  size: number
  /** Why it is held back in the Inbox; empty when it goes straight in. */
  reasons: string[]
}

export interface PlannedFolder {
  path: string
  /** In it and the folders inside. */
  songs: number
}

export interface Plan {
  songs: number
  size: number
  albums: PlannedAlbum[]
  skipped_albums: PlannedAlbum[]
  folders: PlannedFolder[]
  left_behind: { reason: string; names: string[] }[]
  other_files: number
  tidied: { old: string; new: string; songs: number }[]
  genres_cleared: number
  years: { album: string; songs: number }[]
  /** Albums that were split, with the songs brought back into them. */
  joined: { album: string; songs: number }[]
  no_cover: number
  no_year: number
  /** What the library file knows; null without one. */
  history: {
    played: number
    rated: number
    marked: number
    playlists: string[]
    smart_playlists: string[]
  } | null
}

export type Choices = Partial<Pick<Migration, 'member_id' | 'skip_folders' | 'skip_albums'>>

function reason(error: unknown, fallback: string): string {
  if (error instanceof ScanError) return error.message
  if (error instanceof ApiError) return error.status >= 500 ? fallback : error.message
  return error instanceof TypeError ? UNREACHABLE : fallback
}

export const useMigrationStore = defineStore('migration', () => {
  const migration = ref<Migration | null>(null)
  const loaded = ref(false)
  const error = ref<string | null>(null)
  // Replaced as a whole, so Vue needn't follow every Album in it.
  const plan = shallowRef<Plan | null>(null)
  const progress = shallowRef<Progress | null>(null)
  /** When the reading began and how much was read before, for the time left. */
  const reading = shallowRef<{ since: number; from: number } | null>(null)
  /** Files that couldn't be reached in the latest scan. */
  const lost = ref(0)
  let folder: FileSystemDirectoryHandle | null = null
  let stopping: AbortController | null = null
  let planning = 0
  let choosing = Promise.resolve()

  async function load(): Promise<void> {
    // The scan knows better than the server meanwhile.
    if (progress.value) return
    try {
      const { migration: now } = await api<{ migration: Migration | null }>('/migrations/current')
      migration.value = now
      folder = now?.mine ? await rememberedFolder(now.id) : null
      if (now?.files) await loadPlan()
      else plan.value = null
      loaded.value = true
      error.value = null
    } catch (e) {
      error.value = reason(e, "Couldn't load the Migration.")
    }
  }

  async function loadPlan(): Promise<void> {
    if (!migration.value) return
    const asked = ++planning
    const made = await api<Plan>(`/migrations/${migration.value.id}/plan`)
    // Only the answer to the latest question counts.
    if (asked === planning) plan.value = markRaw(made)
  }

  /** Choose a folder and scan it. Called by a click, as the browser asks. */
  async function start(memberId: number | null): Promise<void> {
    error.value = null
    try {
      const chosen = await chooseFolder()
      if (!chosen) return
      migration.value = await api<Migration>('/migrations', {
        method: 'POST',
        body: { folder: chosen.name, member_id: memberId },
      })
      folder = chosen
      await rememberFolder({ migration: migration.value.id, folder: chosen })
    } catch (e) {
      error.value = reason(e, "Couldn't open the folder.")
      return
    }
    await runScan()
  }

  /** Go on with the scan, or look for changes. Called by a click. */
  async function scanAgain(): Promise<void> {
    const current = migration.value
    if (!current || progress.value) return
    error.value = null
    try {
      if (!folder || !(await mayRead(folder))) {
        const chosen = await chooseFolder()
        if (!chosen) return
        if (chosen.name !== current.folder) {
          error.value = `This Migration is of the folder "${current.folder}". Choose that one, or discard the scan and start again with another.`
          return
        }
        folder = chosen
        await rememberFolder({ migration: current.id, folder })
      }
    } catch (e) {
      error.value = reason(e, "Couldn't open the folder.")
      return
    }
    await runScan()
  }

  async function runScan(): Promise<void> {
    const current = migration.value!
    const run = new AbortController()
    stopping = run
    lost.value = 0
    reading.value = null
    progress.value = { step: 'listing', files: 0 }
    let problem: string | null = null
    try {
      lost.value = await scan(
        current,
        folder!,
        (now) => {
          if (run.signal.aborted) return
          if (now.step === 'reading' && !reading.value) {
            reading.value = { since: Date.now(), from: now.done }
          }
          progress.value = now
        },
        run.signal,
      )
    } catch (e) {
      if (!run.signal.aborted) problem = reason(e, "Couldn't finish the scan.")
    }
    // Logged out, or discarded, meanwhile.
    if (stopping !== run) return
    stopping = null
    progress.value = null
    await load()
    error.value ??= problem
  }

  /** What has been read is kept. */
  function stop(): void {
    stopping?.abort()
  }

  /** Change who it is for, or what comes along. Shown at once. */
  function choose(choices: Choices): Promise<void> {
    if (!migration.value) return Promise.resolve()
    migration.value = { ...migration.value, ...choices }
    const { id } = migration.value
    // One after the other, so that the latest choice is the one kept.
    choosing = choosing.then(async () => {
      try {
        await api(`/migrations/${id}`, { method: 'PATCH', body: choices })
        error.value = null
        if (choices.skip_albums || choices.skip_folders) await loadPlan()
      } catch (e) {
        const problem = reason(e, "Couldn't save that.")
        await load()
        error.value = problem
      }
    })
    return choosing
  }

  async function discard(): Promise<void> {
    if (!migration.value) return
    const { id, mine } = migration.value
    stop()
    try {
      await api(`/migrations/${id}`, { method: 'DELETE' })
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) {
        error.value = reason(e, "Couldn't discard the scan.")
        return
      }
    }
    if (mine) await rememberFolder(null)
    reset()
    await load()
  }

  function reset(): void {
    stop()
    stopping = null
    planning++
    folder = null
    migration.value = plan.value = progress.value = reading.value = null
    loaded.value = false
    lost.value = 0
    error.value = null
  }

  return {
    migration,
    loaded,
    error,
    plan,
    progress,
    reading,
    lost,
    load,
    start,
    scanAgain,
    stop,
    choose,
    discard,
    reset,
  }
})
