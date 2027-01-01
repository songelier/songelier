// Downloading from Discover into my Inbox, a whole Album or one of its songs,
// as both Discover's pages show it. A download is a job on the server,
// followed by the jobs store, so it carries on if I leave the page.

import { ref, watch } from 'vue'

import { type DiscoverAlbum, type DiscoverSong, download, isDownloadOf } from '@/discover'
import { songCount } from '@/music'
import { type DownloadResult, isActive, type Job, useJobsStore } from '@/stores/jobs'

/** Where a download stands: not allowed by its artist, ready to start,
 * running, or done. */
export type DownloadState = 'refused' | 'ready' | 'downloading' | 'done'

/** What a finished download says, once. */
function outcome(job: Job): string {
  const result = job.result as DownloadResult | null
  const title = result?.title ?? 'The Album'
  if (job.status === 'failed') return `Couldn't download ${title}: ${job.error}`
  if (!result) return ''
  if (result.song) {
    if (result.added) return `${title} is in your Inbox.`
    return `Couldn't download ${title}: ${result.skipped[0]?.reason ?? 'it was left out.'}`
  }
  const left = result.skipped.length
  return (
    `${title} is in your Inbox: ${songCount(result.added)}.` +
    (left ? ` ${songCount(left)} couldn't be downloaded.` : '')
  )
}

export function useDiscoverDownloads() {
  const jobs = useJobsStore()
  /** What the page says about downloads: started, done or failed. */
  const status = ref('')
  // Asked for, until the server has started the job.
  const starting = ref(new Set<string>())

  const key = (album: DiscoverAlbum, song?: DiscoverSong) =>
    `${album.source}/${album.id}` + (song ? `/${song.id}` : '')

  /** The latest download of an Album, or of a song, running or finished. */
  function jobOf(album: DiscoverAlbum, song?: DiscoverSong): Job | undefined {
    return jobs.jobs.filter((job) => isDownloadOf(job, album, song)).at(-1)
  }

  function stateOf(album: DiscoverAlbum, song?: DiscoverSong): DownloadState {
    if (!(song ? song.downloadable : album.downloadable)) return 'refused'
    const job = jobOf(album, song)
    if (starting.value.has(key(album, song)) || isActive(job)) return 'downloading'
    return job?.status === 'done' ? 'done' : 'ready'
  }

  async function start(album: DiscoverAlbum, song?: DiscoverSong) {
    const title = song?.title ?? album.title
    starting.value = new Set(starting.value).add(key(album, song))
    try {
      jobs.follow(await download(album, song))
      status.value = `Downloading ${title} into your Inbox…`
    } catch (failure) {
      const why = failure instanceof Error ? failure.message : String(failure)
      status.value = `Couldn't download ${title}: ${why}`
    } finally {
      const now = new Set(starting.value)
      now.delete(key(album, song))
      starting.value = now
    }
  }

  // Say how a download ended, once.
  watch(
    () => jobs.jobs.filter((job) => job.kind === 'discover' && !isActive(job)),
    (now, before = []) => {
      const known = new Set(before.map((job) => job.id))
      for (const job of now.filter((job) => !known.has(job.id))) {
        status.value = outcome(job) || status.value
      }
    },
  )

  return { status, jobOf, stateOf, start }
}
