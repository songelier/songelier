<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import AppDialog from '@/components/AppDialog.vue'
import BaseButton from '@/components/BaseButton.vue'
import ColorPicker from '@/components/ColorPicker.vue'
import LoggedInDevices from '@/components/LoggedInDevices.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import PhoneApps from '@/components/PhoneApps.vue'
import TextField from '@/components/TextField.vue'
import { type CodeSent, type MemberColor, PASSWORD_HINT, type Theme } from '@/member'
import { useFeaturesStore } from '@/stores/features'
import { useLoginsStore } from '@/stores/logins'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'

defineSlots<{ account?(): unknown; logins?(): unknown; 'phone-apps-note'?(): unknown }>()

const session = useSessionStore()
const features = useFeaturesStore()
const logins = useLoginsStore()
const preferences = usePreferencesStore()

// Every song list's columns and sort, and the opening view, back to the
// defaults, once confirmed.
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

// Ways into the account are mailed there, so it takes the password to change
// it. With a mail server the Member then types in the code mailed to it.
const email = ref(session.member?.email ?? '')
const emailPassword = ref('')
const emailCode = ref('')
const codeSent = ref<CodeSent | null>(null)
const emailMessage = ref<{ text: string; ok: boolean } | null>(null)
const savingEmail = ref(false)

async function changeEmail() {
  savingEmail.value = true
  emailMessage.value = codeSent.value ? await confirmEmail(codeSent.value) : await saveEmail()
  savingEmail.value = false
}

async function saveEmail() {
  const answer = await session.changeEmail(emailPassword.value, email.value)
  if (answer && 'error' in answer) return { text: answer.error, ok: false }
  emailPassword.value = emailCode.value = ''
  codeSent.value = answer
  if (answer) return null
  email.value = session.member?.email ?? ''
  return { text: email.value ? 'Email address saved.' : 'Email address removed.', ok: true }
}

async function confirmEmail(sent: CodeSent) {
  const problem = await session.confirmEmail(sent.token, emailCode.value)
  emailCode.value = ''
  if (!problem || problem.codeGone) codeSent.value = null
  if (problem) return { text: problem.error, ok: false }
  email.value = session.member?.email ?? ''
  return { text: `${email.value} is confirmed.`, ok: true }
}

function cancelEmail() {
  codeSent.value = emailMessage.value = null
  email.value = session.member?.email ?? ''
}

// The app's notice about a missing address leads here.
const route = useRoute()
watch(
  () => route.hash,
  (hash) => hash === '#email' && document.getElementById('email')?.scrollIntoView(),
  { immediate: true, flush: 'post' },
)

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
  void logins.load()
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
            class="self-start phone:self-stretch"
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

    <PhoneApps>
      <template #note><slot name="phone-apps-note" /></template>
    </PhoneApps>

    <!-- The demo build has its own words in these forms' place (src/demo). -->
    <slot name="account">
      <form
        class="flex flex-col gap-4 rounded-2xl border border-line bg-panel p-6"
        aria-labelledby="email"
        @submit.prevent="changeEmail"
      >
        <h2 id="email" class="font-display text-[22px] font-[650]">Email address</h2>
        <p v-if="features.mail" class="text-[15px] text-muted">
          The codes for logging in are mailed here, and a link if you forget your password. Only you
          and Admins see it.
        </p>
        <p v-else class="text-[15px] text-muted">
          Optional. Only you and Admins see it. This Songelier doesn't send any mail: if you forget
          your password, ask an Admin for a link.
        </p>
        <template v-if="codeSent">
          <p class="text-[15px] break-words" role="status">
            We've sent a code to {{ codeSent.mailed_to }}. Type it in to confirm the address. It
            works for 10 minutes.
          </p>
          <TextField
            v-model="emailCode"
            label="Code"
            autocomplete="one-time-code"
            inputmode="numeric"
            maxlength="20"
            required
          />
        </template>
        <template v-else>
          <p v-if="features.mail && session.member?.email" class="text-[15px] break-words">
            {{ session.member.email }} is
            {{ session.member.email_confirmed ? '' : 'not ' }}confirmed.
          </p>
          <TextField
            v-model="email"
            label="Email address"
            type="email"
            autocomplete="email"
            maxlength="254"
            :required="features.mail"
          />
          <TextField
            v-model="emailPassword"
            label="Your password"
            type="password"
            autocomplete="current-password"
            required
          />
        </template>
        <p
          v-if="emailMessage"
          class="text-[15px]"
          :class="emailMessage.ok ? 'text-muted' : 'text-danger'"
          :role="emailMessage.ok ? 'status' : 'alert'"
        >
          {{ emailMessage.text }}
        </p>
        <div class="flex gap-2">
          <BaseButton variant="primary" type="submit" :disabled="savingEmail">
            {{ codeSent ? 'Confirm' : 'Save email address' }}
          </BaseButton>
          <BaseButton v-if="codeSent" type="button" @click="cancelEmail">Cancel</BaseButton>
        </div>
      </form>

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
        <p class="-mt-2 text-sm text-muted">{{ PASSWORD_HINT }}</p>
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
    </slot>

    <slot name="logins"><LoggedInDevices /></slot>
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
