<script lang="ts">
import type { DiscoverAlbum, DiscoverSource } from '@/discover'

// The page as it was left, to come back to with Back from an Album.
let left:
  | {
      search: string
      genre: string | null
      licences: 'any' | 'free'
      sources: DiscoverSource[]
      genres: string[]
      albums: DiscoverAlbum[]
      unavailable: string[]
    }
  | undefined
</script>

<script setup lang="ts">
// Discover: music from the server's sources, such as Creative Commons music on
// Jamendo, to hear and download into my Inbox (ADR-0013). An Album opens on a
// page of its own, with its songs (DiscoverAlbumView.vue).
import { ExternalLink } from '@lucide/vue'
import { computed, onBeforeUnmount, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import DiscoverCover from '@/components/DiscoverCover.vue'
import DownloadButton from '@/components/DownloadButton.vue'
import PlayButton from '@/components/PlayButton.vue'
import SearchField from '@/components/SearchField.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { discoverAlbumRoute, findAlbums, LICENCES, previewRows } from '@/discover'
import { useDiscoverDownloads } from '@/discoverDownloads'
import { cameBack, useKeepPlace } from '@/keepPlace'
import { listLength, songCount } from '@/music'
import { useFeaturesStore } from '@/stores/features'
import { usePlayerStore } from '@/stores/player'

const features = useFeaturesStore()
const player = usePlayerStore()
const route = useRoute()
const downloads = useDiscoverDownloads()
const { status } = downloads

const back = cameBack(route.fullPath) ? left : undefined
// An artist's name, from one of their Albums.
const asked = typeof route.query.search === 'string' ? route.query.search : ''
const search = ref(back?.search ?? asked)
const genre = ref<string | null>(back?.genre ?? null)
const licences = ref<'any' | 'free'>(back?.licences ?? 'any')

const sources = ref<DiscoverSource[]>(back?.sources ?? [])
const genres = ref<string[]>(back?.genres ?? [])
const albums = ref<DiscoverAlbum[]>(back?.albums ?? [])
const unavailable = ref<string[]>(back?.unavailable ?? [])
const loading = ref(!back)
const error = ref<string | null>(null)

const page = useTemplateRef<HTMLElement>('page')
useKeepPlace(() => page.value?.closest('main'))
onBeforeUnmount(() => {
  left = {
    search: search.value,
    genre: genre.value,
    licences: licences.value,
    sources: sources.value,
    genres: genres.value,
    albums: albums.value,
    unavailable: unavailable.value,
  }
})

// Only the latest answer counts, when typing outruns the server.
let latest = 0

async function find() {
  const mine = ++latest
  loading.value = true
  try {
    const found = await findAlbums(search.value.trim(), genre.value, licences.value === 'free')
    if (mine !== latest) return
    sources.value = found.sources
    genres.value = found.genres
    albums.value = found.albums
    unavailable.value = found.unavailable
    error.value = null
  } catch {
    if (mine === latest) error.value = "Couldn't search just now. Try again in a moment."
  } finally {
    if (mine === latest) loading.value = false
  }
}

if (!back) void find()
watch([genre, licences], find)
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(find, 250)
})

function key(album: DiscoverAlbum): string {
  return `${album.source}/${album.id}`
}

function canPlay(album: DiscoverAlbum): boolean {
  return album.songs.some((song) => song.playable)
}

function play(album: DiscoverAlbum) {
  const rows = previewRows(album)
  if (rows[0]) void player.playList(rows, rows[0].id, `${album.title} on ${album.source_name}`)
}

function seconds(album: DiscoverAlbum): number {
  return album.songs.reduce((sum, song) => sum + song.seconds, 0)
}

function listed(names: string[], last: string): string {
  return names.length < 2
    ? (names[0] ?? '')
    : `${names.slice(0, -1).join(', ')} ${last} ${names.at(-1)}`
}

// Sources without licences (ADR-0014) are named, as their music isn't
// shared under Creative Commons.
const whence = computed(() =>
  sources.value.every((source) => source.licensed)
    ? 'Music its artists share under Creative Commons licences.'
    : `Music from ${listed(
        sources.value.map((source) => source.name),
        'and',
      )}, with its licence where its artists share it under one.`,
)

const outOfReach = computed(() => {
  const names = unavailable.value
  if (!names.length) return ''
  return `Couldn't reach ${listed(names, 'or')} just now, so there may be more. Try again later.`
})
</script>

<template>
  <div ref="page" class="flex flex-col gap-6 pb-10">
    <div class="flex flex-wrap items-end gap-4">
      <div class="flex-1 phone:basis-full">
        <h1 class="font-display text-3xl leading-none font-bold tracking-tight">Discover</h1>
        <p class="mt-2 max-w-[60ch] text-sm text-muted">
          {{ whence }} What you download goes into your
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
          <RouterLink
            :to="discoverAlbumRoute(album)"
            class="block rounded-md hover:opacity-90"
            tabindex="-1"
            aria-hidden="true"
          >
            <DiscoverCover :album="album" />
          </RouterLink>
          <div class="mt-3 flex gap-2">
            <PlayButton v-if="canPlay(album)" :label="`Play ${album.title}`" @click="play(album)" />
            <DownloadButton
              :state="downloads.stateOf(album)"
              :name="album.title"
              :job="downloads.jobOf(album)"
              @download="downloads.start(album)"
            />
          </div>
          <div class="flex flex-col pt-2 text-sm leading-snug">
            <RouterLink
              :to="discoverAlbumRoute(album)"
              class="truncate font-bold hover:text-member hover:underline"
              :title="album.title"
            >
              {{ album.title }}
            </RouterLink>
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
