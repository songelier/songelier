<script setup lang="ts">
// The Collection's filters, in every view: only what isn't in my Library, and
// only what came in during the last 7, 30 or 90 days. Each is a chip that
// turns on and off; the spans exclude each other. They live in the address
// (browse.ts), so Back, reloading and links keep them.
import { ListFilter } from '@lucide/vue'
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { ADDED_DAYS, type CollectionFilters, filterQuery, filtersOf } from '@/stores/browse'

const route = useRoute()
const router = useRouter()
const filters = computed(() => filtersOf(route.query))

function change(changes: CollectionFilters) {
  const query = { ...route.query }
  delete query['not-in-library']
  delete query.added
  router.push({ query: { ...query, ...filterQuery({ ...filters.value, ...changes }) } })
}

const chip = (on: boolean) => [
  'flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm phone:min-h-11',
  on ? 'border-ink bg-ink text-panel' : 'border-line bg-panel hover:bg-mist',
]
</script>

<template>
  <div class="flex flex-wrap items-center gap-2" role="group" aria-label="Filters">
    <button
      type="button"
      :aria-pressed="!!filters.notInLibrary"
      :class="chip(!!filters.notInLibrary)"
      @click="change({ notInLibrary: !filters.notInLibrary })"
    >
      <ListFilter :size="14" aria-hidden="true" />
      Not in my Library
    </button>
    <div class="ml-2 flex items-center gap-2 phone:ml-0">
      <span class="text-sm text-muted">Added in the last</span>
      <button
        v-for="days in ADDED_DAYS"
        :key="days"
        type="button"
        :aria-pressed="filters.addedDays === days"
        :class="chip(filters.addedDays === days)"
        @click="change({ addedDays: filters.addedDays === days ? undefined : days })"
      >
        {{ days }} days
      </button>
    </div>
  </div>
</template>
