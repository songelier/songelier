<script setup lang="ts">
// The app shell: sidebar, the routed view, and the player bar outside the
// router so navigation never interrupts playback. On a phone, tabs take the
// place of the sidebar, and a small player that of the bar. Bare routes
// (login, the dev style page) render without the shell.
import { computed, onMounted, ref, watch, watchEffect } from 'vue'
import { X } from '@lucide/vue'
import { RouterView, useRoute, useRouter } from 'vue-router'

import AppSidebar from '@/components/AppSidebar.vue'
import DuplicatesDialog from '@/components/DuplicatesDialog.vue'
import JobsIndicator from '@/components/JobsIndicator.vue'
import MiniPlayer from '@/components/MiniPlayer.vue'
import NowPlaying from '@/components/NowPlaying.vue'
import PlayerBar from '@/components/PlayerBar.vue'
import TabBar from '@/components/TabBar.vue'
import UpNextPanel from '@/components/UpNextPanel.vue'
import { added } from '@/additions'
import { applyAppearance } from '@/member'
import { isPhone } from '@/phone'
import { useFeaturesStore } from '@/stores/features'
import { useHealthStore } from '@/stores/health'
import { useInboxStore } from '@/stores/inbox'
import { isActive, useJobsStore } from '@/stores/jobs'
import { usePlayerStore } from '@/stores/player'
import { useBrowseStores } from '@/stores/browse'
import { useMembersStore } from '@/stores/members'
import { useMigrationStore } from '@/stores/migration'
import { NEW_PLAYLIST, usePlaylistsStore } from '@/stores/playlists'
import { useSessionStore } from '@/stores/session'
import { songsSaved } from '@/stores/songChanges'
import { everyTrackList } from '@/stores/trackList'

const route = useRoute()
const router = useRouter()
const health = useHealthStore()
const session = useSessionStore()
const inbox = useInboxStore()
const jobs = useJobsStore()
const player = usePlayerStore()
const playlists = usePlaylistsStore()
const audio = ref<HTMLAudioElement>()
const upNextOpen = ref(false)
// What went wrong with something that has no page of its own to say so.
const problem = ref<string | null>(null)

// Logging in takes a code that is mailed, so they'd better have an address
// that works before they need one.
const features = useFeaturesStore()
const needsEmail = computed(
  () => features.mail && !!session.member && !session.member.email_confirmed,
)

onMounted(() => {
  health.check()
  features.load()
  player.attach(audio.value!)
})
watchEffect(() => applyAppearance(session.member))
// Whose Inbox count the sidebar shows follows who is logged in.
watch(
  () => session.member?.username,
  (username) => {
    problem.value = null
    player.stop()
    for (const list of [...everyTrackList(), ...useBrowseStores()]) list.reset()
    inbox.reset()
    jobs.reset()
    playlists.reset()
    useMembersStore().reset()
    useMigrationStore().reset()
    if (username) {
      inbox.load()
      playlists.load()
      jobs.resume() // such as an Import still running when the page reloaded
    }
  },
  { immediate: true },
)

// A saved Collection edit, a new cover or added songs change what is shown of
// them; an Inbox edit, the song playing from there. Also when it failed, as
// some songs may have been changed by then.
const changesSongs = ['edit_collection', 'edit_tags', 'set_artwork', 'add_to_collection']
watch(
  () => jobs.jobs.filter((job) => changesSongs.includes(job.kind) && !isActive(job)),
  (now, before = []) => {
    const known = new Set(before.map((job) => job.id))
    const finished = now.filter((job) => !known.has(job.id))
    if (!finished.length) return
    void songsSaved({ covers: finished.some((job) => job.kind === 'set_artwork') })
    for (const { kind, error } of finished.filter((job) => job.status === 'failed')) {
      if (kind === 'edit_collection') problem.value = `Couldn't save the tags: ${error}`
      // The Import page says so itself, as it does for adding songs.
      if (kind === 'set_artwork' && route.name !== 'import')
        problem.value = `Couldn't save the cover: ${error}`
    }
  },
)

// Playlists changed from the sidebar, which is on every page. A Playlist's own
// page shows what went wrong with any of them.
function sayIfFailed() {
  problem.value = route.name === 'playlist' ? null : playlists.error
}

// A new Playlist, empty or of songs dropped on "New playlist", opens to be named.
async function newPlaylist(trackIds: number[] = []) {
  const made = await playlists.create(NEW_PLAYLIST, trackIds)
  sayIfFailed()
  if (made)
    await router.push({ name: 'playlist', params: { id: made.id }, query: { rename: null } })
}

async function dropSongs(playlistId: number | null, trackIds: number[]) {
  if (playlistId === null) return newPlaylist(trackIds)
  await playlists.addSongs(playlistId, trackIds)
  sayIfFailed()
}

