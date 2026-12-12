<script setup lang="ts">
// My Library / Collection is the main switch; Playlists below; the Member row
// sits quietly at the bottom. Songs dragged onto a Playlist are added to it,
// and onto "New playlist" make a new one of them.
import { ListMusic, Plus, Upload } from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import MemberRow from './MemberRow.vue'
import MenuButton, { type MenuItem } from './MenuButton.vue'
import { carriesSongs, droppedSongs } from '@/dragSongs'
import { type BrowseView, browseRoute, type Scope, searchOf } from '@/stores/browse'
import { usePreferencesStore } from '@/stores/preferences'

defineProps<{
  playlists: { id: number; name: string }[]
  memberName?: string
  admin?: boolean
  inboxCount?: number
}>()
const emit = defineEmits<{
  logOut: []
  newPlaylist: []
  /** Songs dropped on a Playlist, or on "New playlist" (null). */
  dropSongs: [playlistId: number | null, trackIds: number[]]
  /** A Playlist renamed here, in place. */
  rename: [playlistId: number, name: string]
}>()

// The Playlist (or 'new') that dragged songs are over.
const dropTarget = ref<number | 'new' | null>(null)

function onDragOver(event: DragEvent, target: number | 'new') {
  if (!carriesSongs(event)) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy'
  dropTarget.value = target
}

function onDrop(event: DragEvent, target: number | 'new') {
  event.preventDefault()
  dropTarget.value = null
  const songs = droppedSongs(event)
  if (songs?.trackIds.length) emit('dropSongs', target === 'new' ? null : target, songs.trackIds)
}

// Switching between them keeps the view and the search: Albums stay Albums,
// and a search of my Library becomes a search of the Collection. Both are
// remembered while another page is open, such as a Playlist or Settings.
// The view is also saved with the Member's preferences (ticket 25); the
// search only lasts the visit.
const route = useRoute()
const preferences = usePreferencesStore()
const last = ref<{ view: BrowseView; search: string }>({ view: preferences.view, search: '' })
watch(
  () => route.fullPath,
  () => {
    if (!route.meta.view) return
    last.value = { view: route.meta.view, search: searchOf(route.query) }
    preferences.setView(route.meta.view)
  },
  { immediate: true },
)
const scopes = computed(() =>
  (
    [
      { scope: 'library', name: 'My Library', hint: 'Music you picked' },
      { scope: 'collection', name: 'Collection', hint: "Everyone's music" },
    ] as { scope: Scope; name: string; hint: string }[]
  ).map((s) => ({
    ...s,
    to: browseRoute(s.scope, last.value.view, last.value.search),
    active: route.meta.scope === s.scope,
  })),
)

// The same as the Playlist page's "⋯". Renaming happens right here, in
// place; deleting goes to the Playlist, which asks first.
const router = useRouter()
const renaming = ref<number | null>(null)
const draft = ref('')
// In the list, so Vue gives an array: there's only ever one.
const nameField = ref<HTMLInputElement[]>([])

function playlistMenu(playlist: { id: number; name: string }): MenuItem[] {
  return [
    { label: 'Rename…', action: () => startRename(playlist) },
    {
      label: 'Delete Playlist…',
      danger: true,
      action: () =>
        router.push({ name: 'playlist', params: { id: playlist.id }, query: { delete: null } }),
    },
  ]
}

async function startRename(playlist: { id: number; name: string }) {
  draft.value = playlist.name
  renaming.value = playlist.id
  // After the closing menu has given the focus back to its button.
  await nextTick()
  nameField.value[0]?.focus()
  nameField.value[0]?.select()
}

function saveName(playlist: { id: number; name: string }) {
  if (renaming.value !== playlist.id) return
  renaming.value = null
  const wanted = draft.value.trim()
  if (wanted && wanted !== playlist.name) emit('rename', playlist.id, wanted)
}
</script>

