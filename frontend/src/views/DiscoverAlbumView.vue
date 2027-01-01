<script setup lang="ts">
// One Album Discover found, laid out as an Album of my own is (AlbumBlocks,
// and PhoneAlbum on a phone): the cover with Play and Download, what it is and
// its licences, and its songs, each to hear first and to download into my
// Inbox by itself.
import { ExternalLink, Play, Volume2 } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import BrowseFrame from '@/components/BrowseFrame.vue'
import DiscoverCover from '@/components/DiscoverCover.vue'
import DownloadButton from '@/components/DownloadButton.vue'
import PlayButton from '@/components/PlayButton.vue'
import {
  type DiscoverAlbum,
  type DiscoverSong,
  findAlbum,
  LICENCES,
  previewId,
  previewRows,
} from '@/discover'
import { useDiscoverDownloads } from '@/discoverDownloads'
import { formatDuration, listLength, songCount } from '@/music'
import { isPhone } from '@/phone'
import { useFeaturesStore } from '@/stores/features'
import { usePlayerStore } from '@/stores/player'

const props = defineProps<{ source: string; albumId: string }>()
const features = useFeaturesStore()
const player = usePlayerStore()
const downloads = useDiscoverDownloads()
const { status } = downloads

const album = ref<DiscoverAlbum>()
const error = ref<string | null>(null)

watch(
  () => [props.source, props.albumId],
  async ([source, id]) => {
    error.value = null
    try {
      album.value = await findAlbum(source!, id!)
    } catch (failure) {
      album.value = undefined
      error.value = failure instanceof Error ? failure.message : String(failure)
    }
  },
  { immediate: true },
)

const length = computed(() => {
  const songs = album.value?.songs ?? []
  const seconds = songs.reduce((sum, song) => sum + song.seconds, 0)
  return `${songCount(songs.length)}, ${listLength(seconds)}`
})
const year = computed(() => [album.value?.genre, album.value?.year].filter(Boolean).join(', '))

// Its songs by disc; only an Album with several says which.
const discs = computed(() => {
  const songs = album.value?.songs ?? []
  const numbers = [...new Set(songs.map((song) => song.disc))]
  return numbers.map((disc) => ({
    disc,
    label: numbers.length > 1 ? `Disc ${disc}` : '',
    songs: songs.filter((song) => song.disc === disc),
  }))
})

// Several licences are shown on each song; one only once, for the Album.
const mixed = computed(() => (album.value?.licences.length ?? 0) > 1)
const playable = computed(() => !!album.value?.songs.some((song) => song.playable))

function play(from?: DiscoverSong) {
  const a = album.value
  if (!a) return
  const rows = previewRows(a)
  const first = from ? previewId(a, from) : rows[0]?.id
  if (first) void player.playList(rows, first, `${a.title} on ${a.source_name}`)
}

const playingId = computed(() => player.current?.id)
const playing = (song: DiscoverSong) =>
  !!album.value && playingId.value === previewId(album.value, song)
</script>

