<script setup lang="ts">
// Asking for a reset link by email. The answer is the same for every
// username, so that it doesn't tell who is a Member.
import { ref } from 'vue'

import BaseButton from '@/components/BaseButton.vue'
import TextField from '@/components/TextField.vue'
import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
const username = ref('')
const asked = ref(false)
const problem = ref<string | null>(null)
const busy = ref(false)

async function submit() {
  busy.value = true
  problem.value = await session.requestLink(username.value)
  busy.value = false
  asked.value = !problem.value
}
</script>

<template>
  <main class="grid min-h-dvh place-items-center bg-mist p-4">
    <div class="flex w-full max-w-[380px] flex-col gap-6">
      <header class="text-center">
        <h1 class="font-display text-5xl leading-none font-bold tracking-tight">Songelier</h1>
        <p class="mt-3 text-lg text-muted">Music without Noise</p>
      </header>
      <form
        class="flex flex-col gap-5 rounded-2xl border border-line bg-panel p-8"
        @submit.prevent="submit"
      >
        <h2 class="font-display text-3xl leading-none font-bold tracking-tight">
          {{ asked ? 'Look in your mail' : 'Forgot your password?' }}
        </h2>
        <template v-if="asked">
          <p role="status">
            If {{ username.trim() }} has a confirmed email address, a link to choose a new password
            is on its way there. It works for 1 day.
          </p>
          <p class="text-sm text-muted">
            Nothing after a few minutes? Look in your spam folder, or ask an Admin for a link.
          </p>
        </template>
        <template v-else>
          <p class="-mt-2 text-muted">We'll mail you a link to choose a new one.</p>
          <TextField
            v-model="username"
            label="Username"
            autocomplete="username"
            autocapitalize="none"
            spellcheck="false"
            maxlength="200"
            required
            autofocus
          />
          <p v-if="problem" class="-mt-1 text-[15px] text-danger" role="alert">{{ problem }}</p>
          <BaseButton variant="primary" type="submit" class="h-12" :disabled="busy"
            >Send link</BaseButton
          >
        </template>
        <RouterLink :to="{ name: 'login' }" class="text-[15px] font-bold text-member"
          >Back to Log in</RouterLink
        >
      </form>
    </div>
  </main>
</template>
