<script setup lang="ts">
// In the demo, nobody adds music: what Import and Migration would do, in the
// drop zone's place (install.ts). Like the drop zone, a single line once the
// Inbox has songs, so they come first.
import { ArrowRight, FolderOpen, Inbox, Library, ListMusic, Search, Upload } from '@lucide/vue'
import { ref } from 'vue'

import BaseButton from '@/components/BaseButton.vue'
import { useInboxStore } from '@/stores/inbox'

defineProps<{ compact: boolean }>()

const inbox = useInboxStore()
const shown = ref(false)

const flows = [
  {
    title: 'Import, for everyone in the family',
    steps: [
      {
        icon: Upload,
        title: 'Drop songs or a zip',
        text: 'MP3, AAC, Apple Lossless, FLAC, Ogg or Opus, or a download from Bandcamp.',
      },
      {
        icon: Inbox,
        title: 'Your Inbox',
        text: 'Only you see the songs here. Songelier points out what looks wrong: no artwork, no year, an artist spelled two ways.',
      },
      {
        icon: Library,
        title: 'The Collection',
        text: 'Fix what you like and add the songs. Then the whole family can play them.',
      },
    ],
  },
  {
    title: 'Migration, for an Admin',
    steps: [
      {
        icon: FolderOpen,
        title: 'A whole music collection',
        text: "A folder on a computer, with its music player's library file if it has one.",
      },
      {
        icon: Search,
        title: 'A look first',
        text: 'Songelier shows what will happen before anything moves. Nothing on the computer changes.',
      },
      {
        icon: ListMusic,
        title: 'All of it, in one go',
        text: "The music joins the Collection, and the playlists, ratings and play counts go to the Member's Library.",
      },
    ],
  },
]
</script>

<template>
  <section class="rounded-2xl border border-line bg-panel" aria-labelledby="intake-heading">
    <div v-if="compact && !shown" class="flex items-center gap-3 px-4 py-2 phone:flex-wrap">
      <Upload :size="18" class="shrink-0 text-member" aria-hidden="true" />
      <p id="intake-heading" class="flex-1 text-sm">
        <span class="font-bold">Adding music is left out of the demo.</span>
        The Albums below came in with mistakes: try fixing them.
      </p>
      <BaseButton small @click="shown = true">How music gets in</BaseButton>
    </div>

    <div v-else class="flex flex-col gap-6 p-6 phone:p-5">
      <div>
        <h2 id="intake-heading" class="font-display text-[22px] font-bold">How music gets in</h2>
        <p class="mt-1 text-[15px] text-muted">
          Adding music is left out of the demo. On your own server, it goes like this.
        </p>
      </div>

      <div v-for="flow in flows" :key="flow.title" class="flex flex-col gap-3">
        <h3 class="font-bold">{{ flow.title }}</h3>
        <ol class="grid grid-cols-[1fr_auto_1fr_auto_1fr] gap-x-3 phone:grid-cols-1 phone:gap-y-4">
          <template v-for="(step, i) in flow.steps" :key="step.title">
            <li class="flex flex-col items-start gap-2 phone:flex-row phone:gap-3">
              <span
                class="grid size-11 shrink-0 place-items-center rounded-full bg-member-soft text-member"
              >
                <component :is="step.icon" :size="22" aria-hidden="true" />
              </span>
              <span class="flex flex-col gap-0.5">
                <span class="font-bold">{{ step.title }}</span>
                <span class="text-sm text-muted">{{ step.text }}</span>
              </span>
            </li>
            <ArrowRight
              v-if="i < flow.steps.length - 1"
              :size="18"
              class="mt-3 text-muted phone:hidden"
              aria-hidden="true"
            />
          </template>
        </ol>
      </div>

      <p class="text-[15px]">
        <template v-if="inbox.albums.length">
          The Albums below came in with mistakes: try fixing them, and adding them to the
          Collection.
        </template>
        <template v-else>
          John Doe's Inbox starts with a few Albums that came in with mistakes, to try fixing.
        </template>
      </p>

      <p class="flex flex-wrap gap-x-6 gap-y-1 text-[15px]">
        <a
          class="font-bold text-member"
          href="https://github.com/songelier/songelier/blob/main/docs/hosting.md"
          >Run it yourself</a
        >
        <a class="font-bold text-member" href="https://github.com/songelier/songelier"
          >Songelier on GitHub</a
        >
      </p>
    </div>
  </section>
</template>
