<script setup lang="ts">
// Dev-only style page: the Household Classic style's core pieces, built from
// the real components. See docs/design.md.
import { computed, onUnmounted, ref, watchEffect } from 'vue'
import { Plus, Trash2 } from '@lucide/vue'

import AlbumTile from '@/components/AlbumTile.vue'
import AppSidebar from '@/components/AppSidebar.vue'
import BaseButton from '@/components/BaseButton.vue'
import ColorPicker from '@/components/ColorPicker.vue'
import MemberRow from '@/components/MemberRow.vue'
import MenuButton from '@/components/MenuButton.vue'
import PlayButton from '@/components/PlayButton.vue'
import PlayerBar from '@/components/PlayerBar.vue'
import SongList from '@/components/SongList.vue'
import ProgressRing from '@/components/ProgressRing.vue'
import SearchField from '@/components/SearchField.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SongTable from '@/components/SongTable.vue'
import StarRating from '@/components/StarRating.vue'
import TextField from '@/components/TextField.vue'
import type { SortKey, SortState } from '@/music'
import type { MemberColor } from '@/member'
import { albums, nowPlaying, playlists, songRows } from './fixtures'

const theme = ref<'system' | 'light' | 'dark'>('system')
const memberColor = ref<MemberColor>('cobalt')
const view = ref<'songs' | 'albums'>('songs')
const collection = ref(false)
const playing = ref(true)
const selectedIds = ref(new Set([songRows[2]!.id]))
const sort = ref<SortState>()
const playlistName = ref('Sunday morning')

const root = document.documentElement
watchEffect(() => {
  if (theme.value === 'system') delete root.dataset.theme
  else root.dataset.theme = theme.value
  root.dataset.memberColor = memberColor.value
})
onUnmounted(() => {
  delete root.dataset.theme
  delete root.dataset.memberColor
})

const rows = computed(() => {
  const list = collection.value ? [...songRows] : songRows.filter((s) => s.inLibrary)
  const s = sort.value
  if (!s) return list
  const dir = s.descending ? -1 : 1
  const field =
    ({ imported_by: 'importedBy', imported_at: 'importedAt' } as const)[
      s.key as 'imported_by' | 'imported_at'
    ] ?? (s.key as Exclude<SortKey, 'imported_by' | 'imported_at'>)
  const value = (row: (typeof list)[number]) => row[field] ?? ''
  return list.sort((a, b) => (value(a) < value(b) ? -dir : value(a) > value(b) ? dir : 0))
})
const totalHours = computed(() => (rows.value.reduce((n, s) => n + s.seconds, 0) / 3600).toFixed(1))
const playingId = songRows.find((s) => s.title === nowPlaying.title)?.id

function sortBy(key: SortKey) {
  sort.value =
    sort.value?.key === key
      ? { key, descending: !sort.value.descending }
      : { key, descending: key === 'rating' || key === 'plays' }
}
</script>

