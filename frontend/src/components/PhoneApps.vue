<script setup lang="ts">
// Settings' "Phone apps": what to log in to an OpenSubsonic phone app with: the
// server address, the username, and an API key as the password. A new key is
// shown once; revoking one stops it at once. A Member has at most as many keys
// as the server allows.
import { computed, onMounted, ref } from 'vue'

import { lastUsed } from '@/member'
import { type ApiKey, useApiKeysStore } from '@/stores/apiKeys'
import { useFeaturesStore } from '@/stores/features'
import { useSessionStore } from '@/stores/session'
import AppDialog from './AppDialog.vue'
import BaseButton from './BaseButton.vue'
import TextField from './TextField.vue'

const keys = useApiKeysStore()
const session = useSessionStore()
const features = useFeaturesStore()
onMounted(keys.load)

const address = window.location.origin
const name = ref('')
const problem = ref<string | null>(null)
const busy = ref(false)
// The key just made, until the Member is done with it.
const made = ref<{ name: string; key: string } | null>(null)
const copied = ref<'address' | 'key' | null>(null)
const revoking = ref<ApiKey | null>(null)

/** Why no more keys can be made, as the server says it; null while there is room. */
const full = computed(() => {
  const most = features.maxApiKeys
  const count = keys.keys.length
  if (most === null || count < most) return null
  const have = count === 1 ? '1 key' : `${count} keys`
  const allowed = count === most ? 'the most allowed' : `and ${most} is the most allowed`
  return `You have ${have}, ${allowed}. Revoke one you no longer use before making another.`
})

async function create() {
  busy.value = true
  const result = await keys.create(name.value.trim())
  busy.value = false
  if ('error' in result) {
    problem.value = result.error
    return
  }
  made.value = { name: name.value.trim(), key: result.key }
  name.value = ''
  problem.value = null
  copied.value = null
}

async function copy(what: 'address' | 'key', text: string) {
  try {
    await navigator.clipboard.writeText(text)
    copied.value = what
  } catch {
    problem.value = "Couldn't copy: select the text and copy it yourself."
  }
}

async function revoke() {
  const key = revoking.value
  revoking.value = null
  if (key) problem.value = await keys.revoke(key.id)
}
</script>

<template>
  <section
    class="flex flex-col gap-4 rounded-2xl border border-line bg-panel p-6"
    aria-labelledby="phone-apps"
  >
    <h2 id="phone-apps" class="font-display text-[22px] font-[650]">Phone apps</h2>
    <p v-if="!features.phoneApps" class="text-[15px] text-muted">
      Phone apps are turned off on this Songelier. Whoever runs it can turn them on by setting a
      secret key.
    </p>
    <p v-else class="text-[15px] text-muted">
      Play your music in an OpenSubsonic app on your phone, such as Nautiline or SubSonify. Log in
      to it with your username, and an API key as the password: your own password won't work there.
    </p>
    <!-- More to say about keys on this Songelier, such as the demo's (src/demo). -->
    <slot name="note" />

    <div v-if="features.phoneApps" class="flex flex-col gap-1.5">
      <span class="text-sm font-bold">Server address</span>
      <div class="flex items-center gap-2">
        <span class="min-w-0 flex-1 truncate text-[15px] select-all" data-testid="address">{{
          address
        }}</span>
        <BaseButton small @click="copy('address', address)">
          {{ copied === 'address' ? 'Copied' : 'Copy' }}
        </BaseButton>
      </div>
    </div>

    <div v-if="features.phoneApps" class="flex flex-col gap-1.5">
      <span class="text-sm font-bold">Username</span>
      <span class="text-[15px] select-all" data-testid="username">{{
        session.member?.username
      }}</span>
    </div>

    <div
      v-if="made"
      class="flex flex-col gap-2 rounded-xl border border-member/40 bg-member-soft p-4"
      role="status"
    >
      <span class="text-sm font-bold">API key for {{ made.name }}</span>
      <span class="text-[15px] break-all select-all" data-testid="new-key">{{ made.key }}</span>
      <p class="text-sm text-muted">
        This is the only time the key is shown. Paste it into the phone app as the password now.
      </p>
      <div class="flex gap-2">
        <BaseButton small variant="primary" @click="copy('key', made.key)">
          {{ copied === 'key' ? 'Copied' : 'Copy key' }}
        </BaseButton>
        <BaseButton small @click="made = null">Done</BaseButton>
      </div>
    </div>

    <form
      v-if="features.phoneApps"
      class="flex items-end gap-2 phone:flex-col phone:items-stretch"
      @submit.prevent="create"
    >
      <!-- TextField passes attributes to its input, so the width goes on a wrapper. -->
      <div class="flex-1">
        <TextField
          v-model="name"
          label="New key"
          placeholder="Which phone? Such as My iPhone"
          maxlength="60"
          required
          :disabled="full !== null"
        />
      </div>
      <BaseButton type="submit" :disabled="busy || full !== null || !name.trim()" class="h-12"
        >Create key</BaseButton
      >
    </form>
    <p v-if="features.phoneApps && full" class="text-[15px] text-muted" data-testid="full">
      {{ full }}
    </p>

    <ul v-if="keys.keys.length" class="flex flex-col divide-y divide-line" aria-label="API keys">
      <li v-for="key in keys.keys" :key="key.id" class="flex items-center gap-3 py-2.5">
        <div class="min-w-0 flex-1">
          <div class="truncate text-[15px] font-bold">{{ key.name }}</div>
          <div v-if="key.works" class="text-sm text-muted">
            Last used: {{ lastUsed(key.last_used_at) }}
          </div>
          <div v-else class="text-sm text-danger">
            No longer works.{{ features.phoneApps ? ' Make a new key for this phone.' : '' }}
          </div>
        </div>
        <BaseButton small variant="danger" @click="revoking = key">Revoke…</BaseButton>
      </li>
    </ul>

    <p v-if="problem || keys.error" class="text-[15px] text-danger" role="alert">
      {{ problem ?? keys.error }}
    </p>
  </section>

  <AppDialog v-if="revoking" :title="`Revoke ${revoking.name}?`" @close="revoking = null">
    <p class="text-[15px]">The phone app using this key stops working at once.</p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="revoking = null">Cancel</BaseButton>
      <BaseButton variant="danger" @click="revoke">Revoke key</BaseButton>
    </div>
  </AppDialog>
</template>
