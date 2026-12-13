<script setup lang="ts">
// The music of a Migration on its way: how far it is, pausing and going on,
// and stopping for good.
import { Pause, Play, Square } from '@lucide/vue'
import { computed, ref } from 'vue'

import AppDialog from './AppDialog.vue'
import BaseButton from './BaseButton.vue'
import ProgressBar from './ProgressBar.vue'
import { count, fileSize } from '@/migrate/words'
import { listLength, songCount } from '@/music'
import { useMigrationStore, type Migration, type Sending } from '@/stores/migration'

const props = defineProps<{ migration: Migration; supported: boolean }>()
const store = useMigrationStore()

const now = computed<Sending>(() => props.migration.sending!)
const allHere = computed(() => now.value.songs_done === now.value.songs)

const state = computed(() => {
  if (props.migration.status === 'stopping') return 'Stopping…'
  if (store.sending?.away) return 'No connection to Songelier. Trying again by itself…'
  if (allHere.value && !now.value.error) return 'Putting the last Albums in place…'
  if (store.sending) return 'Sending the music…'
  return props.migration.mine ? 'Paused. What has arrived is kept.' : 'Moving the music in.'
})

const timeLeft = computed(() => {
  if (!store.sending || store.sending.away) return null
  const sent = now.value.size_done - store.sending.from
  const seconds = (Date.now() - store.sending.since) / 1000
  // The first songs say little about the rest.
  if (sent < 2e7 || seconds < 10 || allHere.value) return null
  return `About ${listLength((seconds / sent) * (now.value.size - now.value.size_done))} left.`
})

const canGoOn = computed(
  () =>
    props.migration.mine &&
    props.supported &&
    props.migration.status === 'upload' &&
    !store.sending &&
    (!allHere.value || !!now.value.error),
)

const stopping = ref(false)
async function end(keep: boolean) {
  stopping.value = false
  await store.end(keep)
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <div role="status" class="flex flex-col gap-2">
      <p class="text-[15px]">
        {{ state }}
        <span v-if="timeLeft" class="text-muted">{{ timeLeft }}</span>
      </p>
      <ProgressBar label="Music moved" :share="now.size ? now.size_done / now.size : 0" />
      <p class="text-sm text-muted">
        {{ now.albums_done.toLocaleString() }} of {{ count(now.albums, 'Album') }} in the
        Collection. {{ now.songs_done.toLocaleString() }} of {{ songCount(now.songs) }} sent,
        {{ fileSize(now.size_done) }} of {{ fileSize(now.size) }}.
      </p>
      <p v-if="now.problems" class="text-sm text-warning">
        {{ songCount(now.problems) }} couldn't be moved. The report tells which, and why.
      </p>
      <p v-if="now.error" class="text-sm text-danger">
        An Album couldn't be put in the Collection: {{ now.error }}
        <template v-if="canGoOn">Go on to try again.</template>
      </p>
    </div>
    <div v-if="migration.status === 'upload'" class="flex flex-wrap gap-2">
      <BaseButton v-if="store.sending" variant="primary" @click="store.stop()">
        <Pause :size="16" fill="currentColor" aria-hidden="true" /> Pause
      </BaseButton>
      <BaseButton
        v-else-if="canGoOn"
        variant="primary"
        :disabled="store.starting"
        @click="store.send()"
      >
        <Play :size="16" fill="currentColor" aria-hidden="true" /> Go on
      </BaseButton>
      <BaseButton variant="danger" @click="stopping = true">
        <Square :size="16" fill="currentColor" aria-hidden="true" /> Stop…
      </BaseButton>
    </div>
  </div>

  <AppDialog v-if="stopping" title="Stop the Migration?" @close="stopping = false">
    <p>
      {{ count(now.albums_done, 'Album has', 'Albums have') }} arrived in the Collection. You can
      keep what has arrived, or remove it again, also from the Libraries of Members who have added
      it since. An Album that is only partly here isn't kept.
    </p>
    <p>
      The music on the computer stays as it is, and so does all that was in Songelier before. If you
      only want to go on another time, pause instead.
    </p>
    <div class="flex flex-wrap justify-end gap-2">
      <BaseButton @click="stopping = false">Cancel</BaseButton>
      <BaseButton variant="danger" @click="end(false)">Stop and remove</BaseButton>
      <BaseButton variant="primary" @click="end(true)">Stop and keep</BaseButton>
    </div>
  </AppDialog>
</template>
