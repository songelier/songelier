<script setup lang="ts">
// The full player on a phone, over the whole screen: the cover or Up Next,
// the song with its rating, the position and the controls. The volume is the
// phone's own. Held sideways, the cover sits beside the rest.
import {
  ChevronDown,
  Ellipsis,
  ListMusic,
  Music,
  Pause,
  Play,
  Repeat,
  Repeat1,
  Shuffle,
  SkipBack,
  SkipForward,
} from '@lucide/vue'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import ActionSheet from './ActionSheet.vue'
import MarkButton from './MarkButton.vue'
import type { MenuItem } from './MenuButton.vue'
import StarRating from './StarRating.vue'
import UpNextPanel from './UpNextPanel.vue'
import { artistKeyOf, artworkUrl, coverMissing, formatDuration, type Mark } from '@/music'
import { useAddToPlaylist } from '@/songActions'
import { usePlayerStore } from '@/stores/player'
import { usePlaylistsStore } from '@/stores/playlists'
import { setOwnData } from '@/stores/songChanges'

const emit = defineEmits<{ close: [] }>()
const player = usePlayerStore()
const song = computed(() => player.current)
// Until the large cover is here, the small one from the player bar shows.
const cover = computed(() => song.value && artworkUrl(song.value, 'large'))
const smallCover = computed(() => {
  const url = player.nowPlaying?.artworkUrl
  return url ? { backgroundImage: `url("${url}")` } : {}
})

const dialog = ref<HTMLDialogElement>()
onMounted(() => dialog.value?.showModal())

const upNext = ref(false)
const repeatLabel = computed(
  () => ({ off: 'Repeat: off', all: 'Repeat: all', one: 'Repeat: this song' })[player.repeat],
)
const position = computed(() => {
  const { elapsed = 0, seconds = 0 } = player.nowPlaying ?? {}
  return { elapsed, seconds, fill: `${seconds ? (elapsed / seconds) * 100 : 0}%` }
})

const error = ref<string | null>(null)

async function rate(change: { rating?: number; mark?: Mark | null }) {
  error.value = await setOwnData(song.value!.id, change)
}

const router = useRouter()
const playlists = usePlaylistsStore()
const addToPlaylist = useAddToPlaylist()
const menuOpen = ref(false)
const menuButton = ref<HTMLButtonElement>()

const menu = computed<MenuItem[]>(() => {
  const playing = song.value
  if (!playing) return []
  // Not in the Collection yet: no Album page to show, nor Playlists to add to.
  if (playing.preview)
    return [{ label: 'Show Discover', action: () => void router.replace({ name: 'discover' }) }]
  if (playing.inInbox)
    return [{ label: 'Show Inbox', action: () => void router.replace({ name: 'import' }) }]
  const scope = playing.inLibrary ? 'library' : 'collection'
  const album = playing.albumKey
  // In place of the player, so that Back doesn't open it again.
  const show = (page: 'album' | 'artist', key: string) =>
    router.replace({ name: `${scope}-${page}`, params: { [page]: key } })
  const add = async (id: number | null) => {
    error.value = await addToPlaylist(id, [Number(playing.id)])
  }
  return [
    ...(album
      ? [
          { label: 'Show Album', action: () => void show('album', album) },
          { label: 'Show Artist', action: () => void show('artist', artistKeyOf(album)) },
        ]
      : []),
    {
      label: 'Add to Playlist',
      items: [
        ...playlists.playlists.map((p) => ({ label: p.name, action: () => void add(p.id) })),
        { label: 'New Playlist', divider: true, action: () => void add(null) },
      ],
    },
  ]
})

function closeMenu() {
  menuOpen.value = false
  menuButton.value?.focus()
}
</script>

