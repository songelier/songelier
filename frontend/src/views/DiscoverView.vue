<script setup lang="ts">
// Discover: Creative Commons music from the server's sources, such as Jamendo,
// to hear and download into my Inbox (ADR-0012). A download is a job on the
// server, followed by the jobs store, so it carries on if I leave the page.
import { Ban, Check, Download, ExternalLink } from '@lucide/vue'
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import PlayButton from '@/components/PlayButton.vue'
import ProgressRing from '@/components/ProgressRing.vue'
import SearchField from '@/components/SearchField.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import {
  type DiscoverAlbum,
  discoverCoverUrl,
  downloadAlbum,
  findAlbums,
  isDownloadOf,
  LICENCES,
  previewRows,
} from '@/discover'
import { listLength, songCount } from '@/music'
import { useFeaturesStore } from '@/stores/features'
import { type DownloadResult, isActive, type Job, useJobsStore } from '@/stores/jobs'
import { usePlayerStore } from '@/stores/player'

const features = useFeaturesStore()
const jobs = useJobsStore()
const player = usePlayerStore()

const search = ref('')
const genre = ref<string | null>(null)
const licences = ref<'any' | 'free'>('any')

const genres = ref<string[]>([])
const albums = ref<DiscoverAlbum[]>([])
const unavailable = ref<string[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const status = ref('')

// Only the latest answer counts, when typing outruns the server.
let asked = 0

async function find() {
  const mine = ++asked
  loading.value = true
  try {
    const found = await findAlbums(search.value.trim(), genre.value, licences.value === 'free')
    if (mine !== asked) return
    genres.value = found.genres
    albums.value = found.albums
    unavailable.value = found.unavailable
    error.value = null
  } catch {
    if (mine === asked) error.value = "Couldn't search just now. Try again in a moment."
  } finally {
    if (mine === asked) loading.value = false
  }
}

onMounted(find)
watch([genre, licences], find)
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(find, 250)
})

function key(album: DiscoverAlbum): string {
  return `${album.source}/${album.id}`
}

// --- Hearing an Album first -----------------------------------------------------

function canPlay(album: DiscoverAlbum): boolean {
  return album.songs.some((song) => song.playable)
}

function play(album: DiscoverAlbum) {
  const rows = previewRows(album)
  if (rows[0]) void player.playList(rows, rows[0].id, `${album.title} on ${album.source_name}`)
}

// --- Downloading ----------------------------------------------------------------

// Asked for, until the server has started the job.
const starting = ref(new Set<string>())

/** The latest download of an Album, running or finished. */
function downloadOf(album: DiscoverAlbum): Job | undefined {
  return jobs.jobs.filter((job) => isDownloadOf(job, album)).at(-1)
}

function downloading(album: DiscoverAlbum): boolean {
  return starting.value.has(key(album)) || isActive(downloadOf(album))
}

function downloaded(album: DiscoverAlbum): boolean {
  return downloadOf(album)?.status === 'done'
}

async function download(album: DiscoverAlbum) {
  starting.value = new Set(starting.value).add(key(album))
  try {
    jobs.follow(await downloadAlbum(album))
    status.value = `Downloading ${album.title} into your Inbox…`
  } catch (failure) {
    const why = failure instanceof Error ? failure.message : String(failure)
    status.value = `Couldn't download ${album.title}: ${why}`
  } finally {
    const now = new Set(starting.value)
    now.delete(key(album))
    starting.value = now
  }
}

// Say how a download ended, once.
watch(
  () => jobs.jobs.filter((job) => job.kind === 'discover' && !isActive(job)),
  (now, before = []) => {
    const known = new Set(before.map((job) => job.id))
    for (const job of now.filter((job) => !known.has(job.id))) {
      const result = job.result as DownloadResult | null
      const title = result?.title ?? 'The Album'
      if (job.status === 'failed') status.value = `Couldn't download ${title}: ${job.error}`
      else if (result) {
        const left = result.skipped.length
        status.value =
          `${title} is in your Inbox: ${songCount(result.added)}.` +
          (left ? ` ${songCount(left)} couldn't be downloaded.` : '')
      }
    }
  },
)

// --- Showing it -----------------------------------------------------------------

// Albums whose cover couldn't be shown, such as one without a cover.
const noCover = ref(new Set<string>())

function hideCover(album: DiscoverAlbum) {
  noCover.value = new Set(noCover.value).add(key(album))
}

function seconds(album: DiscoverAlbum): number {
  return album.songs.reduce((sum, song) => sum + song.seconds, 0)
}

const outOfReach = computed(() => {
  const names = unavailable.value
  if (!names.length) return ''
  const list = names.length === 1 ? names[0] : `${names.slice(0, -1).join(', ')} or ${names.at(-1)}`
  return `Couldn't reach ${list} just now, so there may be more. Try again later.`
})
</script>

