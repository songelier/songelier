<script setup lang="ts">
// The persistent player: transport on the left, an LCD-style display in the
// centre, queue controls on the right, all on the Member's colour. Lives
// outside the router so navigation never stops playback. Presentational: the
// app shell connects it to the player store, and puts the jobs indicator into
// the display.
import {
  ListMusic,
  Pause,
  Play,
  Repeat,
  Repeat1,
  Shuffle,
  SkipBack,
  SkipForward,
  Volume2,
} from '@lucide/vue'

import { coverMissing, formatDuration, type NowPlaying } from '@/music'
import type { RepeatMode } from '@/stores/player'

withDefaults(
  defineProps<{
    nowPlaying?: NowPlaying
    playing?: boolean
    volume?: number
    error?: string
    canGoNext?: boolean
    shuffle?: boolean
    repeat?: RepeatMode
    upNextOpen?: boolean
  }>(),
  { volume: 0.7, error: undefined, repeat: 'off' },
)
const emit = defineEmits<{
  toggle: []
  previous: []
  next: []
  seek: [seconds: number]
  volume: [level: number]
  shuffle: []
  repeat: []
  upNext: []
}>()

const repeatLabels: Record<RepeatMode, string> = {
  off: 'Repeat: off',
  all: 'Repeat: all',
  one: 'Repeat: this song',
}

function fill(value: number, max: number) {
  return { '--fill': `${max ? (value / max) * 100 : 0}%` }
}

function number(event: Event) {
  return Number((event.target as HTMLInputElement).value)
}
</script>

<template>
  <div
    class="grid grid-cols-[1fr_minmax(0,460px)_1fr] items-center gap-5 bg-member px-5 py-2.5 text-on-member"
    role="region"
    aria-label="Player"
  >
    <div class="flex items-center gap-2">
      <button
        class="control"
        aria-label="Previous"
        :disabled="!nowPlaying"
        @click="$emit('previous')"
      >
        <SkipBack :size="20" aria-hidden="true" />
      </button>
      <button
        class="grid h-[46px] w-[46px] place-items-center rounded-full bg-on-member text-member disabled:opacity-60"
        :aria-label="playing ? 'Pause' : 'Play'"
        :disabled="!nowPlaying"
        @click="$emit('toggle')"
      >
        <Pause v-if="playing" :size="22" fill="currentColor" aria-hidden="true" />
        <Play v-else :size="22" fill="currentColor" aria-hidden="true" />
      </button>
      <button class="control" aria-label="Next" :disabled="!canGoNext" @click="$emit('next')">
        <SkipForward :size="20" aria-hidden="true" />
      </button>
      <label class="ml-3 hidden items-center gap-2 lg:flex">
        <Volume2 :size="16" aria-hidden="true" />
        <span class="sr-only">Volume</span>
        <input
          type="range"
          class="bar volume w-20"
          min="0"
          max="1"
          step="0.01"
          :value="volume"
          :style="fill(volume, 1)"
          @input="emit('volume', number($event))"
        />
      </label>
    </div>

    <!-- As tall as a song playing (title, artist and position) also while
         nothing plays, so the bar doesn't grow when a song starts. -->
    <div
      class="flex min-h-[70px] items-center gap-3 rounded-[10px] bg-lcd py-1.5 pr-3.5 pl-1.5 text-ink shadow-[inset_0_1px_3px_rgb(0_0_0/0.18)]"
    >
      <div class="flex min-w-0 flex-1 items-center gap-3" role="status">
        <template v-if="nowPlaying">
          <img
            v-if="nowPlaying.artworkUrl"
            :src="nowPlaying.artworkUrl"
            alt=""
            class="h-11 w-11 shrink-0 rounded object-cover"
            @error="coverMissing(nowPlaying.artworkUrl)"
          />
          <div v-else class="h-11 w-11 shrink-0 rounded bg-member-soft" aria-hidden="true"></div>
          <div class="min-w-0 flex-1 text-center leading-snug">
            <div class="truncate text-[15px] font-bold">{{ nowPlaying.title }}</div>
            <div class="truncate text-[13px] text-muted">
              {{ nowPlaying.artist }} — {{ nowPlaying.album }}
            </div>
            <p v-if="error" class="text-xs text-danger" role="alert">{{ error }}</p>
            <div v-else class="mt-0.5 flex items-center gap-2 text-xs text-muted tabular-nums">
              <span>{{ formatDuration(nowPlaying.elapsed) }}</span>
              <input
                type="range"
                class="bar seek flex-1"
                aria-label="Position"
                min="0"
                :max="nowPlaying.seconds"
                step="any"
                :value="nowPlaying.elapsed"
                :aria-valuetext="formatDuration(nowPlaying.elapsed)"
                :style="fill(nowPlaying.elapsed, nowPlaying.seconds)"
                @input="emit('seek', number($event))"
              />
              <span>-{{ formatDuration(nowPlaying.seconds - nowPlaying.elapsed) }}</span>
            </div>
          </div>
        </template>
        <p v-else class="flex-1 text-center text-sm text-muted">Nothing playing</p>
      </div>
      <!-- What else is going on, such as the Member's background jobs. Takes no
           room when empty, so the song stays where it is. -->
      <slot name="jobs" />
    </div>

    <div class="flex items-center justify-end gap-2">
      <button
        class="control"
        :class="{ on: shuffle }"
        aria-label="Shuffle"
        :aria-pressed="shuffle"
        @click="emit('shuffle')"
      >
        <Shuffle :size="16" aria-hidden="true" />
      </button>
      <button
        class="control"
        :class="{ on: repeat !== 'off' }"
        :aria-label="repeatLabels[repeat]"
        :title="repeatLabels[repeat]"
        @click="emit('repeat')"
      >
        <Repeat1 v-if="repeat === 'one'" :size="16" aria-hidden="true" />
        <Repeat v-else :size="16" aria-hidden="true" />
      </button>
      <button
        class="control w-auto gap-2 px-3 whitespace-nowrap"
        :class="{ on: upNextOpen }"
        :aria-expanded="upNextOpen"
        aria-controls="up-next"
        @click="emit('upNext')"
      >
        <ListMusic :size="16" aria-hidden="true" /> Up next
      </button>
    </div>
  </div>