<template>
  <BrowseFrame
    part
    :list="{ route: 'discover', name: 'Discover' }"
    :empty="!album"
    :has-more="false"
    :status="length"
  >
    <template #heading>
      <h1
        class="flex-1 font-display text-3xl leading-none font-bold tracking-tight phone:leading-11"
      >
        Discover
      </h1>
    </template>

    <template #empty>
      <p v-if="!features.discover" class="text-muted">Discover isn't set up on this server.</p>
      <p v-else-if="error" role="alert" class="text-danger">{{ error }}</p>
    </template>

    <template #footer>
      <p role="status" class="flex-1 text-center text-muted">{{ status || length }}</p>
    </template>

    <template v-if="album">
      <!-- On a phone: as PhoneAlbum. -->
      <article v-if="isPhone" :aria-label="`${album.title} by ${album.artist}`">
        <div class="flex items-center gap-4 p-4">
          <div class="size-32 shrink-0 shadow-sm">
            <DiscoverCover :album="album" />
          </div>
          <div class="min-w-0 flex-1">
            <h1 class="line-clamp-3 font-display text-xl leading-tight font-bold break-words">
              {{ album.title }}
            </h1>
            <RouterLink
              :to="{ name: 'discover', query: { search: album.artist } }"
              class="flex min-h-11 items-center break-words text-member"
              >{{ album.artist }}</RouterLink
            >
            <p v-if="year" class="text-sm leading-snug text-muted">{{ year }}</p>
            <p class="text-sm leading-snug text-muted">{{ length }}</p>
          </div>
        </div>
        <div class="flex items-center gap-2 border-b border-line px-4 pb-4">
          <PlayButton v-if="playable" :label="`Play ${album.title}`" @click="play()" />
          <DownloadButton
            :state="downloads.stateOf(album)"
            :name="album.title"
            :job="downloads.jobOf(album)"
            @download="downloads.start(album)"
          />
          <span class="ml-auto flex flex-col items-end gap-1 text-xs text-muted">
            <span class="flex gap-1.5">
              <a
                v-for="licence in album.licences"
                :key="licence.name"
                :href="licence.url"
                target="_blank"
                rel="noopener noreferrer"
                class="rounded border px-1.5 font-bold"
                :class="licence.fully_free ? 'border-member text-member' : 'border-line'"
                :title="LICENCES[licence.name] ?? licence.name"
                >{{ licence.name }}</a
              >
            </span>
            <a
              :href="album.page"
              target="_blank"
              rel="noopener noreferrer"
              class="inline-flex items-center gap-0.5"
              >On {{ album.source_name }} <ExternalLink :size="11" aria-hidden="true"
            /></a>
          </span>
        </div>
        <ul :aria-label="`Songs of ${album.title}`">
          <template v-for="part in discs" :key="part.disc">
            <li
              v-if="part.label"
              class="border-b border-line px-4 pt-4 pb-1.5 text-sm font-bold text-muted"
            >
              {{ part.label }}
            </li>
            <li
              v-for="song in part.songs"
              :key="song.id"
              class="flex items-center border-b border-line pr-1 last:border-b-0"
            >
              <button
                class="flex min-h-14 min-w-0 flex-1 items-center gap-3 py-2 pl-4 text-left active:bg-mist disabled:text-muted"
                :disabled="!song.playable"
                :aria-label="song.playable ? `Play ${song.title}` : `${song.title} can't be heard`"
                @click="play(song)"
              >
                <span class="w-6 shrink-0 text-center text-sm text-muted tabular-nums">{{
                  song.number || ''
                }}</span>
                <span class="min-w-0 flex-1 leading-snug">
                  <span
                    class="flex items-center gap-1.5"
                    :class="{ 'font-bold text-member': playing(song) }"
                  >
                    <Volume2 v-if="playing(song)" :size="15" aria-hidden="true" class="shrink-0" />
                    <span class="truncate">{{ song.title }}</span>
                  </span>
                  <span v-if="mixed" class="block truncate text-sm text-muted">{{
                    song.licence?.name
                  }}</span>
                </span>
                <span class="shrink-0 text-[13px] text-muted tabular-nums">
                  {{ formatDuration(song.seconds) }}
                </span>
              </button>
              <DownloadButton
                small
                :state="downloads.stateOf(album, song)"
                :name="song.title"
                :job="downloads.jobOf(album, song)"
                @download="downloads.start(album, song)"
              />
            </li>
          </template>
        </ul>
      </article>

      <!-- Elsewhere: as AlbumBlocks shows one Album. -->
      <article
        v-else
        class="grid grid-cols-[minmax(120px,200px)_1fr] gap-6 px-5 py-6"
        :aria-label="`${album.title} by ${album.artist}`"
      >
        <div class="sticky top-4 self-start">
          <!-- Clicking the cover plays the Album; pointing at it shows a Play.
               For the mouse only: the Play button below does the same. -->
          <div
            class="group relative overflow-hidden rounded-md shadow-sm"
            :class="{ 'cursor-pointer': playable }"
            @click="play()"
          >
            <DiscoverCover :album="album" />
            <div
              v-if="playable"
              class="absolute inset-0 grid place-items-center bg-black/25 opacity-0 transition-opacity group-hover:opacity-100"
              aria-hidden="true"
            >
              <span
                class="grid size-14 place-items-center rounded-full bg-member text-on-member shadow-lg"
              >
                <Play :size="26" fill="currentColor" class="translate-x-0.5" />
              </span>
            </div>
          </div>
          <div class="mt-3 flex gap-2">
            <PlayButton v-if="playable" :label="`Play ${album.title}`" @click="play()" />
            <DownloadButton
              :state="downloads.stateOf(album)"
              :name="album.title"
              :job="downloads.jobOf(album)"
              @download="downloads.start(album)"
            />
          </div>
          <p class="mt-3 leading-snug">
            <RouterLink
              :to="{ name: 'discover', query: { search: album.artist } }"
              class="text-member underline-offset-2 hover:underline"
              :title="`More by ${album.artist}`"
              >{{ album.artist }}</RouterLink
            >
          </p>
          <p v-if="year" class="text-sm leading-snug text-muted">{{ year }}</p>
          <p class="text-sm leading-snug text-muted">{{ length }}</p>
          <p class="mt-3 flex flex-wrap gap-1.5 text-xs text-muted">
            <a
              v-for="licence in album.licences"
              :key="licence.name"
              :href="licence.url"
              target="_blank"
              rel="noopener noreferrer"
              class="rounded border px-1.5 font-bold"
              :class="licence.fully_free ? 'border-member text-member' : 'border-line'"
              :title="LICENCES[licence.name] ?? licence.name"
              >{{ licence.name }}</a
            >
          </p>
          <p class="mt-1 text-sm leading-snug text-muted">
            <a
              :href="album.page"
              target="_blank"
              rel="noopener noreferrer"
              class="inline-flex items-center gap-0.5 hover:text-member hover:underline"
              :title="`${album.title} on ${album.source_name}`"
              >On {{ album.source_name }} <ExternalLink :size="12" aria-hidden="true"
            /></a>
          </p>
        </div>

        <div class="min-w-0">
          <header class="mb-2">
            <h2 class="font-display text-xl leading-tight font-bold tracking-tight">
              {{ album.title }}
            </h2>
          </header>
          <table
            class="song-rows w-full table-fixed border-collapse text-sm select-none"
            :aria-label="`Songs of ${album.title}`"
          >
            <colgroup>
              <col class="w-8" />
              <col class="w-12" />
              <col />
              <col v-if="mixed" class="w-32" />
              <col class="w-16" />
              <col class="w-10" />
            </colgroup>
            <template v-for="part in discs" :key="part.disc">
              <tbody v-if="part.label">
                <tr class="disc">
                  <th :colspan="mixed ? 6 : 5">{{ part.label }}</th>
                </tr>
              </tbody>
              <tbody>
                <tr v-for="song in part.songs" :key="song.id" :class="{ playing: playing(song) }">
                  <td class="status">
                    <Volume2 v-if="playing(song)" :size="14" aria-label="Playing" />
                  </td>
                  <td class="numeric muted-cell">{{ song.number || '' }}</td>
                  <td class="title">
                    <button
                      class="block w-full truncate text-left disabled:text-muted"
                      :disabled="!song.playable"
                      :aria-label="
                        song.playable ? `Play ${song.title}` : `${song.title} can't be heard`
                      "
                      :title="song.title"
                      @click="play(song)"
                    >
                      {{ song.title }}
                    </button>
                  </td>
                  <td v-if="mixed" class="muted-cell">
                    <a
                      v-if="song.licence"
                      :href="song.licence.url"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="hover:text-member hover:underline"
                      :title="LICENCES[song.licence.name] ?? song.licence.name"
                      >{{ song.licence.name }}</a
                    >
                  </td>
                  <td class="numeric muted-cell">{{ formatDuration(song.seconds) }}</td>
                  <td>
                    <DownloadButton
                      small
                      :state="downloads.stateOf(album, song)"
                      :name="song.title"
                      :job="downloads.jobOf(album, song)"
                      @download="downloads.start(album, song)"
                    />
                  </td>
                </tr>
              </tbody>
            </template>
          </table>
        </div>
      </article>
    </template>
  </BrowseFrame>
</template>

<style scoped>
/* As AlbumBlocks shows a disc. */
.disc th {
  height: 34px;
  padding: 8px 10px 0;
  text-align: left;
  font-size: 13px;
  font-weight: 700;
  color: var(--muted);
}
</style>
