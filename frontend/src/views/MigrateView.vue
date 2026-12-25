<script setup lang="ts">
// Moving a whole music collection in, for Admins: choose a folder on this
// computer, let the browser look through it, see what will happen, and send
// the music. Below are the reports of earlier ones.
import { FolderOpen, Pause } from '@lucide/vue'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import AppDialog from '@/components/AppDialog.vue'
import BaseButton from '@/components/BaseButton.vue'
import FoldSection from '@/components/FoldSection.vue'
import MigrationProgress from '@/components/MigrationProgress.vue'
import MigrationReport from '@/components/MigrationReport.vue'
import MigrationReview from '@/components/MigrationReview.vue'
import ProgressBar from '@/components/ProgressBar.vue'
import { canReadFolders } from '@/migrate/folder'
import { count, fileSize } from '@/migrate/words'
import { formatDate, listLength, songCount } from '@/music'
import { useMembersStore } from '@/stores/members'
import { useMigrationStore } from '@/stores/migration'

const store = useMigrationStore()
const members = useMembersStore()
let following: ReturnType<typeof setInterval>
onMounted(() => {
  store.load()
  members.load()
  following = setInterval(() => store.follow(), 2000)
})
onUnmounted(() => clearInterval(following))

const scanning = computed(() => !store.migration || store.migration.status === 'scan')

// Reading folders takes Chromium, and an address the browser trusts.
const supported = canReadFolders()
// Brave can, but keeps it switched off.
const isBrave = 'brave' in navigator
const trusted = window.isSecureContext !== false

const member = ref<number | null>(null)
watch(
  () => store.migration,
  (now) => (member.value = now?.member_id ?? null),
  { immediate: true },
)
function chooseMember() {
  if (store.migration) store.choose({ member_id: member.value })
}

/** What stays behind when the music goes to nobody's Library. */
const withoutMember = computed(() => {
  const history = store.plan?.history
  if (!store.migration || member.value !== null || !history) return null
  const { played, rated, marked, playlists } = history
  const parts = [
    played && `the plays of ${songCount(played)}`,
    rated && `the ratings of ${songCount(rated)}`,
    marked && `the hearts of ${songCount(marked)}`,
    playlists.length && `${playlists.length} ${playlists.length === 1 ? 'playlist' : 'playlists'}`,
  ].filter(Boolean)
  if (!parts.length) return null
  return parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]
})

const progress = computed(() => {
  const now = store.progress
  if (!now) return null
  if (now.step === 'listing') {
    const files = now.files ? `: ${now.files.toLocaleString()} so far` : ''
    return { text: `Looking for music${files}…`, share: null, left: null }
  }
  const { since, from } = store.reading!
  const read = now.done - from
  const seconds = (Date.now() - since) / 1000
  return {
    text: `Reading songs: ${now.done.toLocaleString()} of ${now.total.toLocaleString()}`,
    share: now.total ? now.done / now.total : null,
    left:
      read >= 20 && now.done < now.total
        ? `About ${listLength((seconds / read) * (now.total - now.done))} left.`
        : null,
  }
})

const heldBack = computed(() => store.plan?.albums.filter((a) => a.reasons.length).length ?? 0)
const canSend = computed(
  () =>
    !!store.migration?.mine &&
    !!store.migration.scanned_at &&
    supported &&
    !!(store.plan?.albums.length || store.plan?.complete_albums.length),
)
const there = computed(() => {
  const { albums = [], complete_albums = [] } = store.plan ?? {}
  return [...albums, ...complete_albums].reduce((sum, a) => sum + a.there, 0)
})

const sending = ref(false)
function send() {
  sending.value = false
  store.send()
}

const discarding = ref(false)
async function discard() {
  discarding.value = false
  await store.discard()
}
</script>

