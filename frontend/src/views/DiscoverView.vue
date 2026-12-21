<script setup lang="ts">
// Discover, a prototype: Creative Commons music to find and bring into the
// Inbox. The Albums come from this server (discover.ts), whose only source so far
// is made up. Nothing is downloaded yet: the arrow only marks an Album here.
import { Check, Download } from '@lucide/vue'
import { onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import PlayButton from '@/components/PlayButton.vue'
import SearchField from '@/components/SearchField.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { discoverCoverUrl, type DiscoverAlbum, findAlbums, isFullyFree, LICENCES } from '@/discover'
import { listLength, songCount } from '@/music'

const search = ref('')
const genre = ref<string | null>(null)
const licences = ref<'any' | 'free'>('any')

const genres = ref<string[]>([])
const albums = ref<DiscoverAlbum[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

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

// Albums "downloaded into the Inbox" during this visit.
const downloaded = ref(new Set<string>())
const status = ref('')

function download(album: DiscoverAlbum) {
  downloaded.value = new Set(downloaded.value).add(album.id)
  status.value = `${album.title} would now download into your Inbox.`
}

function preview(album: DiscoverAlbum) {
  status.value = `Previews aren't in the prototype yet: this would play ${album.title}.`
}
</script>

<template>
  <div class="flex flex-col gap-6 pb-10">
    <div class="flex flex-wrap items-end gap-4">
      <div class="flex-1 phone:basis-full">
        <h1
          class="flex items-center gap-3 font-display text-3xl leading-none font-bold tracking-tight"
        >
          Discover
          <span
            class="rounded-full border border-line px-2 py-0.5 font-sans text-xs font-bold tracking-normal text-muted"
          >
            Prototype
          </span>
        </h1>
        <p class="mt-2 max-w-[60ch] text-sm text-muted">
          Music its artists share under Creative Commons licences. What you add goes into your
          <RouterLink :to="{ name: 'import' }" class="text-member underline">Inbox</RouterLink>, to
          check before it joins the Collection.
        </p>
      </div>
      <SegmentedControl
        v-model="licences"
        label="Licences"
        :options="[
          { value: 'any', label: 'Any licence' },
          { value: 'free', label: 'Free for anything' },
        ]"
      />
    </div>

    <div class="flex flex-col gap-3">
      <SearchField v-model="search" placeholder="Search artists and Albums" class="max-w-[26rem]" />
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
      <p v-else role="status" class="min-h-5 text-sm text-muted">{{ status }}</p>
    </div>

    <ul
      v-if="albums.length"
      :aria-busy="loading"
      class="grid grid-cols-[repeat(auto-fill,minmax(190px,1fr))] gap-x-5 gap-y-7 phone:grid-cols-2 phone:gap-x-3"
    >
      <li v-for="album in albums" :key="album.id" class="flex min-w-0 flex-col">
        <img
          :src="discoverCoverUrl(album)"
          :alt="`Cover of ${album.title} by ${album.artist}`"
          loading="lazy"
          class="aspect-square w-full rounded-md bg-mist object-cover"
        />
        <div class="mt-3 flex gap-2">
          <PlayButton :label="`Preview ${album.title}`" @click="preview(album)" />
          <button
            v-if="!downloaded.has(album.id)"
            class="grid size-10 place-items-center rounded-full border border-line bg-panel text-member hover:bg-member-soft phone:size-11"
            :aria-label="`Download ${album.title} into my Inbox`"
            :title="`Download ${album.title} into my Inbox`"
            @click="download(album)"
          >
            <Download :size="18" :stroke-width="2.5" aria-hidden="true" />
          </button>
          <span
            v-else
            class="grid size-10 place-items-center rounded-full border border-line text-muted phone:size-11"
            role="img"
            :aria-label="`${album.title} is in my Inbox`"
            :title="`${album.title} is in my Inbox`"
          >
            <Check :size="18" :stroke-width="2.5" aria-hidden="true" />
          </span>
        </div>
        <div class="flex flex-col pt-2 text-sm leading-snug">
          <strong class="truncate">{{ album.title }}</strong>
          <span class="truncate text-muted">{{ album.artist }}</span>
          <span class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
            <span
              class="rounded border px-1.5 font-bold"
              :class="isFullyFree(album.licence) ? 'border-member text-member' : 'border-line'"
              :title="LICENCES[album.licence]"
            >
              {{ album.licence }}
            </span>
            <span>{{ album.genre }}, {{ album.year }}</span>
          </span>
          <span class="mt-0.5 text-xs text-muted">
            {{ songCount(album.songs) }}, {{ listLength(album.seconds) }} · {{ album.source }}
          </span>
        </div>
      </li>
    </ul>
    <p v-else-if="!loading && !error" class="text-muted">
      Nothing found. Try another search or genre.
    </p>
  </div>
</template>