</template>

<style scoped>
.control {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 36px;
  height: 36px;
  border-radius: 999px;
}
.control:hover:enabled {
  background: color-mix(in oklab, var(--on-member) 18%, transparent);
}
/* A toggle that is on: shuffle, repeat, the open Up Next panel. */
.control.on {
  background: color-mix(in oklab, var(--on-member) 28%, transparent);
}
.control:disabled {
  opacity: 0.6;
}

/* Thin bars with a filled part, like the design's progress bar; the thumb
   only shows on hover or focus. --fill is set from the value. */
.bar {
  appearance: none;
  height: 12px;
  background: transparent;
  cursor: pointer;
  --track: var(--line);
  --done: var(--member);
}
.bar.volume {
  --track: color-mix(in oklab, var(--on-member) 30%, transparent);
  --done: var(--on-member);
}
.bar::-webkit-slider-runnable-track {
  height: 4px;
  border-radius: 2px;
  background: linear-gradient(to right, var(--done) var(--fill), var(--track) var(--fill));
}
.bar::-moz-range-track {
  height: 4px;
  border-radius: 2px;
  background: linear-gradient(to right, var(--done) var(--fill), var(--track) var(--fill));
}
.bar::-webkit-slider-thumb {
  appearance: none;
  width: 12px;
  height: 12px;
  margin-top: -4px;
  border-radius: 50%;
  background: var(--done);
  opacity: 0;
}
.bar::-moz-range-thumb {
  width: 12px;
  height: 12px;
  border: 0;
  border-radius: 50%;
  background: var(--done);
  opacity: 0;
}
.bar:hover::-webkit-slider-thumb,
.bar:focus-visible::-webkit-slider-thumb {
  opacity: 1;
}
.bar:hover::-moz-range-thumb,
.bar:focus-visible::-moz-range-thumb {
  opacity: 1;
}
.bar:focus-visible {
  outline: 2px solid var(--done);
  outline-offset: 2px;
  border-radius: 4px;
}
</style>
