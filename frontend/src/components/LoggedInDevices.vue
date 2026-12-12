<script setup lang="ts">
// Settings' "Where you're logged in": the Member's browsers, this one first,
// and logging out any of the others or all of them.
import { computed, onMounted, ref } from 'vue'

import { lastUsed } from '@/member'
import { useLoginsStore } from '@/stores/logins'
import BaseButton from './BaseButton.vue'

const store = useLoginsStore()
onMounted(store.load)

const others = computed(() => store.logins.filter((l) => !l.here))
const done = ref<string | null>(null)
const busy = ref(false)

async function logOut(work: () => Promise<boolean>, message: string) {
  busy.value = true
  done.value = null
  if (await work()) done.value = message
  busy.value = false
}
</script>

<template>
  <section
    class="flex flex-col items-start gap-4 rounded-2xl border border-line bg-panel p-6"
    aria-labelledby="logins"
  >
    <h2 id="logins" class="font-display text-[22px] font-[650]">Where you're logged in</h2>
    <p class="text-[15px] text-muted">
      If you don't recognise a device, log it out and change your password. Phone apps aren't here:
      they have their keys, under Phone apps.
    </p>
    <ul
      v-if="store.logins.length"
      class="flex w-full flex-col divide-y divide-line"
      aria-label="Devices"
    >
      <li v-for="login in store.logins" :key="login.id" class="flex items-center gap-3 py-2.5">
        <div class="min-w-0 flex-1">
          <div class="truncate text-[15px] font-bold">{{ login.device }}</div>
          <div class="text-sm text-muted">
            {{ login.here ? 'This device' : `Last used: ${lastUsed(login.last_used_at)}` }}
          </div>
        </div>
        <BaseButton
          v-if="!login.here"
          small
          :disabled="busy"
          :aria-label="`Log out ${login.device}`"
          @click="logOut(() => store.logOut(login.id), `${login.device} is logged out.`)"
          >Log out</BaseButton
        >
      </li>
    </ul>
    <BaseButton
      v-if="others.length > 1"
      :disabled="busy"
      @click="logOut(store.logOutOthers, 'You are only logged in here now.')"
    >
      Log out all other devices
    </BaseButton>
    <p v-if="store.error" class="text-[15px] text-danger" role="alert">{{ store.error }}</p>
    <p v-else-if="done" class="text-[15px] text-muted" role="status">{{ done }}</p>
  </section>
</template>
