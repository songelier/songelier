<script setup lang="ts">
// Where the link mailed to confirm an address leads. It only works for its
// own Member, logged in, as a typing mistake may have sent it to a stranger;
// the router asks others to log in first.
import { ref } from 'vue'
import { useRoute } from 'vue-router'

import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
const problem = ref<string | null>(null)
const done = ref(false)

session.confirmEmail(useRoute().hash.slice(1)).then((error) => {
  problem.value = error
  done.value = !error
})
</script>

<template>
  <main class="grid min-h-dvh place-items-center bg-mist p-4">
    <div class="flex w-full max-w-[380px] flex-col gap-6">
      <header class="text-center">
        <h1 class="font-display text-5xl leading-none font-bold tracking-tight">Songelier</h1>
        <p class="mt-3 text-lg text-muted">Music without Noise</p>
      </header>
      <div
        v-if="done || problem"
        class="flex flex-col gap-4 rounded-2xl border border-line bg-panel p-8"
      >
        <p v-if="done" role="status">
          {{ session.member?.email }} is confirmed. If you forget your password, you can get a link
          there.
        </p>
        <template v-else>
          <p role="alert">{{ problem }}</p>
          <p class="text-sm text-muted">You are logged in as {{ session.member?.username }}.</p>
        </template>
        <RouterLink
          :to="done ? '/' : { name: 'settings' }"
          class="text-[15px] font-bold text-member"
        >
          {{ done ? 'Go to Songelier' : 'Go to Settings' }}
        </RouterLink>
      </div>
    </div>
  </main>
</template>