<template>
  <aside
    class="flex min-h-0 flex-col gap-2 overflow-auto border-r border-line bg-panel px-4 py-[18px]"
  >
    <nav class="flex flex-col gap-1" aria-label="Browse">
      <RouterLink
        v-for="scope in scopes"
        :key="scope.name"
        :to="scope.to"
        class="scope flex flex-col rounded-[10px] border-l-4 border-transparent px-3.5 py-2.5 hover:bg-mist"
        :class="{ 'scope-active': scope.active }"
        :aria-current="scope.active ? 'page' : undefined"
      >
        <span class="font-display text-[22px] leading-tight font-[650] tracking-tight">{{
          scope.name
        }}</span>
        <span class="text-sm text-muted">{{ scope.hint }}</span>
      </RouterLink>
    </nav>

    <h2 class="mx-3.5 mt-4 mb-0.5 font-display text-[15px] font-[650] text-muted">Playlists</h2>
    <ul>
      <li v-for="playlist in playlists" :key="playlist.id" class="group relative">
        <input
          v-if="renaming === playlist.id"
          ref="nameField"
          v-model="draft"
          aria-label="Playlist name"
          maxlength="200"
          class="w-full rounded-lg border border-member bg-panel px-3.5 py-[6px]"
          @keydown.enter.prevent="saveName(playlist)"
          @keydown.esc.prevent="renaming = null"
          @blur="saveName(playlist)"
        />
        <RouterLink
          v-else
          :to="{ name: 'playlist', params: { id: playlist.id } }"
          class="flex w-full items-center gap-2.5 rounded-lg py-[7px] pr-10 pl-3.5 text-left hover:bg-mist"
          :class="{ 'drop-target': dropTarget === playlist.id }"
          active-class="playlist-active"
          @dragover="onDragOver($event, playlist.id)"
          @dragleave="dropTarget = null"
          @drop="onDrop($event, playlist.id)"
        >
          <ListMusic :size="16" aria-hidden="true" class="shrink-0" />
          <span class="truncate">{{ playlist.name }}</span>
        </RouterLink>
        <!-- The Playlist page's own menu, shown on hover or focus, and kept
             above the Playlists below it while open. -->
        <div
          v-if="renaming !== playlist.id"
          class="absolute top-1 right-1 opacity-0 group-hover:opacity-100 focus-within:opacity-100 has-[[aria-expanded=true]]:z-10 has-[[aria-expanded=true]]:opacity-100"
        >
          <MenuButton
            :label="`More for ${playlist.name}`"
            :items="playlistMenu(playlist)"
            small
            end
          />
        </div>
      </li>
      <li>
        <button
          class="flex w-full items-center gap-2.5 rounded-lg px-3.5 py-[7px] text-left text-member hover:bg-mist"
          :class="{ 'drop-target': dropTarget === 'new' }"
          @click="emit('newPlaylist')"
          @dragover="onDragOver($event, 'new')"
          @dragleave="dropTarget = null"
          @drop="onDrop($event, 'new')"
        >
          <Plus :size="16" aria-hidden="true" /> New playlist
        </button>
      </li>
    </ul>

    <RouterLink
      :to="{ name: 'import' }"
      class="mt-auto inline-flex h-10 w-full items-center justify-center gap-2 rounded-[10px] border border-line bg-panel px-4 font-bold whitespace-nowrap hover:bg-mist"
      active-class="border-member"
    >
      <Upload :size="16" aria-hidden="true" /> Import music
      <span
        v-if="inboxCount"
        class="rounded-full bg-member px-1.5 text-xs leading-5 text-on-member"
        :title="`${inboxCount} waiting in your Inbox`"
      >
        {{ inboxCount }}<span class="sr-only"> waiting in your Inbox</span>
      </span>
    </RouterLink>
    <MemberRow v-if="memberName" :name="memberName" :admin="admin" @log-out="emit('logOut')" />
  </aside>
</template>

<style scoped>
.scope-active {
  background: var(--color-member-soft);
  border-left-color: var(--member);
}
.playlist-active {
  background: var(--color-member-soft);
  font-weight: 700;
}
/* Songs dragged over: they'd go here. */
.drop-target {
  background: var(--member);
  color: var(--on-member);
}
</style>
