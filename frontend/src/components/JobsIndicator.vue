<script setup lang="ts">
// Shown while any of the Member's background jobs runs (an Import, later tag
// edits): a ring filling up for all of them together. Pointing at it says
// what is going on; clicking goes to where the work shows.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import ProgressRing from './ProgressRing.vue'
import { describeJob, jobRoute, useJobsStore } from '@/stores/jobs'

const jobs = useJobsStore()

const done = computed(() => jobs.active.reduce((sum, job) => sum + job.done, 0))
// Unknown (0) while any job still works out how much there is to do.
const total = computed(() =>
  jobs.active.some((job) => !job.total) ? 0 : jobs.active.reduce((sum, job) => sum + job.total, 0),
)
const label = computed(() => jobs.active.map(describeJob).join(', '))
const target = computed(() => jobs.active.map(jobRoute).find(Boolean) ?? null)
</script>

<template>
  <template v-if="jobs.active.length">
    <RouterLink
      v-if="target"
      :to="target"
      class="grid h-8 w-8 place-items-center rounded-lg hover:bg-mist"
      :title="label"
      :aria-label="label"
    >
      <ProgressRing :done="done" :total="total" />
    </RouterLink>
    <span
      v-else
      class="grid h-8 w-8 place-items-center"
      role="img"
      :title="label"
      :aria-label="label"
    >
      <ProgressRing :done="done" :total="total" />
    </span>
  </template>
</template>
