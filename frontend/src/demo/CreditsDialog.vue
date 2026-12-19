<script setup lang="ts">
// The music's credits, over the app (install.ts).
import { onMounted } from 'vue'

import AppDialog from '@/components/AppDialog.vue'
import BaseButton from '@/components/BaseButton.vue'
import { closeCredits, credits, creditsFailed, creditsOpen, showCreditsFirstTime } from './credits'

onMounted(showCreditsFirstTime)
</script>

<template>
  <AppDialog v-if="creditsOpen" title="Thank you to the artists" @close="closeCredits">
    <p class="text-[15px] text-muted">
      The music in this demo is shared by the people who made it, under Creative Commons licences.
    </p>
    <p v-if="creditsFailed" class="text-[15px] text-danger" role="alert">
      The credits can't be loaded just now. Try again in a moment.
    </p>
    <ul
      v-else-if="credits"
      class="-mx-2 flex max-h-[min(420px,55dvh)] flex-col overflow-auto px-2"
      aria-label="Albums"
    >
      <li
        v-for="credit in credits"
        :key="credit.source"
        class="flex flex-col gap-0.5 border-b border-line py-3 last:border-b-0"
      >
        <a :href="credit.source" class="font-bold text-member" target="_blank" rel="noopener">{{
          credit.album
        }}</a>
        <span class="text-[15px]">
          {{ credit.artist }}<template v-if="credit.year">, {{ credit.year }}</template>
        </span>
        <a
          :href="credit.licence.url"
          class="self-start text-sm text-muted underline"
          target="_blank"
          rel="noopener license"
          >{{ credit.licence.name }}</a
        >
        <p v-for="line in credit.also" :key="line.text" class="text-sm text-muted">
          <a v-if="line.url" :href="line.url" class="underline" target="_blank" rel="noopener">{{
            line.text
          }}</a>
          <template v-else>{{ line.text }}</template>
        </p>
      </li>
    </ul>
    <div class="flex justify-end">
      <BaseButton variant="primary" @click="closeCredits">Close</BaseButton>
    </div>
  </AppDialog>
</template>