async function renamePlaylist(id: number, name: string) {
  await playlists.rename(id, name)
  sayIfFailed()
}

// The full player on a phone has an address, so that Back closes it.
const PLAYER = '#player'
const fullPlayer = computed(() => isPhone.value && !!player.nowPlaying && route.hash === PLAYER)

function closePlayer() {
  if (window.history.state?.back) router.back()
  else router.replace({ query: route.query, hash: '' })
}
// Nothing playing (any more), such as after a reload: not its address either.
watch(
  () => route.hash === PLAYER && !player.nowPlaying,
  (stale) => stale && router.replace({ query: route.query, hash: '' }),
  { immediate: true },
)

async function logOut() {
  if (await session.logout()) await router.push({ name: 'login' })
  else problem.value = "Couldn't log out. Try again."
}
</script>

<template>
  <!-- Outside the v-if, so the audio survives every route. -->
  <audio ref="audio" preload="auto"></audio>
  <RouterView v-if="route.meta.bare" />
  <div v-else class="grid h-dvh grid-cols-[272px_1fr] grid-rows-[auto_1fr_auto] phone:grid-cols-1">
    <div class="col-span-2 row-start-1 phone:col-span-1 text-center text-sm">
      <p v-if="health.status === 'unreachable'" class="bg-ink px-4 py-2 text-panel" role="alert">
        Can't reach the server. Check that it's running, then reload the page.
      </p>
      <div
        v-if="problem"
        class="flex items-center justify-center gap-2 bg-danger-soft px-4 py-1 text-danger"
        role="alert"
      >
        <span class="min-w-0 break-words">{{ problem }}</span>
        <button
          class="grid size-8 shrink-0 place-items-center rounded-lg hover:bg-danger/10 phone:size-11"
          aria-label="Close"
          @click="problem = null"
        >
          <X :size="16" aria-hidden="true" />
        </button>
      </div>
      <p v-if="needsEmail" class="bg-member-soft px-4 py-2 break-words" role="status">
        Next time you log in, we'll mail you a code.
        <RouterLink :to="{ name: 'settings', hash: '#email' }" class="font-bold text-member">
          {{
            session.member?.email
              ? `Confirm that ${session.member.email} is your address`
              : 'Add your email address'
          }}
        </RouterLink>
      </p>
    </div>
    <AppSidebar
      v-if="!isPhone"
      class="row-start-2"
      :playlists="playlists.playlists"
      :member-name="session.member?.username"
      :inbox-count="inbox.count"
      :admin="session.member?.admin"
      @log-out="logOut"
      @new-playlist="newPlaylist()"
      @drop-songs="dropSongs"
      @rename="renamePlaylist"
    />
    <main class="row-start-2 min-h-0 overflow-auto px-5 pt-[18px] phone:px-4">
      <!-- A page per route: Songs, Albums and the Collection's songs share a
           component, which picks its list once. Going from one Album to
           another keeps the page, which reloads for the new Album. -->
      <RouterView :key="String(route.name)" />
    </main>
    <div v-if="isPhone" class="row-start-3">
      <MiniPlayer @open="router.push({ query: route.query, hash: PLAYER })" />
      <TabBar
        :member-name="session.member?.username"
        :admin="session.member?.admin"
        :inbox-count="inbox.count"
        @log-out="logOut"
      />
      <NowPlaying v-if="fullPlayer" @close="closePlayer" />
    </div>
    <div v-else class="relative col-span-2 row-start-3">
      <UpNextPanel
        v-if="upNextOpen"
        class="absolute right-5 bottom-full z-20 mb-2"
        @close="upNextOpen = false"
      />
      <PlayerBar
        :now-playing="player.nowPlaying"
        :playing="player.playing"
        :volume="player.volume"
        :error="player.error ?? undefined"
        :can-go-next="player.canGoNext"
        :shuffle="player.shuffle"
        :repeat="player.repeat"
        :up-next-open="upNextOpen"
        @toggle="player.toggle"
        @previous="player.previous"
        @next="player.next"
        @seek="player.seek"
        @volume="player.setVolume"
        @shuffle="player.setShuffle(!player.shuffle)"
        @repeat="player.cycleRepeat"
        @up-next="upNextOpen = !upNextOpen"
      >
        <template #jobs><JobsIndicator /></template>
      </PlayerBar>
    </div>
    <DuplicatesDialog
      v-if="playlists.duplicates"
      :question="playlists.duplicates"
      @answer="playlists.answerDuplicates"
    />
    <component :is="layer" v-for="(layer, i) in added.layers" :key="i" />
  </div>
</template>
