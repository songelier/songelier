<script setup lang="ts">
// The folders with songs in a scanned folder, level by level, each to be left
// out or not. Leaving one out leaves out all that is in it.
import { ChevronRight } from '@lucide/vue'
import { computed, ref } from 'vue'

import { songCount } from '@/music'
import type { PlannedFolder } from '@/stores/migration'

const props = defineProps<{
  folders: PlannedFolder[]
  /** The paths left out. */
  skipped: string[]
  /** Whose insides these are; the top without one. */
  parent?: string
  /** Something above is left out already. */
  covered?: boolean
  disabled?: boolean
}>()
const emit = defineEmits<{ change: [skipped: string[]] }>()

const here = computed(() => {
  const start = props.parent ? `${props.parent}/` : ''
  return props.folders.filter(
    ({ path }) => path.startsWith(start) && !path.slice(start.length).includes('/'),
  )
})
const opened = ref(new Set<string>())
const hasMore = (path: string) => props.folders.some((f) => f.path.startsWith(`${path}/`))
const isSkipped = (path: string) => props.covered || props.skipped.includes(path)

function open(path: string) {
  if (!opened.value.delete(path)) opened.value.add(path)
}

function toggle(path: string) {
  emit(
    'change',
    props.skipped.includes(path)
      ? props.skipped.filter((p) => p !== path)
      : [...props.skipped, path],
  )
}
</script>

<template>
  <ul :class="{ 'ml-6': parent }">
    <li v-for="folder in here" :key="folder.path">
      <div class="flex items-center gap-1">
        <button
          v-if="hasMore(folder.path)"
          class="grid size-7 place-items-center rounded-lg text-muted hover:bg-mist phone:size-11"
          :aria-label="`Folders in ${folder.path.split('/').pop()}`"
          :aria-expanded="opened.has(folder.path)"
          @click="open(folder.path)"
        >
          <ChevronRight
            :size="16"
            aria-hidden="true"
            :class="{ 'rotate-90': opened.has(folder.path) }"
          />
        </button>
        <span v-else class="size-7 phone:size-11" />
        <label class="flex min-w-0 flex-1 items-center gap-2.5 py-1 text-[15px] phone:min-h-11">
          <input
            type="checkbox"
            class="size-4 shrink-0 accent-member"
            :checked="!isSkipped(folder.path)"
            :disabled="covered || disabled"
            @change="toggle(folder.path)"
          />
          <span class="truncate" :class="{ 'text-muted': isSkipped(folder.path) }">
            {{ folder.path.split('/').pop() }}
          </span>
          <span class="shrink-0 text-sm text-muted">{{ songCount(folder.songs) }}</span>
        </label>
      </div>
      <FolderChoices
        v-if="opened.has(folder.path)"
        :folders="folders"
        :skipped="skipped"
        :parent="folder.path"
        :covered="isSkipped(folder.path)"
        :disabled="disabled"
        @change="(paths) => emit('change', paths)"
      />
    </li>
  </ul>
</template>