<template>
  <div class="flex max-w-[860px] flex-col gap-5 pb-10">
    <header>
      <h1 class="font-display text-3xl leading-none font-bold tracking-tight">Migrate music</h1>
      <p class="mt-2 max-w-[62ch] text-muted">
        Move a whole music collection into Songelier from a folder on a computer. Songelier looks
        through it first and shows what will happen. Nothing on the computer is changed.
      </p>
    </header>

    <p v-if="store.error" class="text-[15px] text-danger" role="alert">{{ store.error }}</p>

    <p
      v-if="!supported"
      class="max-w-[70ch] rounded-2xl border border-line bg-panel px-5 py-4 phone:px-4"
    >
      <template v-if="trusted && isBrave">
        Brave keeps pages from reading folders unless you allow it. Open brave://flags in a new tab,
        search for "File System Access API", set it to Enabled and restart Brave. Or open this page
        in Chrome or Edge.
      </template>
      <template v-else-if="trusted">
        This browser can't let Songelier read a folder. Open this page in Chrome or Edge, on the
        computer that has the music.
      </template>
      <template v-else>
        Browsers only let a page read a folder at a secure address. Open Songelier at an address
        that starts with https://.
      </template>
    </p>

    <template v-if="store.loaded">
      <section
        v-if="store.migration || supported"
        class="flex flex-col gap-4 rounded-2xl border border-line bg-panel px-5 py-5 phone:px-4"
        aria-label="The folder"
      >
        <div v-if="store.migration" class="flex flex-wrap items-start gap-3">
          <div class="min-w-0 flex-1 phone:basis-full">
            <p class="font-bold break-words">
              <FolderOpen :size="18" class="mr-1 inline text-member" aria-hidden="true" />
              {{ store.migration.folder }}
            </p>
            <p class="text-sm text-muted">
              <template v-if="!store.migration.mine">
                {{
                  store.migration.started_by
                    ? `${store.migration.started_by} is migrating this folder, and is the only one who can go on with it.`
                    : 'The Admin who started this Migration has been removed.'
                }}
              </template>
              <template v-else-if="store.progress || store.sending">
                You can use the rest of Songelier meanwhile, but keep this tab open.
              </template>
              <template v-else-if="!scanning">
                Songelier knows what has arrived. You can go on at any time, also tomorrow.
              </template>
              <template v-else-if="store.migration.scanned_at">
                Scanned {{ formatDate(store.migration.scanned_at) }}.
                {{
                  store.migration.library_file
                    ? `With the library file ${store.migration.library_file.path.split('/').pop()}.`
                    : ''
                }}
              </template>
              <template v-else>
                The scan isn't finished. What has been read is kept, and isn't read again.
              </template>
            </p>
          </div>
          <BaseButton v-if="store.progress" variant="primary" @click="store.stop()">
            <Pause :size="16" fill="currentColor" aria-hidden="true" /> Pause
          </BaseButton>
          <template v-else-if="scanning">
            <BaseButton
              v-if="store.migration.mine && supported"
              :variant="store.migration.scanned_at ? 'secondary' : 'primary'"
              @click="store.scanAgain()"
            >
              {{ store.migration.scanned_at ? 'Look for changes' : 'Go on with the scan' }}
            </BaseButton>
            <BaseButton variant="danger" @click="discarding = true">Discard…</BaseButton>
          </template>
        </div>

        <div v-if="progress" role="status" class="flex flex-col gap-2">
          <p class="text-[15px]">
            {{ progress.text }}
            <span v-if="progress.left" class="text-muted">{{ progress.left }}</span>
          </p>
          <ProgressBar label="Scan progress" :share="progress.share" />
        </div>

        <MigrationProgress
          v-if="store.migration && !scanning"
          :migration="store.migration"
          :supported="supported"
        />

        <div class="flex flex-col gap-1.5">
          <label for="migrate-member" class="text-sm font-bold">Whose music is it?</label>
          <select
            id="migrate-member"
            v-model="member"
            :disabled="store.migration ? !store.migration.mine || !scanning : false"
            class="h-10 w-full max-w-[320px] rounded-[10px] border border-line bg-panel px-3 phone:h-11 phone:text-base"
            @change="chooseMember"
          >
            <option :value="null">Nobody's: only into the Collection</option>
            <option v-for="m in members.members" :key="m.id" :value="m.id">
              {{ m.username }}
            </option>
          </select>
          <p v-if="withoutMember" class="max-w-[70ch] text-sm text-warning" role="status">
            Without a Member these are left behind: {{ withoutMember }}.
          </p>
          <p v-else-if="member !== null && scanning" class="max-w-[70ch] text-sm text-muted">
            The music goes into the Collection, and into this Member's Library with their plays,
            ratings and playlists.
          </p>
        </div>

        <template v-if="!store.migration">
          <p class="max-w-[70ch] text-[15px] text-muted">
            If the music is from iTunes or Apple's Music app, choose the folder that has its library
            file in it too. It knows the plays, ratings and playlists. In Music you make one with
            File, Library, Export Library.
          </p>
          <div>
            <BaseButton variant="primary" @click="store.start(member)">
              <FolderOpen :size="16" aria-hidden="true" /> Choose folder
            </BaseButton>
          </div>
        </template>
        <p
          v-else-if="
            scanning &&
            store.migration.scanned_at &&
            !store.migration.library_file &&
            !store.progress
          "
          class="max-w-[70ch] text-[15px] text-muted"
        >
          There is no iTunes or Music library file in this folder, so plays, ratings and playlists
          can't come along. In Music you make one with File, Library, Export Library: save it in
          this folder, then look for changes.
        </p>
        <p v-if="store.lost" class="text-[15px] text-warning" role="status">
          {{ store.lost.toLocaleString() }}
          {{ store.lost === 1 ? 'file or folder' : 'files or folders' }} couldn't be opened. Look
          for changes to try again.
        </p>
      </section>

      <template v-if="store.migration && scanning && store.plan && !store.progress">
        <div class="flex flex-wrap items-center gap-3">
          <p class="max-w-[70ch] min-w-0 flex-1 text-[15px] text-muted phone:basis-full">
            This is what will happen. Nothing has been sent yet.
          </p>
          <BaseButton
            v-if="canSend"
            variant="primary"
            :disabled="store.starting"
            @click="sending = true"
          >
            {{ store.starting ? 'Making a backup…' : 'Move the music in…' }}
          </BaseButton>
        </div>
        <MigrationReview
          :plan="store.plan"
          :migration="store.migration"
          @choose="(choices) => store.choose(choices)"
        />
      </template>

      <section v-if="store.finished.length" class="flex flex-col gap-3">
        <h2 class="font-display text-xl font-[650]">Earlier Migrations</h2>
        <FoldSection
          v-for="earlier in store.finished"
          :key="earlier.id"
          :title="earlier.watched ? `The Watched folder` : earlier.folder"
          :note="
            earlier.watched
              ? `${formatDate(earlier.finished_at)}: ${count(earlier.albums, 'Album')}`
              : `${earlier.status === 'done' ? '' : 'Stopped '}${formatDate(earlier.finished_at)}, by ${earlier.started_by}: ${count(earlier.albums, 'Album')}`
          "
          :open="earlier.id === store.justFinished"
        >
          <MigrationReport :id="earlier.id" />
        </FoldSection>
      </section>
    </template>
  </div>

  <AppDialog v-if="sending && store.plan" title="Move the music in?" @close="sending = false">
    <p>
      <template v-if="store.plan.albums.length">
        {{ count(store.plan.albums.length, 'Album') }} with {{ songCount(store.plan.songs) }},
        {{ fileSize(store.plan.size) }}, will be copied into the Collection.
      </template>
      <template v-if="there">
        {{ count(there, 'song is', 'songs are') }} in Songelier already and
        {{ there === 1 ? "isn't" : "aren't" }} sent again.
      </template>
      Songelier makes a backup of its database first.
    </p>
    <p v-if="store.plan.albums.length">
      This can take hours. Keep this tab open and the computer awake. You can pause and go on
      another day, and until the last Album is in, you can stop and remove it all again.
    </p>
    <p v-if="heldBack">
      {{
        heldBack === 1
          ? '1 Album is held back: it goes'
          : `${heldBack.toLocaleString()} Albums are held back: they go`
      }}
      into your Inbox instead, for you to put the tags right.
    </p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="sending = false">Cancel</BaseButton>
      <BaseButton variant="primary" @click="send">Move it in</BaseButton>
    </div>
  </AppDialog>
  <AppDialog v-if="discarding" title="Discard the scan?" @close="discarding = false">
    <p>
      What has been read is forgotten, and a new scan starts from the beginning. The music on the
      computer stays as it is.
    </p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="discarding = false">Cancel</BaseButton>
      <BaseButton variant="danger" @click="discard">Discard</BaseButton>
    </div>
  </AppDialog>
</template>
