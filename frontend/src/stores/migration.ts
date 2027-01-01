// Moving a music collection in from a folder on the Admin's computer. The scan
// and the sending run here, so that they go on while they use the rest of the
// app.
import { defineStore } from 'pinia'
import { markRaw, ref, shallowRef } from 'vue'

import { api, ApiError, uploadRefusal } from '@/api'
import { chooseFolder, mayRead, rememberedFolder, rememberFolder } from '@/migrate/folder'
import { FolderError, scan, type FileVersion, type Progress } from '@/migrate/scan'
import { sendSongs } from '@/migrate/send'
import { useInboxStore } from './inbox'
import { usePlaylistsStore } from './playlists'
import { UNREACHABLE } from './trackList'

/** How far the music has come, on the server. */
export interface Sending {
  albums: number
  albums_done: number
  songs: number
  /** Here, though the rest of the Album may not be. */
  songs_done: number
  size: number
  size_done: number
  /** Songs that don't come along after all. */
  problems: number
  /** Why an Album couldn't join the Collection, if one couldn't. */
  error: string | null
}

export interface Migration {
  id: number
  folder: string
  /** "scan" until the music is being sent. */
  status: 'scan' | 'upload' | 'stopping'
  sending: Sending | null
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
  /** Artists' names that stay as they are. */
  keep_names: string[]
}

