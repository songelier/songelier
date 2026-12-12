<script setup lang="ts">
// The Up Next queue, opened from the player bar: the songs added by hand,
// then the rest of the list playing. Drag a song, or focus its handle and use
// the arrow keys, to move it; double-click to play it now.
import { GripVertical, X } from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'

import { usePlayerStore, type QueueEntry } from '@/stores/player'

const SHOWN = 100

defineProps<{
  /** Part of the full player on a phone, not a panel of its own: a tap plays. Moving a
   * song takes a mouse or a keyboard. */
  whole?: boolean
}>()
defineEmits<{ close: [] }>()
const player = usePlayerStore()
const list = ref<HTMLElement>()
const dragging = ref<number | null>(null)

const shown = computed(() => player.upNext.slice(0, SHOWN))
const addedCount = computed(() => shown.value.filter((e) => e.added).length)
const hidden = computed(() => player.upNext.length - shown.value.length)
// Past this many, the count reads "1,000+ songs": the exact number of a
// whole Library to come means nothing.
const COUNT_CAP = 1000
const count = computed(() => {
  const n = player.upNext.length
  if (n > COUNT_CAP) return `${COUNT_CAP.toLocaleString()}+ songs`
  return `${n.toLocaleString()} ${n === 1 ? 'song' : 'songs'}`
})

watch(shown, (entries) => player.loadSongs(entries.map((e) => e.id)), { immediate: true })

function title(entry: QueueEntry) {
  return player.songs.get(entry.id)?.title ?? '…'
}

async function move(from: number, to: number) {
  const key = shown.value[from]?.key
  player.moveUpNext(from, to)
  await nextTick()
  list.value?.querySelector<HTMLElement>(`[data-key="${key}"] .grip`)?.focus()
}

function onKey(event: KeyboardEvent, index: number) {
  if (event.key === 'ArrowUp' && index > 0) move(index, index - 1)
  else if (event.key === 'ArrowDown' && index < shown.value.length - 1) move(index, index + 1)
  else return
  event.preventDefault()
}

function drop(index: number) {
  if (dragging.value !== null && dragging.value !== index) move(dragging.value, index)
  dragging.value = null
}
</script>

<template>
  <section
    id="up-next"
    class="flex flex-col rounded-xl border border-line bg-panel"
    :class="{
      'max-h-[min(70vh,640px)] w-[380px] shadow-[0_12px_32px_rgb(0_0_0/0.18)]': !whole,
    }"
    aria-labelledby="up-next-title"
    @keydown.esc="$emit('close')"
  >
    <header class="flex items-center gap-3 border-b border-line px-4 pt-3 pb-2.5">
      <h2 id="up-next-title" class="flex-1 font-display text-xl font-[650]">
        Up Next
        <span v-if="player.upNext.length" class="font-sans text-base font-normal text-muted"
          >({{ count }})</span
        >
      </h2>
      <button
        v-if="!whole"
        class="grid h-8 w-8 place-items-center rounded-full text-muted hover:bg-member-soft"
        aria-label="Close Up Next"
        @click="$emit('close')"
      >
        <X :size="16" aria-hidden="true" />
      </button>
    </header>

    <p v-if="!shown.length" class="px-4 py-6 text-center text-sm text-muted">
      Nothing is queued. Select songs and choose “Play next” or “Add to Up Next”.
    </p>
    <ol v-else ref="list" class="min-h-0 overflow-auto py-1.5">
      <template v-for="(entry, index) in shown" :key="entry.key">
        <li
          v-if="index === 0 && addedCount"
          class="px-4 pt-1.5 pb-1 text-[13px] font-bold text-muted"
          aria-hidden="true"
        >
          Added by you
        </li>
        <li
          v-if="index === addedCount"
          class="px-4 pt-2.5 pb-1 text-[13px] font-bold text-muted"
          aria-hidden="true"
        >
          From {{ player.source }}
        </li>
        <li
          :data-key="entry.key"
          class="group flex items-center gap-2 py-1 pr-2 hover:bg-stripe"
          :class="{ 'opacity-50': dragging === index, 'pl-1.5': !whole, 'min-h-13 pl-4': whole }"
          :draggable="!whole"
          @dragstart="dragging = index"
          @dragend="dragging = null"
          @dragover.prevent
          @drop.prevent="drop(index)"
          @click="whole && player.playFromUpNext(index)"
          @dblclick="!whole && player.playFromUpNext(index)"
        >
          <button
            v-if="!whole"
            class="grip grid h-7 w-6 cursor-grab place-items-center rounded text-muted"
            :aria-label="`Move “${title(entry)}”. Use the arrow keys.`"
            @keydown="onKey($event, index)"
          >
            <GripVertical :size="16" aria-hidden="true" />
          </button>
          <div class="min-w-0 flex-1 leading-tight">
            <div class="truncate text-sm">{{ title(entry) }}</div>
            <div class="truncate text-[13px] text-muted">
              {{ player.songs.get(entry.id)?.artist }}
            </div>
          </div>
          <button
            class="grid place-items-center rounded-full text-muted hover:bg-member-soft"
            :class="
              whole
                ? 'size-11'
                : 'size-7 opacity-0 group-hover:opacity-100 focus-visible:opacity-100'
            "
            :aria-label="`Remove “${title(entry)}” from Up Next`"
            @click.stop="player.removeUpNext(index)"
          >
            <X :size="14" aria-hidden="true" />
          </button>
        </li>
      </template>
      <li v-if="hidden" class="px-4 py-2 text-[13px] text-muted">
        and {{ hidden.toLocaleString() }} more {{ hidden === 1 ? 'song' : 'songs' }}
      </li>
    </ol>
    <footer
      v-if="player.upNext.length"
      class="flex justify-end rounded-b-xl border-t border-line bg-stripe px-3 py-2"
    >
      <button
        class="rounded px-2 py-1 text-sm font-bold text-member hover:bg-member-soft phone:min-h-11 phone:px-4"
        aria-label="Clear Up Next"
        @click="player.clearUpNext"
      >
        Clear
      </button>
    </footer>
  </section>
</template>
