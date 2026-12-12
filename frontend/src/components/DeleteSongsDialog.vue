<script setup lang="ts">
// Confirming a deletion from the Collection (Admins only): what goes, and
// whose Libraries and Playlists lose it, before anything is deleted.
import { computed } from 'vue'

import AppDialog from './AppDialog.vue'
import BaseButton from './BaseButton.vue'
import { songCount } from '@/music'
import type { DeletionPreview, Holder } from '@/stores/deletion'

const props = defineProps<{
  /** What's deleted, e.g. an Album's title, “Ride” or "3 songs". */
  what: string
  preview: DeletionPreview
  busy?: boolean
  error?: string | null
}>()
const emit = defineEmits<{ confirm: []; close: [] }>()

const one = computed(() => props.preview.songs === 1)

function holds(m: Holder): string {
  const lists = m.playlists === 1 ? '1 Playlist' : `${m.playlists} Playlists`
  return `${songCount(m.songs)}${m.playlists ? `, in ${lists}` : ''}`
}
</script>

<template>
  <AppDialog :title="`Delete ${what} from the Collection?`" @close="emit('close')">
    <p class="text-[15px]">
      {{
        one ? 'The song and its file are' : `The ${songCount(preview.songs)} and their files are`
      }}
      deleted for the whole family.
    </p>
    <template v-if="preview.members.length">
      <p class="text-[15px]">{{ one ? 'It' : 'They' }}'ll be gone from these Libraries:</p>
      <ul class="flex flex-col gap-1.5 text-[15px]">
        <li v-for="m in preview.members" :key="m.username">
          <span class="font-bold">{{ m.username }}</span>: {{ holds(m) }}
        </li>
      </ul>
    </template>
    <p v-else class="text-[15px]">{{ one ? "It isn't" : "They aren't" }} in anyone's Library.</p>
    <p class="text-[15px] font-bold">This can't be undone.</p>
    <p v-if="error" class="text-[15px] text-danger" role="alert">{{ error }}</p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="emit('close')">Cancel</BaseButton>
      <BaseButton variant="danger" :disabled="busy" @click="emit('confirm')">
        Delete {{ songCount(preview.songs) }}
      </BaseButton>
    </div>
  </AppDialog>
</template>
