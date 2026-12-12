<script setup lang="ts">
// Who is logged in, kept quiet at the bottom of the sidebar, with a "⋯" for
// their settings, the Members page (Admins only) and logging out.
import MenuButton from './MenuButton.vue'
import { useMemberMenu } from '@/memberMenu'

defineProps<{ name: string; admin?: boolean }>()
const emit = defineEmits<{ logOut: [] }>()

const items = useMemberMenu()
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
    <MenuButton
      :label="`Menu for ${name}`"
      :items="items(admin, () => emit('logOut'))"
      small
      up
      end
    />
  </div>
</template>