<template>
  <dialog
    ref="dialog"
    autofocus
    class="m-0 h-dvh max-h-none w-full max-w-none bg-panel p-0 text-ink outline-none"
    aria-label="Player"
    @cancel.self.prevent="emit('close')"
  >
    <div
      class="flex h-full flex-col gap-4 px-6 pt-[max(8px,env(safe-area-inset-top))] pb-[max(20px,env(safe-area-inset-bottom))] landscape:gap-1 landscape:pb-2"
    >
      <header class="-mx-3 flex items-center gap-2">
        <button class="round" aria-label="Close the player" @click="emit('close')">
          <ChevronDown :size="26" aria-hidden="true" />
        </button>
        <p class="min-w-0 flex-1 truncate text-center text-sm text-muted">
          <template v-if="player.source">From {{ player.source }}</template>
        </p>
        <button
          ref="menuButton"
          class="round"
          aria-label="Actions for this song"
          aria-haspopup="dialog"
          :aria-expanded="menuOpen"
          @click="menuOpen = true"
        >
          <Ellipsis :size="22" aria-hidden="true" />
        </button>
      </header>

      <div
        class="flex min-h-0 flex-1 flex-col gap-5 landscape:grid landscape:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] landscape:gap-8"
      >
        <UpNextPanel v-if="upNext" whole class="min-h-0 flex-1" @close="upNext = false" />
        <!-- As large as fits, and always square. -->
        <div v-else class="grid min-h-0 flex-1 place-items-center [container-type:size]">
          <img
            v-if="cover"
            :key="cover"
            :src="cover"
            :style="smallCover"
            :alt="`Cover of ${song?.album}`"
            class="size-[min(100cqw,100cqh)] rounded-xl bg-cover bg-center object-cover shadow-lg"
            @error="coverMissing(cover)"
          />
          <div
            v-else
            class="grid size-[min(100cqw,100cqh)] place-items-center rounded-xl bg-member-soft text-member"
            aria-hidden="true"
          >
            <Music :size="72" />
          </div>
        </div>

        <div class="flex shrink-0 flex-col justify-center gap-3 landscape:min-w-0 landscape:gap-1">
          <div class="flex items-center gap-3">
            <div class="min-w-0 flex-1">
              <h2 class="truncate font-display text-2xl leading-tight font-bold landscape:text-xl">
                {{ player.nowPlaying?.title }}
              </h2>
              <p class="truncate text-muted">
                {{ player.nowPlaying?.artist }} — {{ player.nowPlaying?.album }}
              </p>
            </div>
            <MarkButton
              v-if="song?.inLibrary"
              large
              editable
              :mark="song.mark ?? null"
              :title="song.title"
              @mark="(mark) => rate({ mark })"
            />
          </div>
          <StarRating
            v-if="song?.inLibrary"
            class="large-stars -ml-1.5 self-start"
            editable
            :size="24"
            :value="song.rating"
            :label="`Rating for “${song.title}”`"
            @rate="(rating) => rate({ rating })"
          />
          <p v-if="error || player.error" class="text-sm text-danger" role="alert">
            {{ error || player.error }}
          </p>

          <div>
            <input
              type="range"
              class="position block w-full"
              aria-label="Position"
              min="0"
              step="any"
              :max="position.seconds"
              :value="position.elapsed"
              :aria-valuetext="formatDuration(position.elapsed)"
              :style="{ '--fill': position.fill }"
              @input="player.seek(Number(($event.target as HTMLInputElement).value))"
            />
            <div class="flex justify-between text-[13px] text-muted tabular-nums">
              <span>{{ formatDuration(position.elapsed) }}</span>
              <span>-{{ formatDuration(Math.max(0, position.seconds - position.elapsed)) }}</span>
            </div>
          </div>

          <div class="-mx-2 flex items-center justify-between">
            <button
              class="round"
              :class="{ on: player.shuffle }"
              aria-label="Shuffle"
              :aria-pressed="player.shuffle"
              @click="player.setShuffle(!player.shuffle)"
            >
              <Shuffle :size="20" aria-hidden="true" />
            </button>
            <button class="round" aria-label="Previous" @click="player.previous">
              <SkipBack :size="28" fill="currentColor" aria-hidden="true" />
            </button>
            <button
              class="grid size-[68px] place-items-center rounded-full bg-member text-on-member landscape:size-14"
              :aria-label="player.playing ? 'Pause' : 'Play'"
              @click="player.toggle"
            >
              <Pause v-if="player.playing" :size="30" fill="currentColor" aria-hidden="true" />
              <Play
                v-else
                :size="30"
                fill="currentColor"
                class="translate-x-0.5"
                aria-hidden="true"
              />
            </button>
            <button
              class="round disabled:opacity-45"
              aria-label="Next"
              :disabled="!player.canGoNext"
              @click="player.next"
            >
              <SkipForward :size="28" fill="currentColor" aria-hidden="true" />
            </button>
            <button
              class="round"
              :class="{ on: player.repeat !== 'off' }"
              :aria-label="repeatLabel"
              @click="player.cycleRepeat"
            >
              <Repeat1 v-if="player.repeat === 'one'" :size="20" aria-hidden="true" />
              <Repeat v-else :size="20" aria-hidden="true" />
            </button>
          </div>

          <button
            class="flex min-h-11 items-center justify-center gap-2 self-center rounded-[10px] px-4 font-bold"
            :class="{ 'bg-member-soft text-member': upNext }"
            :aria-pressed="upNext"
            @click="upNext = !upNext"
          >
            <ListMusic :size="18" aria-hidden="true" /> Up Next
          </button>
        </div>
      </div>
    </div>
    <ActionSheet
      v-if="menuOpen"
      :items="menu"
      :label="player.nowPlaying?.title ?? ''"
      @close="closeMenu"
    />
  </dialog>
</template>

<style scoped>
.round {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  flex-shrink: 0;
  border-radius: 999px;
}
.round.on {
  background: var(--color-member-soft);
  color: var(--member);
}
/* Stars wide enough for a thumb, and shown before there is a rating. */
.large-stars {
  --star-idle: var(--line);
}
.large-stars :deep(svg) {
  padding: 10px 6px;
}
/* The position: a bar with a thumb that can be dragged. */
.position {
  appearance: none;
  height: 32px;
  background: transparent;
}
.position::-webkit-slider-runnable-track {
  height: 5px;
  border-radius: 3px;
  background: linear-gradient(to right, var(--member) var(--fill), var(--line) var(--fill));
}
.position::-moz-range-track {
  height: 5px;
  border-radius: 3px;
  background: linear-gradient(to right, var(--member) var(--fill), var(--line) var(--fill));
}
.position::-webkit-slider-thumb {
  appearance: none;
  width: 18px;
  height: 18px;
  margin-top: -6.5px;
  border-radius: 50%;
  background: var(--member);
}
.position::-moz-range-thumb {
  width: 18px;
  height: 18px;
  border: 0;
  border-radius: 50%;
  background: var(--member);
}
</style>
