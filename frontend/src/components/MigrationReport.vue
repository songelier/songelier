<script setup lang="ts">
// The report of a Migration that has ended, for every Admin: what came in,
// what didn't and why, and a file of it to keep.
import { Download } from '@lucide/vue'
import { computed, onMounted, shallowRef } from 'vue'

import FoldSection from './FoldSection.vue'
import LongList from './LongList.vue'
import MigrationNotes from './MigrationNotes.vue'
import { api } from '@/api'
import { count } from '@/migrate/words'
import { songCount } from '@/music'
import type { Report } from '@/stores/migration'

const props = defineProps<{ id: number }>()

const report = shallowRef<Report | null>(null)
const failed = shallowRef(false)
onMounted(async () => {
  try {
    report.value = await api<Report>(`/migrations/${props.id}/report`)
  } catch {
    failed.value = true
  }
})

const summary = computed(() => {
  const { outcome } = report.value!
  if (outcome.removed) return 'It was stopped, and what had arrived was removed again.'
  const where = outcome.member
    ? `the Collection and the Library of ${outcome.member}`
    : 'the Collection'
  const held = outcome.held_back.length
  const inbox = held
    ? ` ${count(held, 'Album')} held back went into the Inbox of ${outcome.started_by}.`
    : ''
  const joined = outcome.member ? `, and joined the Library of ${outcome.member}` : ''
  const there = outcome.there
    ? ` ${count(outcome.there, 'song was', 'songs were')} in the Collection already${joined}.`
    : ''
  const arrived = outcome.songs
    ? `${songCount(outcome.songs)} in ${count(outcome.albums.length, 'Album')} came into ${where}.`
    : 'No new songs came in.'
  const replaced = outcome.replaced.length
    ? ` ${count(outcome.replaced.length, 'song')} got a better file.`
    : ''
  return arrived + replaced + there + inbox
})
// Where the files came from.
const source = computed(() => (report.value!.watched ? 'in the Watched folder' : 'on the computer'))

const heldBack = computed(() => report.value!.plan.albums.filter((a) => a.reasons.length))
const albumLists = computed(() => {
  const { outcome, plan, waiting } = report.value!
  return [
    { title: `Still waiting in the Inbox of ${outcome.started_by}`, albums: waiting },
    { title: 'Came in', albums: outcome.albums },
    { title: 'Not moved, as it was stopped', albums: outcome.not_sent },
    { title: 'Left out', albums: plan.skipped_albums },
  ].filter((list) => list.albums.length)
})
function playlistNote({ made, songs, waiting }: Report['playlists'][number]) {
  if (!made) return 'Not made, as none of its songs came along'
  const coming = waiting.length
    ? `, and ${waiting.length.toLocaleString()} to come from the Inbox`
    : ''
  return songCount(songs) + coming
}
const nameLists = computed(() => {
  const { outcome } = report.value!
  return [
    { title: 'Albums without a cover', names: outcome.no_cover },
    { title: 'Albums without a year', names: outcome.no_year },
  ].filter((list) => list.names.length)
})
</script>

