<script setup lang="ts">
// A phone's player above the tabs: the song, Play or Pause and Next. Tapping
// the song opens the full player (NowPlaying.vue).
import { Pause, Play, SkipForward } from '@lucide/vue'
import { computed } from 'vue'

import { coverMissing } from '@/music'
import { usePlayerStore } from '@/stores/player'

defineEmits<{ open: [] }>()
const player = usePlayerStore()
const song = computed(() => player.nowPlaying)
const part = computed(() =>
  song.value?.seconds ? Math.min(100, (song.value.elapsed / song.value.seconds) * 100) : 0,
)
</script>

<template>
  <div
    v-if="song"
    class="relative flex items-center gap-1 bg-member pr-2 text-on-member"
    role="region"
    aria-label="Player"
  >
    <div class="absolute inset-x-0 top-0 h-[3px] bg-on-member/25" aria-hidden="true">
      <div class="h-full bg-on-member" :style="{ width: `${part}%` }"></div>
    </div>
    <button
      class="flex min-w-0 flex-1 items-center gap-3 py-2 pl-3 text-left"
      @click="$emit('open')"
    >
      <img
        v-if="song.artworkUrl"
        :src="song.artworkUrl"
        alt=""
        class="size-11 shrink-0 rounded object-cover"
        @error="coverMissing(song.artworkUrl)"
      />
      <span v-else class="size-11 shrink-0 rounded bg-on-member/20" aria-hidden="true"></span>
      <span class="min-w-0 flex-1 leading-snug">
        <span class="sr-only">Open the player: </span>
        <span class="block truncate text-[15px] font-bold">{{ song.title }}</span>
        <span v-if="player.error" class="block truncate text-[13px]" role="alert">{{
          player.error
        }}</span>
        <span v-else class="block truncate text-[13px] opacity-85">{{ song.artist }}</span>
      </span>
    </button>
    <button
      class="grid size-11 shrink-0 place-items-center"
      :aria-label="player.playing ? 'Pause' : 'Play'"
      @click="player.toggle"
    >
      <Pause v-if="player.playing" :size="24" fill="currentColor" aria-hidden="true" />
      <Play v-else :size="24" fill="currentColor" aria-hidden="true" />
    </button>
    <button
      class="grid size-11 shrink-0 place-items-center disabled:opacity-50"
      aria-label="Next"
      :disabled="!player.canGoNext"
      @click="player.next"
    >
      <SkipForward :size="22" aria-hidden="true" />
    </button>
  </div>
</template>
