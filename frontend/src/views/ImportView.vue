<script setup lang="ts">
import { Upload, X } from '@lucide/vue'
import { computed, onMounted, ref, watch } from 'vue'

import AppDialog from '@/components/AppDialog.vue'
import BaseButton from '@/components/BaseButton.vue'
import InboxActions from '@/components/InboxActions.vue'
import InboxAlbums from '@/components/InboxAlbums.vue'
import InboxSongs from '@/components/InboxSongs.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import TagEditor from '@/components/TagEditor.vue'
import { inboxSongs, type InboxSort, type InboxSortKey } from '@/inboxSongs'
import { isPhone } from '@/phone'
import { useSelection } from '@/selection'
import { inboxSongRow, useInboxStore, type InboxTrack, type TagChanges } from '@/stores/inbox'
import { describeJob, isActive, type Job } from '@/stores/jobs'
import { usePlayerStore } from '@/stores/player'
import { usePreferencesStore } from '@/stores/preferences'

// The demo build puts an explanation in the drop zone's place (src/demo).
defineSlots<{ intake?(props: { compact: boolean }): unknown }>()

const inbox = useInboxStore()
onMounted(() => inbox.load())

const picker = ref<HTMLInputElement>()
const dragging = ref(false)
const error = ref<string | null>(null)
const busy = ref(false)

// Files can be dropped again while an Import runs; the newest one is shown.
// The drop zone shrinks to a line once the Inbox has songs.
const compact = computed(() => inbox.albums.length > 0)
const importing = computed(() => inbox.uploading > 0 || isActive(inbox.importJob))
const result = computed(() =>
  !inbox.uploading && inbox.importJob?.status === 'done' ? inbox.importJob.result : null,
)
const progress = computed(() => {
  if (inbox.uploading) return `Uploading ${files(inbox.uploading)}…`
  return inbox.importJob ? `${describeJob(inbox.importJob)}…` : ''
})

function importFiles(list: FileList | null | undefined) {
  if (!list?.length) return
  error.value = null
  inbox.importFiles([...list])
  if (picker.value) picker.value.value = ''
}

function drop(event: DragEvent) {
  dragging.value = false
  importFiles(event.dataTransfer?.files)
}

async function run(action: () => Promise<string | null>) {
  busy.value = true
  error.value = await action()
  busy.value = false
}

// The Inbox Album by Album, or as one list of songs.
const preferences = usePreferencesStore()
const asSongs = computed(() => preferences.inboxView === 'songs')
const sort = ref<InboxSort>({ key: 'album', descending: false })
const songList = computed(() => inboxSongs(inbox.albums, sort.value))

function sortBy(key: InboxSortKey) {
  sort.value = { key, descending: sort.value.key === key && !sort.value.descending }
}

// Selecting songs, as in the song lists. Songs that leave the Inbox leave
// the selection too.
const tracks = computed(() =>
  asSongs.value ? songList.value.map((s) => s.track) : inbox.albums.flatMap((a) => a.tracks),
)
const { selected, select, clear } = useSelection(() => tracks.value.map((t) => String(t.id)))
const selectedIds = () =>
  tracks.value.filter((t) => selected.value.has(String(t.id))).map((t) => t.id)
watch(tracks, (now) => {
  const present = new Set(now.map((t) => String(t.id)))
  if ([...selected.value].some((id) => !present.has(id))) {
    selected.value = new Set([...selected.value].filter((id) => present.has(id)))
  }
})

// Playing songs from the Inbox, to hear them before adding them, in the order
// shown. `name` is what the player says they play from.
const player = usePlayerStore()

function play(ids: number[], name: string) {
  const rows = tracks.value.filter((t) => ids.includes(t.id)).map(inboxSongRow)
  if (rows[0]) player.playList(rows, rows[0].id, name)
}

// Discarding deletes the files, so it asks first about these songs.
const discarding = ref<number[] | null>(null)

function discard() {
  const ids = discarding.value!
  discarding.value = null
  run(() => inbox.discard(ids))
}

// Editing tags: the editor is open on these songs.
const editing = ref<InboxTrack[] | null>(null)
const saving = ref(false)
const editError = ref<string | null>(null)
// Opened from "No artwork": start by finding a cover online.
const findCover = ref(false)

function edit(ids: number[], find = false) {
  editError.value = null
  findCover.value = find
  editing.value = tracks.value.filter((t) => ids.includes(t.id))
}

