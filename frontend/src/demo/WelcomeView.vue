<script setup lang="ts">
// The demo's front door, in place of the login page (install.ts): choose one of
// the family, and be logged in as them. Also when the demo resets next, and how
// to try a phone app.
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useSessionStore } from '@/stores/session'
import DoeAvatar from './DoeAvatar.vue'
import { FAMILY, type FamilyMember } from './family'
import { demoStatus, type DemoStatus, logInAs } from './server'

// What counts as just reset: a visitor arriving then was probably logged out by it.
const JUST = 15 * 60 * 1000

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const status = ref<DemoStatus | null>(null)
const choosing = ref<string | null>(null)
const error = ref<string | null>(null)
const address = window.location.origin

onMounted(async () => {
  status.value = await demoStatus()
})

function time(iso: string): string {
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

const resets = computed(() =>
  status.value
    ? `The demo puts itself back every hour, next at ${time(status.value.next_reset)}.`
    : 'The demo puts itself back every hour.',
)

const justReset = computed(
  () => status.value !== null && Date.now() - Date.parse(status.value.last_reset) < JUST,
)

async function become(member: FamilyMember) {
  choosing.value = member.username
  error.value = await logInAs(member.username)
  if (!error.value) await session.load()
  choosing.value = null
  if (!session.member) {
    error.value ??= "Couldn't log in just now. Try again in a moment."
    return
  }
  const redirect = route.query.redirect
  await router.replace(typeof redirect === 'string' && redirect.startsWith('/') ? redirect : '/')
}
</script>

<template>
  <main class="min-h-dvh bg-mist px-4 py-10 phone:py-6">
    <div class="mx-auto flex w-full max-w-[980px] flex-col gap-8">
      <header class="flex flex-col items-center text-center">
        <img src="/icon.svg" alt="" class="mb-4 size-20" />
        <h1 class="font-display text-5xl leading-none font-bold tracking-tight">Songelier</h1>
        <p class="mt-3 text-lg text-muted">Music without Noise</p>
      </header>

      <section class="mx-auto max-w-[600px] text-center" aria-labelledby="welcome-heading">
        <h2
          id="welcome-heading"
          class="font-display text-3xl leading-tight font-bold tracking-tight"
        >
          Try it as one of the family
        </h2>
        <p class="mt-3 text-muted">
          This demo has ten albums of Creative Commons music and the Doe family. Choose who you'd
          like to be: you'll see their own Library, Playlists and ratings, and the Collection they
          share.
        </p>
      </section>

      <p
        v-if="justReset && status"
        class="mx-auto rounded-xl border border-line bg-panel px-4 py-2.5 text-[15px]"
        role="status"
      >
        The demo was put back at {{ time(status.last_reset) }}: everything is as it started.
      </p>

      <ul class="grid grid-cols-3 gap-4 phone:grid-cols-1" aria-label="The Doe family">
        <li v-for="member in FAMILY" :key="member.username" class="flex">
          <button
            type="button"
            class="doe group flex w-full cursor-pointer flex-col items-center gap-3 rounded-2xl border border-line bg-panel p-6 text-center transition-colors hover:border-member disabled:cursor-default"
            :class="`doe-${member.color}`"
            :disabled="choosing !== null"
            :aria-label="`Log in as ${member.name}`"
            @click="become(member)"
          >
            <DoeAvatar :who="member.who" class="size-28" />
            <span class="block">
              <span class="block font-display text-[22px] leading-tight font-bold">{{
                member.name
              }}</span>
              <span class="block text-sm text-muted">{{ member.username }}</span>
            </span>
            <span class="block flex-1 text-[15px]">{{ member.story }}</span>
            <span
              class="mt-1 inline-flex h-10 items-center rounded-[10px] bg-member px-4 font-bold text-on-member"
            >
              {{ choosing === member.username ? 'Logging in…' : `Be ${member.name.split(' ')[0]}` }}
            </span>
          </button>
        </li>
      </ul>

      <p v-if="error" class="text-center text-[15px] text-danger" role="alert">{{ error }}</p>

      <div class="grid grid-cols-2 gap-4 phone:grid-cols-1">
        <section
          class="rounded-2xl border border-line bg-panel p-6"
          aria-labelledby="share-heading"
        >
          <h2 id="share-heading" class="font-display text-[22px] font-bold">
            Shared with everyone
          </h2>
          <p class="mt-2 text-[15px] text-muted">
            Everyone who visits shares these three, so you may see what others changed.
            {{ resets }} Adding music and Admin work are left out here.
          </p>
        </section>
        <section
          class="rounded-2xl border border-line bg-panel p-6"
          aria-labelledby="phone-heading"
        >
          <h2 id="phone-heading" class="font-display text-[22px] font-bold">On your phone too</h2>
          <ol class="mt-2 flex list-decimal flex-col gap-1 pl-5 text-[15px] text-muted">
            <li>Choose one of the family here.</li>
            <li>In Settings, under Phone apps, create a key.</li>
            <li>
              In an OpenSubsonic app, give the server address
              <span class="font-bold text-ink">{{ address }}</span>, the username, and the key as
              the password.
            </li>
          </ol>
          <p class="mt-2 text-[15px] text-muted">Keys you make last until the demo is put back.</p>
        </section>
      </div>

      <footer class="flex justify-center gap-6 text-[15px] phone:flex-col phone:items-center">
        <a class="font-bold text-member" href="https://github.com/songelier/songelier"
          >Songelier on GitHub</a
        >
        <a
          class="font-bold text-member"
          href="https://github.com/songelier/songelier/blob/main/docs/hosting.md"
          >Run it yourself</a
        >
      </footer>
    </div>
  </main>
</template>

<style scoped>
/* Each card in its Member's colour, as the app is in the logged-in Member's. */
.doe {
  --member: var(--light);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme='light']) .doe {
    --member: var(--dark);
  }
}
:root[data-theme='dark'] .doe {
  --member: var(--dark);
}
.doe-cobalt {
  --light: var(--cobalt);
  --dark: var(--cobalt-dark);
}
.doe-teal {
  --light: var(--teal);
  --dark: var(--teal-dark);
}
.doe-plum {
  --light: var(--plum);
  --dark: var(--plum-dark);
}
</style>
