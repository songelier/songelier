<script setup lang="ts">
// A part of a page that opens with a click: its title with a count or a few
// words, and what is inside, which is only made once it is open.
import { ref } from 'vue'

const props = defineProps<{ title: string; note?: string; open?: boolean; plain?: boolean }>()

const isOpen = ref(props.open)
</script>

<template>
  <details
    :open="isOpen"
    :class="{ 'rounded-2xl border border-line bg-panel': !plain }"
    @toggle="isOpen = ($event.target as HTMLDetailsElement).open"
  >
    <summary class="cursor-pointer phone:py-3" :class="plain ? 'py-1.5' : 'px-5 py-3.5 phone:px-4'">
      <span :class="plain ? 'font-bold' : 'font-display text-lg font-[650]'">{{ title }}</span>
      <span v-if="note" class="ml-2 text-sm text-muted">{{ note }}</span>
    </summary>
    <div v-if="isOpen" :class="plain ? 'pb-2 pl-4' : 'px-5 pb-4 phone:px-4'">
      <slot />
    </div>
  </details>
</template>