<template>
  <div class="flex flex-col gap-6 pb-10">
    <div class="flex flex-wrap items-end gap-4">
      <div class="flex-1 phone:basis-full">
        <h1 class="font-display text-3xl leading-none font-bold tracking-tight">Discover</h1>
        <p class="mt-2 max-w-[60ch] text-sm text-muted">
          Music its artists share under Creative Commons licences. What you download goes into your
          <RouterLink :to="{ name: 'import' }" class="text-member underline">Inbox</RouterLink>, to
          check before it joins the Collection.
        </p>
      </div>
      <SegmentedControl
        v-if="features.discover"
        v-model="licences"
        label="Licences"
        :options="[
          { value: 'any', label: 'Any licence' },
          { value: 'free', label: 'Free for anything' },
        ]"
      />
    </div>

    <p v-if="!features.discover" class="text-muted">
      Discover isn't set up on this server. Whoever runs it can set it up with a Jamendo client id.
    </p>

    <template v-else>
      <div class="flex flex-col gap-3">
        <SearchField
          v-model="search"
          placeholder="Search artists, Albums and songs"
          class="max-w-[26rem]"
        />
        <div class="flex flex-wrap gap-2" role="group" aria-label="Genre">
          <button
            v-for="name in genres"
            :key="name"
            class="rounded-full border px-3 py-1 text-sm phone:min-h-11"
            :class="
              genre === name
                ? 'border-member bg-member text-on-member'
                : 'border-line bg-panel hover:bg-mist'
            "
            :aria-pressed="genre === name"
            @click="genre = genre === name ? null : name"
          >
            {{ name }}
          </button>
        </div>
        <p v-if="error" role="alert" class="text-sm text-danger">{{ error }}</p>
        <p v-if="outOfReach" class="text-sm text-warning">{{ outOfReach }}</p>
        <p role="status" class="min-h-5 text-sm text-muted">{{ status }}</p>
      </div>

      <ul
        v-if="albums.length"
        :aria-busy="loading"
        class="grid grid-cols-[repeat(auto-fill,minmax(190px,1fr))] gap-x-5 gap-y-7 phone:grid-cols-2 phone:gap-x-3"
      >
        <li v-for="album in albums" :key="key(album)" class="flex min-w-0 flex-col">
          <img
            v-if="!noCover.has(key(album))"
            :src="discoverCoverUrl(album)"
            :alt="`Cover of ${album.title} by ${album.artist}`"
            loading="lazy"
            class="aspect-square w-full rounded-md bg-mist object-cover"
            @error="hideCover(album)"
          />
          <div
            v-else
            class="grid aspect-square w-full place-items-center rounded-md bg-member-soft font-display text-4xl font-bold text-member"
            role="img"
            :aria-label="`${album.title} by ${album.artist}, no cover`"
          >
            {{ album.title.charAt(0) }}
          </div>
          <div class="mt-3 flex gap-2">
            <PlayButton v-if="canPlay(album)" :label="`Play ${album.title}`" @click="play(album)" />
            <span
              v-if="!album.downloadable"
              class="grid size-10 place-items-center rounded-full border border-line text-muted phone:size-11"
              role="img"
              :aria-label="`${album.title} can't be downloaded`"
              :title="`Its artist doesn't allow downloading ${album.title}`"
            >
              <Ban :size="18" aria-hidden="true" />
            </span>
            <span
              v-else-if="downloading(album)"
              class="grid size-10 place-items-center rounded-full border border-line phone:size-11"
              role="img"
              :aria-label="`Downloading ${album.title}`"
              :title="`Downloading ${album.title}`"
            >
              <ProgressRing
                :done="downloadOf(album)?.done ?? 0"
                :total="downloadOf(album)?.total ?? 0"
              />
            </span>
            <RouterLink
              v-else-if="downloaded(album)"
              :to="{ name: 'import' }"
              class="grid size-10 place-items-center rounded-full border border-line text-muted hover:bg-member-soft phone:size-11"
              :aria-label="`${album.title} is in my Inbox`"
              :title="`${album.title} is in my Inbox`"
            >
              <Check :size="18" :stroke-width="2.5" aria-hidden="true" />
            </RouterLink>
            <button
              v-else
              class="grid size-10 place-items-center rounded-full border border-line bg-panel text-member hover:bg-member-soft phone:size-11"
              :aria-label="`Download ${album.title} into my Inbox`"
              :title="`Download ${album.title} into my Inbox`"
              @click="download(album)"
            >
              <Download :size="18" :stroke-width="2.5" aria-hidden="true" />
            </button>
          </div>
          <div class="flex flex-col pt-2 text-sm leading-snug">
            <strong class="truncate" :title="album.title">{{ album.title }}</strong>
            <span class="truncate text-muted">{{ album.artist }}</span>
            <span class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
              <a
                v-for="licence in album.licences"
                :key="licence.name"
                :href="licence.url"
                target="_blank"
                rel="noopener noreferrer"
                class="rounded border px-1.5 font-bold"
                :class="licence.fully_free ? 'border-member text-member' : 'border-line'"
                :title="LICENCES[licence.name] ?? licence.name"
              >
                {{ licence.name }}
              </a>
              <span v-if="album.genre || album.year">
                {{ [album.genre, album.year].filter(Boolean).join(', ') }}
              </span>
            </span>
            <span class="mt-0.5 text-xs text-muted">
              {{ songCount(album.songs.length) }}, {{ listLength(seconds(album)) }} ·
              <a
                :href="album.page"
                target="_blank"
                rel="noopener noreferrer"
                class="inline-flex items-center gap-0.5 hover:text-member hover:underline"
                :title="`${album.title} on ${album.source_name}`"
              >
                {{ album.source_name }}
                <ExternalLink :size="11" aria-hidden="true" />
              </a>
            </span>
          </div>
        </li>
      </ul>
      <p v-else-if="!loading && !error" class="text-muted">
        Nothing found. Try another search or genre.
      </p>
    </template>
  </div>
</template>
