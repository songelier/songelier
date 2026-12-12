<script setup lang="ts">
import { computed, ref } from 'vue'

import AppDialog from '@/components/AppDialog.vue'
import BaseButton from '@/components/BaseButton.vue'
import ColorPicker from '@/components/ColorPicker.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import PhoneApps from '@/components/PhoneApps.vue'
import TextField from '@/components/TextField.vue'
import type { MemberColor, Theme } from '@/member'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
const preferences = usePreferencesStore()

// Every song list's columns and sort, and the opening view, back to the
// defaults (ticket 30), once confirmed.
const viewsMessage = ref<{ text: string; ok: boolean } | null>(null)
const confirmingReset = ref(false)

async function resetViews() {
  confirmingReset.value = false
  const error = await preferences.resetViews()
  viewsMessage.value = error
    ? { text: error, ok: false }
    : { text: 'Views reset to the defaults.', ok: true }
}

const settingsError = ref<string | null>(null)
const theme = computed({
  get: () => session.member?.theme ?? 'system',
  set: async (value: Theme) =>
    (settingsError.value = await session.updateSettings({ theme: value })),
})
const color = computed({
  get: () => session.member?.color ?? 'cobalt',
  set: async (value: MemberColor) =>
    (settingsError.value = await session.updateSettings({ color: value })),
})

const current = ref('')
const next = ref('')
const repeat = ref('')
const passwordMessage = ref<{ text: string; ok: boolean } | null>(null)
const busy = ref(false)

async function changePassword() {
  if (next.value !== repeat.value) {
    passwordMessage.value = { text: "The new passwords don't match.", ok: false }
    return
  }
  busy.value = true
  const error = await session.changePassword(current.value, next.value)
  busy.value = false
  if (error) {
    passwordMessage.value = { text: error, ok: false }
    return
  }
  current.value = next.value = repeat.value = ''
  passwordMessage.value = {
    text: 'Password changed. Any other devices you use have been logged out.',
    ok: true,
  }
}
</script>

<template>
  <h1 class="mb-6 font-display text-3xl leading-none font-bold tracking-tight">Settings</h1>

  <div class="flex max-w-[560px] flex-col gap-5 pb-8">
    <section class="rounded-2xl border border-line bg-panel p-6" aria-labelledby="appearance">
      <h2 id="appearance" class="mb-4 font-display text-[22px] font-[650]">Appearance</h2>
      <div class="flex flex-col gap-5">
        <div class="flex flex-col gap-2">
          <span class="text-sm font-bold">Theme</span>
          <SegmentedControl
            v-model="theme"
            label="Theme"
            class="self-start"
            :options="[
              { value: 'system', label: 'Same as this device' },
              { value: 'light', label: 'Light' },
              { value: 'dark', label: 'Dark' },
            ]"
          />
        </div>
        <div class="flex flex-col gap-2">
          <span class="text-sm font-bold">Your colour</span>
          <ColorPicker v-model="color" label="Your colour" />
          <p class="text-sm text-muted">
            The app is tinted in your colour, so anyone can see whose session it is.
          </p>
        </div>
        <p v-if="settingsError" class="text-[15px] text-danger" role="alert">{{ settingsError }}</p>
      </div>
    </section>

    <section
      class="flex flex-col items-start gap-3 rounded-2xl border border-line bg-panel p-6"
      aria-labelledby="views"
    >
      <h2 id="views" class="font-display text-[22px] font-[650]">Views</h2>
      <p class="text-[15px] text-muted">
        Put every song list back the way it started: its columns and their order, how it's sorted,
        and the view the app opens on. Ratings, Playlists and your Library stay as they are.
      </p>
      <BaseButton @click="((viewsMessage = null), (confirmingReset = true))">
        Reset views…
      </BaseButton>
      <p
        v-if="viewsMessage"
        class="text-sm"
        :class="viewsMessage.ok ? 'text-muted' : 'text-danger'"
        :role="viewsMessage.ok ? 'status' : 'alert'"
      >
        {{ viewsMessage.text }}
      </p>
    </section>

    <PhoneApps />

    <form
      class="flex flex-col gap-4 rounded-2xl border border-line bg-panel p-6"
      aria-labelledby="password"
      @submit.prevent="changePassword"
    >
      <h2 id="password" class="font-display text-[22px] font-[650]">Password</h2>
      <TextField
        v-model="current"
        label="Current password"
        type="password"
        autocomplete="current-password"
        required
      />
      <TextField
        v-model="next"
        label="New password"
        type="password"
        autocomplete="new-password"
        required
      />
      <TextField
        v-model="repeat"
        label="New password again"
        type="password"
        autocomplete="new-password"
        required
      />
      <p
        v-if="passwordMessage"
        class="text-[15px]"
        :class="passwordMessage.ok ? 'text-muted' : 'text-danger'"
        role="alert"
      >
        {{ passwordMessage.text }}
      </p>
      <BaseButton variant="primary" type="submit" class="self-start" :disabled="busy">
        Change password
      </BaseButton>
    </form>
  </div>

  <AppDialog v-if="confirmingReset" title="Reset your views?" @close="confirmingReset = false">
    <p class="text-[15px]">
      Every song list goes back the way it started: its columns and their order, how it's sorted,
      and the view the app opens on.
    </p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="confirmingReset = false">Cancel</BaseButton>
      <BaseButton variant="primary" @click="resetViews">Reset views</BaseButton>
    </div>
  </AppDialog>
</template>
