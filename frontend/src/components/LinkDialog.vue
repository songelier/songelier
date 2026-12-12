<script setup lang="ts">
// The invite or reset link just made for a Member, for the Admin to send
// them. It is shown this once: only its hash is kept on the server.
import { ref } from 'vue'

import { linkTime } from '@/member'
import type { NewLink } from '@/stores/members'
import AppDialog from './AppDialog.vue'
import BaseButton from './BaseButton.vue'

const props = defineProps<{ made: NewLink }>()
defineEmits<{ close: [] }>()

const address = window.location.origin + (props.made.link ?? '')
const copied = ref(false)
const problem = ref<string | null>(null)

async function copy() {
  try {
    await navigator.clipboard.writeText(address)
    copied.value = true
    problem.value = null
  } catch {
    problem.value = "Couldn't copy: select the link and copy it yourself."
  }
}
</script>

<template>
  <AppDialog :title="`Send ${made.member.username} this link`" @close="$emit('close')">
    <p v-if="made.mail_problem" class="text-[15px] text-danger" role="alert">
      It couldn't be mailed, so send it yourself. {{ made.mail_problem }}
    </p>
    <p class="text-[15px]">
      With it they choose a password and log in. Send it only to them: whoever has the link can use
      it.
    </p>
    <p
      class="rounded-xl border border-member/40 bg-member-soft p-4 text-[15px] break-all select-all"
      data-testid="link"
    >
      {{ address }}
    </p>
    <p class="text-sm text-muted">
      It works once, until {{ linkTime(made.expires_at) }}. This is the only time it's shown, but
      you can always make a new one.
    </p>
    <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="$emit('close')">Done</BaseButton>
      <BaseButton variant="primary" @click="copy">{{ copied ? 'Copied' : 'Copy link' }}</BaseButton>
    </div>
  </AppDialog>
</template>
