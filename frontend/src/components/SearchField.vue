<script setup lang="ts">
// A search box. `shortcut` shows the key that jumps to it, while it's empty.
import { Search } from '@lucide/vue'
import { ref } from 'vue'

defineProps<{ placeholder: string; shortcut?: string }>()
const model = defineModel<string>({ default: '' })
const input = ref<HTMLInputElement>()

/** Put the cursor in the box, with any text selected to type over. */
function focus(): void {
  input.value?.focus()
  input.value?.select()
}

defineExpose({ focus })
</script>

<template>
  <label
    class="flex h-[38px] phone:h-11 items-center gap-2 rounded-[10px] border border-line bg-panel px-3 text-muted focus-within:border-member focus-within:shadow-[0_0_0_3px_color-mix(in_oklab,var(--member)_25%,transparent)]"
  >
    <Search :size="16" aria-hidden="true" />
    <input
      ref="input"
      v-model="model"
      type="search"
      :placeholder="placeholder"
      :aria-label="placeholder"
      :aria-keyshortcuts="shortcut"
      class="peer min-w-0 flex-1 bg-transparent text-[15px] text-ink outline-none"
    />
    <kbd
      v-if="shortcut && !model"
      class="rounded border border-line px-1.5 font-sans text-xs leading-5 peer-focus:hidden phone:hidden"
      aria-hidden="true"
      >{{ shortcut }}</kbd
    >
  </label>
</template>