export interface PlannedAlbum {
  key: string
  title: string
  artist: string
  /** Those to send. */
  songs: number
  /** Those that Songelier has already. */
  there: number
  /** Of those, the ones that still wait in an Inbox. */
  in_inbox: number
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
  /** Those with nothing to send: all of it is there already. */
  complete_albums: PlannedAlbum[]
  skipped_albums: PlannedAlbum[]
  folders: PlannedFolder[]
  left_behind: { reason: string; names: string[] }[]
  other_files: number
  tidied: { old: string; new: string; songs: number }[]
  /** Artists' names that are corrected, or would be if the Admin didn't keep them. */
  names: { old: string; new: string; songs: number; kept: boolean }[]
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

/** One that has ended. */
export interface FinishedMigration {
  id: number
  folder: string
  /** A round of the Watched folder, which the server brings in itself. */
  watched: boolean
  status: 'done' | 'stopped'
  finished_at: string
  started_by: string
  albums: number
  songs: number
}

export interface ArrivedAlbum {
  title: string
  artist: string
  songs: number
}

/** A song whose file a round of the Watched folder replaced, or would have. */
export interface ReplacedFile {
  song: string
  /** The new file, in the folder. */
  path: string
  /** Why it didn't replace the song's; null when it did. */
  reason: string | null
}

export interface Report {
  id: number
  folder: string
  /** A round of the Watched folder. */
  watched: boolean
  status: 'done' | 'stopped'
  started_at: string
  finished_at: string
  /** The plan as it was when the sending began. */
  plan: Plan
  outcome: {
    started_by: string
    /** Whose Library the music went into; null for nobody's. */
    member: string | null
    albums: ArrivedAlbum[]
    songs: number
    /** Albums that went into the Admin's Inbox. */
    held_back: ArrivedAlbum[]
    /** Albums that didn't come in, as it was stopped. */
    not_sent: ArrivedAlbum[]
    /** Stopped, and what had arrived was removed again. */
    removed: boolean
    /** Songs that were in the Collection already, and weren't sent. */
    there: number
    /** Of those, the ones whose file in the folder looks better. */
    better: { song: string; path: string; why: string }[]
    /** Songs that got the better file the Watched folder's program put in place of theirs. */
    replaced: ReplacedFile[]
    not_replaced: ReplacedFile[]
    problems: { song: string; reason: string }[]
    no_cover: string[]
    no_year: string[]
  }
  /** Held back, and still in the Admin's Inbox. */
  waiting: ArrivedAlbum[]
  /** What came of those in the library file. */
  playlists: {
    name: string
    /** Not when none of its songs came along. */
    made: boolean
    songs: number
    /** Songs still in the Inbox. */
    waiting: string[]
    left_out: string[]
  }[]
}

export type Choices = Partial<
  Pick<Migration, 'member_id' | 'skip_folders' | 'skip_albums' | 'keep_names'>
>

function reason(error: unknown, fallback: string): string {
  if (error instanceof FolderError) return error.message
  const refusal = uploadRefusal(error)
  if (refusal) return refusal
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
  /** Sending now: since when, how much had arrived then, and whether the
   * server can't be reached. Null when paused. */
  const sending = shallowRef<{ since: number; from: number; away: boolean } | null>(null)
  /** Between the click and the first song: a backup is made. */
  const starting = ref(false)
  const finished = shallowRef<FinishedMigration[]>([])
  /** The one that ended while the Admin was looking. */
  const justFinished = ref<number | null>(null)
  let folder: FileSystemDirectoryHandle | null = null
  let stopping: AbortController | null = null
  let planning = 0
  let choosing = Promise.resolve()

  async function load(): Promise<void> {
    // The scan knows better than the server meanwhile.
    if (progress.value) return
    try {
      await refresh()
      const now = migration.value
      if (!sending.value) folder = now?.mine ? await rememberedFolder(now.id) : null
      if (now?.files && now.status === 'scan') await loadPlan()
      else plan.value = null
      finished.value = (await api<{ migrations: FinishedMigration[] }>('/migrations')).migrations
      loaded.value = true
      error.value = null
    } catch (e) {
      error.value = reason(e, "Couldn't load the Migration.")
    }
  }

  async function refresh(): Promise<void> {
    const before = migration.value
    const answer = await api<{ migration: Migration | null }>('/migrations/current')
    migration.value = answer.migration
    if (before && before.status !== 'scan' && before.id !== answer.migration?.id) {
      justFinished.value = before.id
      if (before.mine) {
        await rememberFolder(null)
        // Where the Albums that were held back are now.
        void useInboxStore().load()
        void usePlaylistsStore().load()
      }
    }
  }

  /** See how far the music is, for the page to call now and then. */
  async function follow(): Promise<void> {
    const before = migration.value
    if (!before || before.status === 'scan' || starting.value) return
    try {
      await refresh()
    } catch {
      return // The sending tells when the server is away.
    }
    if (justFinished.value === before.id) await load()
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

  /** Get at the folder again, asking for it if the browser wants that. False
   * when it isn't there. */
  async function openFolder(current: Migration): Promise<boolean> {
    try {
      if (folder && (await mayRead(folder))) return true
      const chosen = await chooseFolder()
      if (!chosen) return false
      if (chosen.name !== current.folder) {
        const otherwise = current.status === 'scan' ? 'discard the scan' : 'stop it'
        error.value = `This Migration is of the folder "${current.folder}". Choose that one, or ${otherwise} and start again with another.`
        return false
      }
      folder = chosen
      await rememberFolder({ migration: current.id, folder })
      return true
    } catch (e) {
      error.value = reason(e, "Couldn't open the folder.")
      return false
    }
  }

  /** Go on with the scan, or look for changes. Called by a click. */
  async function scanAgain(): Promise<void> {
    if (!migration.value || progress.value) return
    error.value = null
    if (await openFolder(migration.value)) await runScan()
  }

  /** Send the music, or go on with it. Called by a click. */
  async function send(): Promise<void> {
    const current = migration.value
    if (!current || sending.value || starting.value) return
    error.value = null
    if (!(await openFolder(current))) return
    starting.value = true
    justFinished.value = null
    try {
      migration.value = await api<Migration>(`/migrations/${current.id}/upload`, {
        method: 'POST',
      })
      // It has become what is happening.
      planning++
      plan.value = null
    } catch (e) {
      error.value = reason(e, "Couldn't start sending the music.")
      return
    } finally {
      starting.value = false
    }
    const run = new AbortController()
    stopping = run
    const now = { since: Date.now(), from: migration.value.sending!.size_done }
    sending.value = { ...now, away: false }
    let problem: string | null = null
    try {
      const onAway = (away: boolean) => {
        if (stopping === run) sending.value = { ...now, away }
      }
      await sendSongs(current.id, folder!, onAway, run.signal)
    } catch (e) {
      if (!run.signal.aborted) problem = reason(e, "Couldn't send the music.")
    }
    if (stopping !== run) return
    stopping = null
    sending.value = null
    await load()
    // Stopped by another Admin, for example: the report tells more.
    if (migration.value?.id === current.id) error.value ??= problem
  }

  /** End the Migration early. */
  async function end(keep: boolean): Promise<void> {
    if (!migration.value) return
    stop()
    try {
      const body = { keep }
      const { id } = migration.value
      migration.value = await api<Migration>(`/migrations/${id}/stop`, { method: 'POST', body })
      error.value = null
    } catch (e) {
      const problem = reason(e, "Couldn't stop the Migration.")
      await load()
      if (migration.value) error.value ??= problem
    }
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

  /** Stop scanning or sending. What has been read or has arrived is kept. */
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
        const saved = await api<Migration>(`/migrations/${id}`, { method: 'PATCH', body: choices })
        error.value = null
        // Albums that are left out are known by their artist, among others.
        if (choices.keep_names && migration.value) {
          migration.value = { ...migration.value, skip_albums: saved.skip_albums }
        }
        if (choices.skip_albums || choices.skip_folders || choices.keep_names) await loadPlan()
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
    migration.value = plan.value = progress.value = reading.value = sending.value = null
    justFinished.value = null
    finished.value = []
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
    sending,
    starting,
    finished,
    justFinished,
    load,
    follow,
    start,
    scanAgain,
    send,
    end,
    stop,
    choose,
    discard,
    reset,
  }
})
