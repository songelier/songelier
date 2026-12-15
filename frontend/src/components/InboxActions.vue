<script setup lang="ts">
// What can be done with Inbox songs, as round buttons: Play, add to the
// Collection, edit and discard. Under each Album's cover, and in the bar of
// the selected songs. Round like Play (and the Albums view's "+" and "⋯").
// While the songs are on their way to the Collection, the "+" turns and only
// Play is left.
import { Pencil, Plus, Trash2 } from '@lucide/vue'

import PlayButton from './PlayButton.vue'
import ProgressRing from './ProgressRing.vue'

/** `name` says what the buttons act on: an Album's title, or "the selected
 * songs". */
defineProps<{ name: string; adding?: boolean; busy?: boolean }>()
const emit = defineEmits<{ play: []; add: []; edit: []; discard: [] }>()

const round =
  'grid size-10 place-items-center rounded-full border border-line bg-panel phone:size-11 disabled:opacity-50'
</script>

<template>
  <div class="flex items-center gap-2">
    <PlayButton :label="`Play ${name}`" @click="emit('play')" />
    <span
      v-if="adding"
      :class="[round, 'text-member']"
      role="img"
      :aria-label="`Adding ${name} to the Collection`"
      :title="`Adding ${name} to the Collection`"
    >
      <ProgressRing :done="0" :total="0" :size="18" />
    </span>
    <template v-else>
      <button
        :class="[round, 'text-member hover:bg-member-soft']"
        :aria-label="`Add ${name} to the Collection`"
        :title="`Add ${name} to the Collection`"
        :disabled="busy"
        @click="emit('add')"
      >
        <Plus :size="18" :stroke-width="2.5" aria-hidden="true" />
      </button>
      <button
        :class="[round, 'hover:bg-mist']"
        :aria-label="`Edit ${name}`"
        :title="`Edit ${name}`"
        @click="emit('edit')"
      >
        <Pencil :size="16" aria-hidden="true" />
      </button>
      <button
        :class="[round, 'text-danger hover:bg-mist']"
        :aria-label="`Discard ${name}`"
        :title="`Discard ${name}`"
        :disabled="busy"
        @click="emit('discard')"
      >
        <Trash2 :size="16" aria-hidden="true" />
      </button>
    </template>
  </div>
</template>