<template>
  <div class="min-h-dvh bg-mist pb-16">
    <div
      class="sticky top-0 z-20 flex flex-wrap items-center gap-6 border-b border-line bg-panel px-6 py-3 text-sm"
    >
      <h1 class="font-display text-lg font-bold">Style</h1>
      <SegmentedControl
        v-model="theme"
        label="Theme"
        :options="[
          { value: 'system', label: 'System' },
          { value: 'light', label: 'Light' },
          { value: 'dark', label: 'Dark' },
        ]"
      />
      <ColorPicker v-model="memberColor" label="Member colour" />
    </div>

    <div class="mx-auto max-w-[1400px] px-6">
      <h2 class="section">App shell</h2>
      <div
        class="grid h-[680px] grid-cols-[272px_1fr] grid-rows-[1fr_auto] overflow-hidden rounded-2xl border border-line"
      >
        <AppSidebar :playlists="playlists" member-name="Michael" />
        <div class="grid min-h-0 grid-rows-[auto_1fr_auto] px-5 pt-[18px]">
          <header class="mb-3.5 flex items-center gap-4">
            <h1 class="font-display text-3xl leading-none font-bold tracking-tight">
              {{ collection ? 'Collection' : 'My Library' }}
            </h1>
            <SegmentedControl
              v-model="view"
              label="View"
              :options="[
                { value: 'songs', label: 'Songs' },
                { value: 'albums', label: 'Albums' },
              ]"
            />
            <label class="flex items-center gap-2 text-sm text-muted">
              <input v-model="collection" type="checkbox" /> Collection columns
            </label>
            <SearchField
              class="ml-auto w-[260px]"
              :placeholder="collection ? 'Search the Collection' : 'Search my Library'"
            />
          </header>
          <div
            class="min-h-0 overflow-auto rounded-t-[10px] border border-b-0 border-line bg-panel"
          >
            <SongTable
              v-if="view === 'songs'"
              :songs="rows"
              :sort="sort"
              :selected-ids="selectedIds"
              :playing-id="playingId"
              :collection="collection"
              @sort="(key) => key !== 'position' && sortBy(key)"
              @select="(id) => (selectedIds = new Set([id]))"
            />
            <div v-else class="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-5 p-4">
              <AlbumTile v-for="a in albums" :key="a.title" :title="a.title" :artist="a.artist" />
            </div>
          </div>
          <p
            class="mb-3.5 rounded-b-[10px] border border-line bg-panel py-1.5 text-center text-[13px] text-muted"
          >
            {{ rows.length }} songs, {{ totalHours }} hours
          </p>
        </div>
        <PlayerBar
          class="col-span-2"
          :now-playing="nowPlaying"
          :playing="playing"
          @toggle="playing = !playing"
        />
      </div>

      <h2 class="section">Pieces</h2>
      <div
        class="grid grid-cols-1 gap-8 rounded-2xl border border-line bg-panel p-6 md:grid-cols-3"
      >
        <div>
          <h3 class="piece">Buttons</h3>
          <div class="flex flex-wrap gap-2">
            <BaseButton variant="primary"
              ><Plus :size="16" aria-hidden="true" /> Add to Library</BaseButton
            >
            <BaseButton>Cancel</BaseButton>
            <BaseButton variant="quiet">Show all</BaseButton>
            <BaseButton variant="danger"
              ><Trash2 :size="16" aria-hidden="true" /> 4 songs</BaseButton
            >
            <BaseButton variant="primary" disabled>Disabled</BaseButton>
          </div>
        </div>
        <div>
          <h3 class="piece">Play and more</h3>
          <p class="mb-2 text-sm text-muted">Round buttons play, and the "⋯" menu beside them.</p>
          <div class="flex gap-2">
            <PlayButton label="Play Brothers in Arms" />
            <MenuButton
              label="More for Brothers in Arms"
              :items="[
                { label: 'Play next', action: () => {} },
                { label: 'Add to Up Next', action: () => {} },
                { label: 'Remove Album from my Library', danger: true, action: () => {} },
              ]"
            />
          </div>
        </div>
        <div>
          <h3 class="piece">Work in progress</h3>
          <p class="mb-2 text-sm text-muted">
            In the player's display while background jobs run (on a phone, beside Songs, Albums and
            Artists). It turns until it knows how much there is to do.
          </p>
          <div class="flex items-center gap-4">
            <ProgressRing :done="0" :total="0" />
            <ProgressRing :done="18" :total="40" />
            <ProgressRing :done="38" :total="40" />
          </div>
        </div>
        <div>
          <h3 class="piece">Text input</h3>
          <TextField v-model="playlistName" label="Playlist name" />
        </div>
        <div>
          <h3 class="piece">Star rating</h3>
          <StarRating :value="4" :size="22" show-empty />
          <h3 class="piece mt-6">Member row</h3>
          <MemberRow name="Michael" admin />
        </div>
        <div class="md:col-span-3">
          <h3 class="piece">Album tiles (no artwork yet)</h3>
          <div class="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-5">
            <AlbumTile v-for="a in albums" :key="a.title" :title="a.title" :artist="a.artist" />
          </div>
        </div>
        <div class="max-w-[390px]">
          <h3 class="piece">Songs on a phone</h3>
          <div class="rounded-[10px] border border-line">
            <SongList
              :songs="rows.slice(0, 4)"
              :playing-id="playingId"
              :collection="collection"
              :menu="[{ label: 'Play next', action: () => {} }]"
            />
          </div>
        </div>
        <div class="md:col-span-3">
          <h3 class="piece">Player with nothing playing, while background jobs run</h3>
          <PlayerBar class="rounded-xl">
            <template #jobs>
              <span class="grid h-8 w-8 place-items-center"
                ><ProgressRing :done="18" :total="40"
              /></span>
            </template>
          </PlayerBar>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.section {
  margin: 28px 0 12px;
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 650;
}
.piece {
  margin-bottom: 10px;
  font-size: 14px;
  color: var(--muted);
}
</style>