async function saveTags(changes: TagChanges, cover: File | null) {
  saving.value = true
  const ids = editing.value!.map((t) => t.id)
  editError.value =
    (Object.keys(changes).length ? await inbox.editTags(ids, changes) : null) ??
    (cover ? await inbox.setArtwork(ids, cover) : null)
  saving.value = false
  if (!editError.value) editing.value = null
}

// What the jobs on these songs are doing, or why the latest failed.
function status(jobs: Job[], failure: string) {
  const job = jobs.find(isActive) ?? jobs.at(-1)
  if (isActive(job)) return [{ text: `${describeJob(job!)}…`, failed: false }]
  return job?.status === 'failed' ? [{ text: `${failure}: ${job.error}`, failed: true }] : []
}
const statuses = computed(() => [
  ...status(inbox.tagJobs, "Couldn't save the tags"),
  ...status(inbox.addJobs, "Couldn't add the songs to the Collection"),
])

const idsToAdd = computed(() => tracks.value.map((t) => t.id).filter((id) => !inbox.adding.has(id)))

function songs(n: number) {
  return `${n} ${n === 1 ? 'song' : 'songs'}`
}

function files(n: number) {
  return `${n} ${n === 1 ? 'file' : 'files'}`
}
</script>

<template>
  <div class="flex flex-col gap-6 pb-10">
    <section aria-labelledby="inbox-heading" class="flex flex-col gap-4">
      <div class="flex flex-wrap items-center gap-4">
        <div class="flex-1 phone:basis-full">
          <h1
            id="inbox-heading"
            class="font-display text-3xl leading-none font-bold tracking-tight"
          >
            Your Inbox
          </h1>
          <p class="mt-2 text-sm text-muted">
            {{ inbox.count ? `${songs(inbox.count)} waiting` : 'Nothing waiting.' }}
          </p>
        </div>
        <SegmentedControl
          v-if="inbox.albums.length"
          :model-value="preferences.inboxView"
          label="Show the Inbox as"
          :options="[
            { value: 'songs', label: 'Songs' },
            { value: 'albums', label: 'Albums' },
          ]"
          @choose="preferences.setInboxView"
        />
        <!-- A single Album has a button of its own. -->
        <BaseButton
          v-if="inbox.albums.length > (asSongs ? 0 : 1)"
          variant="primary"
          :disabled="busy || !idsToAdd.length"
          @click="run(() => inbox.addToCollection(idsToAdd))"
        >
          Add everything to Collection
        </BaseButton>
      </div>
      <!-- Large while the Inbox is empty; a single line once it has songs, so
           they come first. -->
      <slot name="intake" :compact="compact">
        <div
          class="flex items-center rounded-2xl border-2 border-dashed"
          :class="[
            compact ? 'gap-3 px-4 py-2' : 'flex-col gap-3 p-8 text-center phone:p-5',
            dragging ? 'border-member bg-member-soft' : 'border-line bg-panel',
          ]"
          @dragenter.prevent="dragging = true"
          @dragover.prevent="dragging = true"
          @dragleave.self="dragging = false"
          @drop.prevent="drop"
        >
          <Upload :size="compact ? 18 : 28" class="shrink-0 text-member" aria-hidden="true" />
          <div
            v-if="importing"
            :class="
              compact
                ? 'flex min-h-8 flex-1 items-center gap-3'
                : 'flex w-full max-w-[360px] flex-col gap-2'
            "
            role="status"
          >
            <p class="font-bold" :class="{ 'text-sm': compact }">{{ progress }}</p>
            <div
              class="h-1.5 overflow-hidden rounded-full bg-line"
              :class="{ 'w-40 shrink-0': compact }"
              role="progressbar"
              aria-label="Import progress"
              :aria-valuemax="inbox.importJob?.total || undefined"
              :aria-valuenow="inbox.importJob?.total ? inbox.importJob.done : undefined"
            >
              <div
                class="h-full rounded-full bg-member transition-[width]"
                :class="{ 'w-1/3 animate-pulse': !inbox.importJob?.total }"
                :style="
                  inbox.importJob?.total
                    ? { width: `${(100 * inbox.importJob.done) / inbox.importJob.total}%` }
                    : {}
                "
              />
            </div>
            <p v-if="!compact" class="text-sm text-muted">
              It carries on if you leave this page. The songs appear below as they arrive.
            </p>
          </div>
          <template v-else>
            <p class="font-bold" :class="{ 'flex-1 text-sm': compact }">
              {{ isPhone ? 'Songs or a zip' : 'Drop songs or a zip here' }}
            </p>
            <BaseButton :small="compact" @click="picker?.click()">Choose files</BaseButton>
            <p v-if="!compact" class="max-w-[56ch] text-sm text-muted">
              MP3, AAC, Apple Lossless, FLAC, Ogg and Opus, or a zip of them, such as a Bandcamp
              download. A cover image next to the songs becomes their artwork.
            </p>
          </template>
          <input
            ref="picker"
            type="file"
            multiple
            accept="audio/*,.m4a,.flac,.ogg,.opus,.zip,image/jpeg,image/png"
            class="hidden"
            @change="importFiles(($event.target as HTMLInputElement).files)"
          />
        </div>
      </slot>

      <div
        v-if="result || error || inbox.importError || inbox.importJob?.status === 'failed'"
        role="status"
        class="flex flex-col gap-1 text-[15px]"
      >
        <p v-if="error" class="text-danger">{{ error }}</p>
        <p v-if="inbox.importError" class="text-danger">{{ inbox.importError }}</p>
        <p v-if="inbox.importJob?.status === 'failed'" class="text-danger">
          The Import stopped: {{ inbox.importJob.error }}
        </p>
        <template v-if="result">
          <p>Imported {{ songs(result.added) }} into your Inbox.</p>
          <p v-for="skip in result.skipped" :key="skip.name" class="text-warning">
            Skipped {{ skip.name }}: {{ skip.reason }}
          </p>
          <details v-if="result.ignored.length" class="text-sm text-muted">
            <summary class="cursor-pointer">
              Left out {{ files(result.ignored.length) }} that
              {{ result.ignored.length === 1 ? "isn't" : "aren't" }} music
            </summary>
            <ul class="mt-1 ml-5 list-disc">
              <li v-for="name in result.ignored" :key="name">{{ name }}</li>
            </ul>
          </details>
        </template>
      </div>
      <p
        v-for="line in statuses"
        :key="line.text"
        role="status"
        class="text-sm"
        :class="line.failed ? 'text-danger' : 'text-muted'"
      >
        {{ line.text }}
      </p>
      <div v-if="inbox.albums.length" class="rounded-2xl border border-line bg-panel">
        <InboxSongs
          v-if="asSongs"
          :songs="songList"
          :sort="sort"
          :selected-ids="selected"
          :adding="inbox.adding"
          @sort="sortBy"
          @select="select"
          @edit="edit"
        />
        <InboxAlbums
          v-else
          :albums="inbox.albums"
          :selected-ids="selected"
          :busy="busy"
          :adding="inbox.adding"
          @select="select"
          @edit="edit"
          @find-cover="(ids) => edit(ids, true)"
          @add="(ids) => run(() => inbox.addToCollection(ids))"
          @discard="(ids) => run(() => inbox.discard(ids))"
          @play="play"
        />
      </div>

      <div
        v-if="selected.size"
        class="sticky bottom-0 z-10 flex min-h-12 items-center gap-2 rounded-xl border border-line bg-panel px-4 shadow-lg phone:bottom-2 phone:flex-wrap phone:py-2"
        role="toolbar"
        aria-label="Selected songs"
      >
        <span class="mr-auto text-sm font-bold phone:w-full">{{ selected.size }} selected</span>
        <InboxActions
          name="the selected songs"
          :busy="busy"
          @play="play(selectedIds(), 'Inbox')"
          @add="run(() => inbox.addToCollection(selectedIds()))"
          @edit="edit(selectedIds())"
          @discard="discarding = selectedIds()"
        />
        <button
          class="grid size-8 place-items-center rounded-full text-muted hover:bg-member-soft phone:size-11"
          aria-label="Clear the selection"
          title="Clear the selection"
          @click="clear"
        >
          <X :size="16" aria-hidden="true" />
        </button>
      </div>
    </section>

    <AppDialog
      v-if="discarding"
      :title="`Discard ${songs(discarding.length)} and ${discarding.length === 1 ? 'its file' : 'their files'}?`"
      @close="discarding = null"
    >
      <p class="text-[15px] font-bold">This can't be undone.</p>
      <div class="flex justify-end gap-2">
        <BaseButton @click="discarding = null">Cancel</BaseButton>
        <BaseButton variant="danger" :disabled="busy" @click="discard">Discard</BaseButton>
      </div>
    </AppDialog>

    <TagEditor
      v-if="editing"
      :songs="editing"
      :find-cover="findCover"
      :busy="saving"
      :error="editError"
      @save="saveTags"
      @close="editing = null"
    />
  </div>
</template>
