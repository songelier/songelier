<script setup lang="ts">
// A menu of actions on a phone: the same items as ActionMenu, coming up from
// the bottom of the screen, with room for a thumb. A submenu takes the place
// of the menu, with a way back. Tapping outside it, Escape or Cancel closes it.
import { Check, ChevronLeft, ChevronRight } from '@lucide/vue'
import { computed, onMounted, ref } from 'vue'

import type { MenuItem } from './MenuButton.vue'

const props = defineProps<{ items: MenuItem[]; label: string }>()
const emit = defineEmits<{
  /** Closed; refocus: give the focus back to what opened it. */
  close: [refocus: boolean]
}>()

const dialog = ref<HTMLDialogElement>()
onMounted(() => dialog.value?.showModal())

const sub = ref<MenuItem | null>(null)
const shown = computed(() => sub.value?.items ?? props.items)
const checks = computed(() => shown.value.some((i) => i.checked !== undefined))

function choose(item: MenuItem) {
  if (item.unavailable) return
  if (item.items) sub.value = item
  else {
    if (item.checked === undefined) emit('close', true)
    item.action?.()
  }
}
</script>

<template>
  <dialog
    ref="dialog"
    autofocus
    class="sheet mx-auto mt-auto mb-0 max-h-[85dvh] w-full max-w-[40rem] outline-none flex-col overflow-hidden rounded-t-2xl bg-panel p-0 text-ink open:flex backdrop:bg-black/40"
    :aria-label="label"
    @cancel.self.prevent="emit('close', true)"
    @click.self="emit('close', true)"
  >
    <header class="flex min-h-12 items-center border-b border-line px-5 py-2">
      <button
        v-if="sub"
        class="-ml-2 flex min-h-11 min-w-0 items-center gap-1 font-bold"
        @click="sub = null"
      >
        <ChevronLeft :size="20" aria-hidden="true" class="shrink-0" />
        <span class="truncate">{{ sub.label }}</span>
        <span class="sr-only">: back</span>
      </button>
      <h2 v-else class="truncate text-sm font-bold text-muted">{{ label }}</h2>
    </header>
    <ul class="min-h-0 flex-1 overflow-auto overscroll-contain py-1">
      <li v-for="(item, index) in shown" :key="`${sub?.label}:${index}`">
        <hr v-if="item.divider" class="mx-5 my-1 border-line" />
        <button
          class="flex min-h-12 w-full items-center gap-3 px-5 py-2 text-left active:bg-mist"
          :class="{
            'text-danger': item.danger && !item.unavailable,
            'text-muted': item.unavailable,
          }"
          :aria-disabled="item.unavailable ? 'true' : undefined"
          :aria-pressed="item.checked"
          @click="choose(item)"
        >
          <span v-if="checks" class="w-5 shrink-0">
            <Check v-if="item.checked" :size="18" aria-hidden="true" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="break-words">{{ item.label }}</span>
            <span v-if="item.unavailable" class="block text-sm">{{ item.unavailable }}</span>
          </span>
          <ChevronRight
            v-if="item.items"
            :size="18"
            aria-hidden="true"
            class="shrink-0 text-muted"
          />
        </button>
      </li>
    </ul>
    <footer class="border-t border-line pb-[env(safe-area-inset-bottom)]">
      <button class="min-h-13 w-full font-bold active:bg-mist" @click="emit('close', true)">
        {{ checks ? 'Done' : 'Cancel' }}
      </button>
    </footer>
  </dialog>
</template>

<style scoped>
@media (prefers-reduced-motion: no-preference) {
  .sheet[open] {
    animation: rise 0.18s ease-out;
  }
}
@keyframes rise {
  from {
    transform: translateY(40%);
  }
}
</style>
