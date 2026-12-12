<script setup lang="ts">
// Find a cover online (ticket 26): searches as soon as it opens, by the terms
// given, which can be changed to search again. Picking a cover hands it over
// as a file, to be saved like an uploaded picture; nothing is saved here.
import { onMounted, ref } from 'vue'

import BaseButton from './BaseButton.vue'
import ProgressRing from './ProgressRing.vue'
import { findCovers, type FoundCover, foundCoverFile, foundCoverUrl } from '@/covers'

const props = defineProps<{ artist: string; album: string }>()
const emit = defineEmits<{ pick: [cover: File]; close: [] }>()

const artist = ref(props.artist)
const album = ref(props.album)
const covers = ref<FoundCover[] | null>(null)
const searching = ref(false)
const problem = ref<string | null>(null)

async function search() {
  if (!album.value.trim()) {
    problem.value = 'Type the name of the Album to search for.'
    return
  }
  searching.value = true
  problem.value = null
  const found = await findCovers(artist.value, album.value)
  searching.value = false
  if ('error' in found) {
    covers.value = null
    problem.value = found.error
  } else covers.value = found.covers
}
onMounted(search)

async function pick(cover: FoundCover) {
  const file = await foundCoverFile(cover.id)
  if (file) emit('pick', file)
  else problem.value = 'That cover is gone. Search again.'
}

const INPUT =
  'h-9 w-full rounded-[10px] border border-line bg-panel px-3 text-[15px] font-normal text-ink focus:border-member focus:shadow-[0_0_0_3px_color-mix(in_oklab,var(--member)_25%,transparent)] focus:outline-none'
</script>

<template>
  <section class="flex flex-col gap-3 rounded-xl bg-mist p-4" aria-label="Find a cover">
    <!-- Inside the tag editor's form, so no form of its own: Enter searches. -->
    <div class="flex items-end gap-2" @keydown.enter.prevent="search">
      <label class="flex min-w-0 flex-1 flex-col gap-1 text-sm font-bold">
        Artist
        <input v-model="artist" :class="INPUT" placeholder="Any (a Compilation)" />
      </label>
      <label class="flex min-w-0 flex-1 flex-col gap-1 text-sm font-bold">
        Album
        <input v-model="album" :class="INPUT" />
      </label>
      <BaseButton type="button" small :disabled="searching" @click="search">Search</BaseButton>
    </div>

    <p v-if="searching" class="flex items-center gap-2 text-sm text-muted" aria-live="polite">
      <ProgressRing :done="0" :total="0" :size="16" />
      Searching MusicBrainz…
    </p>
    <p v-else-if="problem" class="text-sm text-danger" role="alert">{{ problem }}</p>
    <p v-else-if="covers && !covers.length" class="text-sm text-muted" aria-live="polite">
      No covers found for “{{ album.trim() }}”. Try fewer words, or choose a picture yourself.
    </p>
    <ul v-else-if="covers" class="grid grid-cols-3 gap-3">
      <li v-for="cover in covers" :key="cover.id">
        <button
          type="button"
          class="group flex w-full flex-col items-center gap-1 rounded-lg p-1 hover:bg-panel focus-visible:bg-panel"
          :aria-label="`Use this cover, ${cover.width} by ${cover.height} pixels`"
          @click="pick(cover)"
        >
          <img
            :src="foundCoverUrl(cover.id)"
            alt=""
            class="aspect-square w-full rounded-md bg-panel object-cover shadow-sm"
          />
          <span class="text-xs text-muted">{{ cover.width }} × {{ cover.height }}</span>
        </button>
      </li>
    </ul>

    <div class="flex items-center justify-between gap-2">
      <p class="text-xs text-muted">From the Cover Art Archive.</p>
      <BaseButton type="button" small variant="quiet" @click="emit('close')">
        None of these
      </BaseButton>
    </div>
  </section>
</template>
