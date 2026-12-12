<script setup lang="ts">
// Logging in: username and password, and then, on an instance that sends
// mail, the code just mailed.
import { nextTick, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import BaseButton from '@/components/BaseButton.vue'
import TextField from '@/components/TextField.vue'
import { useFeaturesStore } from '@/stores/features'
import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
const features = useFeaturesStore()
const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')
const code = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

const form = useTemplateRef('form')
watch(
  () => session.loginCode,
  async () => {
    await nextTick()
    form.value?.querySelector('input')?.focus()
  },
)

function startAgain() {
  session.forgetLoginCode()
  error.value = null
}

async function submit() {
  busy.value = true
  error.value = session.loginCode
    ? await session.enterLoginCode(code.value)
    : await session.login(username.value, password.value)
  busy.value = false
  password.value = code.value = ''
  if (!session.member) return
  const redirect = route.query.redirect
  await router.replace(typeof redirect === 'string' && redirect.startsWith('/') ? redirect : '/')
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
        v-if="session.loginCode"
        ref="form"
        class="flex flex-col gap-5 rounded-2xl border border-line bg-panel p-8"
        @submit.prevent="submit"
      >
        <div>
          <h2 class="font-display text-3xl leading-none font-bold tracking-tight">
            Look in your mail
          </h2>
          <p class="mt-2 break-words text-muted">
            We've sent a code to {{ session.loginCode.mailed_to }}. It works for 10 minutes.
          </p>
        </div>
        <TextField
          v-model="code"
          label="Code"
          autocomplete="one-time-code"
          inputmode="numeric"
          maxlength="20"
          required
          autofocus
        />
        <p v-if="error" class="-mt-1 text-[15px] text-danger" role="alert">{{ error }}</p>
        <BaseButton variant="primary" type="submit" class="h-12" :disabled="busy"
          >Log in</BaseButton
        >
        <p class="text-sm text-muted">
          Nothing after a few minutes? Look in your spam folder, or ask an Admin for a link to get
          in.
        </p>
        <button
          type="button"
          class="cursor-pointer self-start text-[15px] font-bold text-member"
          @click="startAgain"
        >
          Start again
        </button>
      </form>
      <form
        v-else
        ref="form"
        class="flex flex-col gap-5 rounded-2xl border border-line bg-panel p-8"
        @submit.prevent="submit"
      >
        <div>
          <h2 class="font-display text-3xl leading-none font-bold tracking-tight">Log in</h2>
          <p class="mt-2 text-muted">to the family's music.</p>
        </div>
        <TextField
          v-model="username"
          label="Username"
          autocomplete="username"
          autocapitalize="none"
          spellcheck="false"
          required
          autofocus
        />
        <TextField
          v-model="password"
          label="Password"
          type="password"
          autocomplete="current-password"
          required
        />
        <p v-if="error" class="-mt-1 text-[15px] text-danger" role="alert">{{ error }}</p>
        <BaseButton variant="primary" type="submit" class="h-12" :disabled="busy"
          >Log in</BaseButton
        >
        <p v-if="features.mail" class="text-[15px]">
          <RouterLink :to="{ name: 'forgot-password' }" class="font-bold text-member"
            >Forgot your password?</RouterLink
          >
        </p>
        <p v-else class="text-sm text-muted">
          No login yet, or forgot your password? Ask an Admin for a link to choose one.
        </p>
      </form>
    </div>
  </main>
</template>
