<script setup lang="ts">
// Who is logged in, kept quiet at the bottom of the sidebar, with a "⋯" for
// their settings, the Members page (Admins only) and logging out.
import { useRouter } from 'vue-router'

import MenuButton, { type MenuItem } from './MenuButton.vue'

const props = defineProps<{ name: string; admin?: boolean }>()
const emit = defineEmits<{ logOut: [] }>()

const router = useRouter()

function items(): MenuItem[] {
  return [
    { label: 'Settings', action: () => router.push({ name: 'settings' }) },
    ...(props.admin ? [{ label: 'Members', action: () => router.push({ name: 'members' }) }] : []),
    { label: 'Log out', action: () => emit('logOut') },
  ]
}
</script>

<template>
  <div class="flex items-center gap-2.5 border-t border-line pt-2.5 pl-1.5 text-[15px] text-muted">
    <span
      class="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-member-soft text-xs font-bold text-member"
      aria-hidden="true"
    >
      {{ name.charAt(0).toUpperCase() }}
    </span>
    <span class="min-w-0 flex-1 truncate">{{ name }}</span>
    <MenuButton :label="`Menu for ${name}`" :items="items()" small up end />
  </div>
</template>