<template>
  <p v-if="failed" class="text-[15px] text-danger" role="alert">Couldn't load the report.</p>
  <div v-else-if="report" class="flex flex-col gap-3">
    <p class="max-w-[70ch] text-[15px]">
      {{ summary }}
      <a
        :href="`/api/migrations/${id}/report.txt`"
        download
        class="inline-flex items-center gap-1 font-bold text-member underline"
      >
        <Download :size="14" aria-hidden="true" /> Download the report
      </a>
    </p>
    <div>
      <FoldSection
        v-if="report.outcome.problems.length"
        plain
        open
        title="Songs that couldn't be moved"
        :note="report.outcome.problems.length.toLocaleString()"
      >
        <LongList :items="report.outcome.problems" v-slot="{ item }">
          <span class="text-[15px] break-words">{{ item.song }}</span>
          <span class="block text-sm text-warning">{{ item.reason }}</span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="report.outcome.replaced.length"
        plain
        title="Better files"
        :note="songCount(report.outcome.replaced.length)"
      >
        <p class="mb-1 max-w-[70ch] text-sm text-muted">
          The program that fills the Watched folder put better files in place of these songs' old
          ones, and the songs now play those. Their ratings, plays and places in playlists stay.
        </p>
        <LongList :items="report.outcome.replaced" v-slot="{ item }">
          <span class="text-[15px] font-bold break-words">{{ item.song }}</span>
          <span class="block text-sm break-words text-muted">{{ item.path }}</span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="report.outcome.not_replaced.length"
        plain
        title="New files that were left alone"
        :note="songCount(report.outcome.not_replaced.length)"
      >
        <p class="mb-1 max-w-[70ch] text-sm text-muted">
          These files are songs that came from the Watched folder before, and the songs kept the
          files they have.
        </p>
        <LongList :items="report.outcome.not_replaced" v-slot="{ item }">
          <span class="text-[15px] font-bold break-words">{{ item.song }}</span>
          <span class="block text-sm text-warning">{{ item.reason }}</span>
          <span class="block text-sm break-words text-muted">{{ item.path }}</span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="report.outcome.better.length"
        plain
        :title="`Better files ${source}`"
        :note="songCount(report.outcome.better.length)"
      >
        <p class="mb-1 max-w-[70ch] text-sm text-muted">
          These songs were in the Collection already, and that file was kept. The one
          {{ source }} looks better. To use it, delete the song from the Collection and import the
          file.
        </p>
        <LongList :items="report.outcome.better" v-slot="{ item }">
          <span class="text-[15px] font-bold break-words">{{ item.song }}</span>
          <span class="ml-2 text-sm text-muted">{{ item.why }}</span>
          <span class="block text-sm break-words text-muted">{{ item.path }}</span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="heldBack.length"
        plain
        title="Held back"
        :note="count(heldBack.length, 'Album')"
      >
        <LongList :items="heldBack" v-slot="{ item }">
          <span class="text-[15px] font-bold break-words">{{ item.title || 'No album' }}</span>
          <span class="ml-2 text-sm text-muted">
            {{ item.artist || 'No artist' }}, {{ songCount(item.songs) }}
          </span>
          <span v-for="why in item.reasons" :key="why" class="block text-sm text-warning">
            {{ why }}
          </span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-for="list in albumLists"
        :key="list.title"
        plain
        :title="list.title"
        :note="count(list.albums.length, 'Album')"
      >
        <LongList :items="list.albums" v-slot="{ item }">
          <span class="text-[15px] font-bold break-words">{{ item.title || 'No album' }}</span>
          <span class="ml-2 text-sm text-muted"
            >{{ item.artist || 'No artist' }}, {{ songCount(item.songs) }}</span
          >
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="report.playlists.length"
        plain
        title="Playlists"
        :note="report.playlists.length.toLocaleString()"
      >
        <LongList :items="report.playlists" v-slot="{ item }">
          <span class="text-[15px] font-bold break-words">{{ item.name }}</span>
          <span class="ml-2 text-sm text-muted">{{ playlistNote(item) }}</span>
          <span
            v-for="(song, n) in item.made ? item.left_out : []"
            :key="n"
            class="block text-sm break-words text-warning"
          >
            Left out: {{ song }}
          </span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-for="list in nameLists"
        :key="list.title"
        plain
        :title="list.title"
        :note="list.names.length.toLocaleString()"
      >
        <LongList :items="list.names" v-slot="{ item }">
          <span class="text-[15px] break-words">{{ item }}</span>
        </LongList>
      </FoldSection>
    </div>
    <MigrationNotes :plan="report.plan" :mine="false" />
  </div>
  <p v-else class="text-[15px] text-muted" role="status">Loading the report…</p>
</template>
