<script setup lang="ts">
// Where an invite or reset link leads: the Member chooses a password, which
// uses the link up, and is logged in. The link's token is the part of the
// address after the "#", which the browser doesn't send along by itself.
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import BaseButton from '@/components/BaseButton.vue'
import TextField from '@/components/TextField.vue'
import { MIN_PASSWORD_LENGTH, PASSWORD_HINT } from '@/member'
import { type OpenedLink, useSessionStore } from '@/stores/session'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const page = route.path
const token = computed(() => route.hash.slice(1))
const link = ref<OpenedLink | null>(null)
// Why the link can't be used, instead of the form.
const refusal = ref<string | null>(null)
const password = ref('')
const repeat = ref('')
const problem = ref<string | null>(null)
const busy = ref(false)

// Another link opened in the same tab only changes the part after the "#".
watch(
  token,
  async (opened) => {
    if (route.path !== page) return // leaving, once logged in
    link.value = refusal.value = problem.value = null
    const result = await session.openLink(opened)
    if (opened !== token.value) return
    if ('error' in result) refusal.value = result.error
    else link.value = result
  },
  { immediate: true },
)

/** Someone else is logged in here, such as the Admin trying the link. */
const replaces = computed(() => {
  const here = session.member?.username
  return here && link.value && here !== link.value.username ? here : null
})

async function submit() {
  if (password.value !== repeat.value) {
    problem.value = "The passwords don't match."
    return
  }
  busy.value = true
  const result = await session.useLink(token.value, password.value)
  busy.value = false
  if (result) {
    if (result.linkGone) {
      link.value = null
      refusal.value = result.error
    } else problem.value = result.error
    return
  }
  // Replaced, so going back doesn't lead to a link that is used up.
  await router.replace('/')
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
        v-if="link"
        class="flex flex-col gap-5 rounded-2xl border border-line bg-panel p-8"
        @submit.prevent="submit"
      >
        <div>
          <h2 class="font-display text-3xl leading-none font-bold tracking-tight">
            {{ link.invited ? `Welcome, ${link.username}` : 'New password' }}
          </h2>
          <p class="mt-2 text-muted">
            {{
              link.invited
                ? 'Choose a password to log in with.'
                : `Choose a new one for ${link.username}. Your other devices and phone apps are logged out.`
            }}
          </p>
        </div>
        <p v-if="replaces" class="text-[15px]">
          {{ replaces }} is logged in here. This logs you in as {{ link.username }} instead.
        </p>
        <!-- Also tells password managers whose password it is. -->
        <TextField :model-value="link.username" label="Username" autocomplete="username" readonly />
        <TextField
          v-model="password"
          label="Password"
          type="password"
          autocomplete="new-password"
          :minlength="MIN_PASSWORD_LENGTH"
          required
          autofocus
        />
        <p class="-mt-3 text-sm text-muted">{{ PASSWORD_HINT }}</p>
        <TextField
          v-model="repeat"
          label="Password again"
          type="password"
          autocomplete="new-password"
          required
        />
        <p v-if="problem" class="-mt-1 text-[15px] text-danger" role="alert">{{ problem }}</p>
        <BaseButton variant="primary" type="submit" class="h-12" :disabled="busy"
          >Save and log in</BaseButton
        >
      </form>
      <div
        v-else-if="refusal"
        class="flex flex-col gap-4 rounded-2xl border border-line bg-panel p-8"
      >
        <p role="alert">{{ refusal }}</p>
        <RouterLink to="/" class="text-[15px] font-bold text-member">Go to Songelier</RouterLink>
      </div>
    </div>
  </main>
</template>
