<script setup lang="ts">
// Discover's round button for downloading an Album or a song into my Inbox:
// a download arrow, a ring while it downloads, then a ✓ leading to the Inbox.
// A crossed-out circle when its artist doesn't allow downloading it.
import { Ban, Check, Download } from '@lucide/vue'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import ProgressRing from './ProgressRing.vue'
import type { DownloadState } from '@/discoverDownloads'
import type { Job } from '@/stores/jobs'

const props = defineProps<{
  state: DownloadState
  /** What it downloads, such as the Album's title. */
  name: string
  job?: Job
  /** In a row of songs: as small as the row's "⋯", without a border. */
  small?: boolean
}>()
defineEmits<{ download: [] }>()

const shape = computed(() =>
  props.small ? 'size-[26px] phone:size-11' : 'size-10 border border-line phone:size-11 bg-panel',
)
const icon = computed(() => (props.small ? 15 : 18))
</script>

<template>
  <span
    v-if="state === 'refused'"
    class="grid shrink-0 place-items-center rounded-full text-muted"
    :class="shape"
    role="img"
    :aria-label="`${name} can't be downloaded`"
    :title="`Its artist doesn't allow downloading ${name}`"
  >
    <Ban :size="icon" aria-hidden="true" />
  </span>
  <span
    v-else-if="state === 'downloading'"
    class="grid shrink-0 place-items-center rounded-full"
    :class="shape"
    role="img"
    :aria-label="`Downloading ${name}`"
    :title="`Downloading ${name}`"
  >
    <ProgressRing :done="job?.done ?? 0" :total="job?.total ?? 0" :size="small ? 16 : 20" />
  </span>
  <RouterLink
    v-else-if="state === 'done'"
    :to="{ name: 'import' }"
    class="grid shrink-0 place-items-center rounded-full text-muted hover:bg-member-soft"
    :class="shape"
    :aria-label="`${name} is in my Inbox`"
    :title="`${name} is in my Inbox`"
  >
    <Check :size="icon" :stroke-width="2.5" aria-hidden="true" />
  </RouterLink>
  <button
    v-else
    class="grid shrink-0 place-items-center rounded-full text-member hover:bg-member-soft"
    :class="shape"
    :aria-label="`Download ${name} into my Inbox`"
    :title="`Download ${name} into my Inbox`"
    @click.stop="$emit('download')"
  >
    <Download :size="icon" :stroke-width="2.5" aria-hidden="true" />
  </button>
</template>
