<script setup lang="ts">
// Asked before adding songs a Playlist already holds (see stores/playlists.ts):
// add them again, add only the others, or add nothing.
import { computed } from 'vue'

import AppDialog from './AppDialog.vue'
import BaseButton from './BaseButton.vue'
import { songCount } from '@/music'
import type { DuplicateAnswer, DuplicateQuestion } from '@/stores/playlists'

const props = defineProps<{ question: DuplicateQuestion }>()
const emit = defineEmits<{ answer: [choice: DuplicateAnswer] }>()

const repeats = computed(() => props.question.repeats.length)
const others = computed(() => props.question.songs - repeats.value)

const title = computed(() =>
  repeats.value === 1
    ? `“${props.question.repeats[0]}” is already in “${props.question.playlist}”`
    : `${songCount(repeats.value)} are already in “${props.question.playlist}”`,
)
</script>

<template>
  <AppDialog :title="title" @close="emit('answer', 'cancel')">
    <p class="text-[15px]">
      <template v-if="others">
        The other {{ others === 1 ? 'song isn’t' : `${songCount(others)} aren’t` }}.
      </template>
      A Playlist can hold a song more than once.
    </p>
    <ul v-if="repeats > 1" class="max-h-40 overflow-auto text-[15px] text-muted">
      <li v-for="name in question.repeats" :key="name">{{ name }}</li>
    </ul>
    <div class="flex flex-wrap justify-end gap-2">
      <BaseButton @click="emit('answer', 'cancel')">Cancel</BaseButton>
      <BaseButton v-if="others" @click="emit('answer', 'skip')">
        Add only the {{ others === 1 ? 'new song' : `${others} new songs` }}
      </BaseButton>
      <BaseButton variant="primary" @click="emit('answer', 'add')">
        Add {{ repeats === 1 && !others ? 'it' : 'them' }} anyway
      </BaseButton>
    </div>
  </AppDialog>
</template>
