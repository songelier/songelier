<script setup lang="ts">
// Settings in the demo: visitors share the family's Members and never know their
// passwords, so the password and email forms, which ask for the password, give
// way to a word on why. Phone apps says when keys stop working. The Members' logins
// are other visitors' browsers, so they aren't listed.
import { onMounted, ref } from 'vue'

import SettingsView from '@/views/SettingsView.vue'
import { demoStatus, type DemoStatus } from './server'

const status = ref<DemoStatus | null>(null)
onMounted(async () => (status.value = await demoStatus()))

function time(iso: string): string {
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <SettingsView>
    <template #phone-apps-note>
      <p class="rounded-xl bg-member-soft px-4 py-3 text-[15px]" data-testid="demo-keys">
        In the demo, keys work until it is put back<template v-if="status">
          at {{ time(status.next_reset) }}</template
        >. Everyone visiting as this Member sees the same keys, so make one only for trying an app.
      </p>
    </template>
    <template #account>
      <section
        class="flex flex-col gap-2 rounded-2xl border border-line bg-panel p-6"
        aria-labelledby="account"
      >
        <h2 id="account" class="font-display text-[22px] font-[650]">Password and email</h2>
        <p class="text-[15px] text-muted">
          Everyone visiting the demo shares these Members, so their passwords and email addresses
          stay as they are. On your own Songelier, each Member chooses their own password here, and
          adds an email address for login codes.
        </p>
      </section>
    </template>
    <template #logins>
      <section
        class="flex flex-col gap-2 rounded-2xl border border-line bg-panel p-6"
        aria-labelledby="logins"
      >
        <h2 id="logins" class="font-display text-[22px] font-[650]">Where you're logged in</h2>
        <p class="text-[15px] text-muted">
          Everyone visiting the demo as this Member shares its logins, so the devices aren't listed
          here. On your own Songelier, this is where you see each device you're logged in on, and
          log out one you don't recognise.
        </p>
      </section>
    </template>
  </SettingsView>
</template>
