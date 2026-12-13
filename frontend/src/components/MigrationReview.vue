<script setup lang="ts">
// What a Migration will do, before it does anything: the Albums that go
// straight into the Collection, those held back and why, what is put right
// and what is left behind. The Admin chooses what comes along, and no more:
// tags are edited afterwards, in Songelier.
import { computed } from 'vue'

import FolderChoices from './FolderChoices.vue'
import FoldSection from './FoldSection.vue'
import LongList from './LongList.vue'
import { songCount } from '@/music'
import type { Choices, Migration, Plan, PlannedAlbum } from '@/stores/migration'

const props = defineProps<{ plan: Plan; migration: Migration }>()
const emit = defineEmits<{ choose: [choices: Choices] }>()

const straightIn = computed(() => props.plan.albums.filter((a) => !a.reasons.length))
const heldBack = computed(() => props.plan.albums.filter((a) => a.reasons.length))
const left = computed(() => props.plan.left_behind.reduce((sum, l) => sum + l.names.length, 0))
const corrected = computed(
  () =>
    props.plan.tidied.reduce((sum, t) => sum + t.songs, 0) +
    props.plan.years.reduce((sum, y) => sum + y.songs, 0) +
    props.plan.joined.reduce((sum, j) => sum + j.songs, 0) +
    props.plan.genres_cleared,
)

function count(n: number, one: string, more = `${one}s`): string {
  return `${n.toLocaleString()} ${n === 1 ? one : more}`
}

function size(bytes: number): string {
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.ceil(bytes / 1e6)} MB`
}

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
        {{ size(plan.size) }}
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

    <FoldSection
      v-if="corrected"
      title="Put right on the way"
      :note="`In Songelier only, not on ${migration.mine ? 'this' : 'the'} computer`"
    >
      <FoldSection
        v-if="plan.tidied.length"
        plain
        title="Stray spaces and garbled dashes"
        :note="count(plan.tidied.length, 'name')"
      >
        <LongList :items="plan.tidied" v-slot="{ item }">
          <span class="text-[15px] break-words">{{ item.new }}</span>
          <span class="text-sm text-muted">, {{ songCount(item.songs) }}</span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="plan.joined.length"
        plain
        title="Split Albums brought together"
        :note="count(plan.joined.length, 'Album')"
      >
        <LongList :items="plan.joined" v-slot="{ item }">
          <span class="text-[15px] break-words">{{ item.album }}</span>
          <span class="text-sm text-muted">, {{ songCount(item.songs) }} brought in</span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="plan.years.length"
        plain
        title="The year the rest of the Album has"
        :note="count(plan.years.length, 'Album')"
      >
        <LongList :items="plan.years" v-slot="{ item }">
          <span class="text-[15px] break-words">{{ item.album }}</span>
          <span class="text-sm text-muted">, {{ songCount(item.songs) }}</span>
        </LongList>
      </FoldSection>
      <p v-if="plan.genres_cleared" class="py-1.5">
        <span class="font-bold">Genre "255" removed</span>
        <span class="ml-2 text-sm text-muted">{{ songCount(plan.genres_cleared) }}</span>
      </p>
    </FoldSection>

    <FoldSection
      v-if="left || plan.other_files || plan.history?.smart_playlists.length"
      title="Left behind"
      :note="`${left.toLocaleString()} ${left === 1 ? 'file or song' : 'files and songs'}`"
    >
      <FoldSection
        v-for="{ reason, names } in plan.left_behind"
        :key="reason"
        plain
        :title="reason"
        :note="names.length.toLocaleString()"
      >
        <LongList :items="names" v-slot="{ item }">
          <span class="text-sm break-words">{{ item }}</span>
        </LongList>
      </FoldSection>
      <FoldSection
        v-if="plan.history?.smart_playlists.length"
        plain
        title="Smart playlists"
        :note="plan.history.smart_playlists.length.toLocaleString()"
      >
        <LongList :items="plan.history.smart_playlists" v-slot="{ item }">
          <span class="text-sm break-words">{{ item }}</span>
        </LongList>
      </FoldSection>
      <p v-if="plan.other_files" class="py-1.5 text-[15px] text-muted">
        {{
          count(plan.other_files, "other file that isn't music", "other files that aren't music")
        }}
      </p>
    </FoldSection>
  </div>
</template>
