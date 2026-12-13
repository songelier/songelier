<script setup lang="ts">
// What a Migration puts right on the way, and what it leaves behind: the same
// in the review before it and in the report after.
import { computed } from 'vue'

import FoldSection from './FoldSection.vue'
import LongList from './LongList.vue'
import { count } from '@/migrate/words'
import { songCount } from '@/music'
import type { Plan } from '@/stores/migration'

const props = defineProps<{ plan: Plan; mine: boolean }>()

const left = computed(() => props.plan.left_behind.reduce((sum, l) => sum + l.names.length, 0))
const corrected = computed(
  () =>
    props.plan.tidied.reduce((sum, t) => sum + t.songs, 0) +
    props.plan.years.reduce((sum, y) => sum + y.songs, 0) +
    props.plan.joined.reduce((sum, j) => sum + j.songs, 0) +
    props.plan.genres_cleared,
)
</script>

<template>
  <FoldSection
    v-if="corrected"
    title="Put right on the way"
    :note="`In Songelier only, not on ${mine ? 'this' : 'the'} computer`"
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
      {{ count(plan.other_files, "other file that isn't music", "other files that aren't music") }}
    </p>
  </FoldSection>
</template>
