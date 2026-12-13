<script setup lang="ts">
// What a Migration will do, before it does anything: the Albums that go
// straight into the Collection, those held back and why, what is put right
// and what is left behind. The Admin chooses what comes along, and no more:
// tags are edited afterwards, in Songelier.
import { computed } from 'vue'

import FolderChoices from './FolderChoices.vue'
import FoldSection from './FoldSection.vue'
import LongList from './LongList.vue'
import MigrationNotes from './MigrationNotes.vue'
import { count, fileSize } from '@/migrate/words'
import { songCount } from '@/music'
import type { Choices, Migration, Plan, PlannedAlbum } from '@/stores/migration'

const props = defineProps<{ plan: Plan; migration: Migration }>()
const emit = defineEmits<{ choose: [choices: Choices] }>()

const straightIn = computed(() => props.plan.albums.filter((a) => !a.reasons.length))
const heldBack = computed(() => props.plan.albums.filter((a) => a.reasons.length))
const left = computed(() => props.plan.left_behind.reduce((sum, l) => sum + l.names.length, 0))

const songsIn = (albums: PlannedAlbum[]) => albums.reduce((sum, a) => sum + a.songs, 0)
const albumsNote = (albums: PlannedAlbum[]) =>
  `${count(albums.length, 'Album')}, ${songCount(songsIn(albums))}`

const lists = computed(() =>
  [
    {
      title: 'Held back',
      albums: heldBack.value,
      about: `Something in their tags would put songs in the wrong place. They wait in ${
        props.migration.mine ? 'your' : `${props.migration.started_by ?? 'the Admin'}’s`
      } Inbox, to be put right there.`,
      open: true,
    },
    { title: 'Straight into the Collection', albums: straightIn.value },
    {
      title: 'Albums left out',
      albums: props.plan.skipped_albums,
      about: 'Tick an Album to take it along after all.',
    },
  ].filter((list) => list.albums.length),
)

function toggleAlbum({ key }: PlannedAlbum) {
  const skipped = props.migration.skip_albums
  emit('choose', {
    skip_albums: skipped.includes(key) ? skipped.filter((k) => k !== key) : [...skipped, key],
  })
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="rounded-2xl border border-line bg-panel px-5 py-4 phone:px-4">
      <p class="font-display text-[22px] font-[650]">
        {{ songCount(plan.songs) }} in {{ count(plan.albums.length, 'Album') }},
        {{ fileSize(plan.size) }}
      </p>
      <p class="mt-1 text-[15px] text-muted">
        {{ count(straightIn.length, 'Album goes', 'Albums go') }} straight into the Collection,
        {{ heldBack.length.toLocaleString() }} held back, {{ left.toLocaleString() }}
        {{ left === 1 ? 'file or song' : 'files and songs' }} left behind.
        <template v-if="plan.no_cover || plan.no_year">
          {{ count(plan.no_cover, 'Album has', 'Albums have') }} no cover and
          {{ plan.no_year.toLocaleString() }} no year, which holds nothing back.
        </template>
      </p>
      <p v-if="plan.history" class="mt-1 text-[15px] text-muted">
        The library file knows {{ songCount(plan.history.played) }} that have been played,
        {{ plan.history.rated.toLocaleString() }} rated,
        {{ plan.history.marked.toLocaleString() }} loved or disliked, and
        {{ count(plan.history.playlists.length, 'playlist') }}.
      </p>
    </div>

    <FoldSection
      v-for="list in lists"
      :key="list.title"
      :title="list.title"
      :note="albumsNote(list.albums)"
      :open="list.open"
    >
      <p v-if="list.about" class="mb-2 max-w-[70ch] text-[15px] text-muted">{{ list.about }}</p>
      <LongList :items="list.albums" v-slot="{ item: album }">
        <label class="flex items-start gap-2.5 py-1 text-[15px] phone:min-h-11 phone:py-2">
          <input
            type="checkbox"
            class="mt-1 size-4 shrink-0 accent-member"
            :checked="!migration.skip_albums.includes(album.key)"
            :disabled="!migration.mine"
            @change="toggleAlbum(album)"
          />
          <span class="min-w-0 break-words">
            <span class="font-bold">{{ album.title || 'No album' }}</span>
            <span class="ml-2 text-muted">
              {{ album.artist || 'No artist' }}, {{ songCount(album.songs) }}
            </span>
            <span v-for="why in album.reasons" :key="why" class="block text-sm text-warning">
              {{ why }}
            </span>
          </span>
        </label>
      </LongList>
    </FoldSection>

    <FoldSection
      v-if="plan.folders.length"
      title="Folders"
      :note="
        migration.skip_folders.length
          ? `${count(migration.skip_folders.length, 'folder')} left out`
          : 'All of them'
      "
    >
      <p class="mb-2 text-[15px] text-muted">Untick a folder to leave out all that is in it.</p>
      <FolderChoices
        :folders="plan.folders"
        :skipped="migration.skip_folders"
        :disabled="!migration.mine"
        @change="(skip_folders) => emit('choose', { skip_folders })"
      />
    </FoldSection>

    <MigrationNotes :plan="plan" :mine="migration.mine" />
  </div>
</template>
