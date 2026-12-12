<script setup lang="ts">
// A modal dialog: a heading, what the page puts inside (often a form), and
// Esc or the backdrop's Cancel closing it. Opens as soon as it's shown.
import { onMounted, ref } from 'vue'

defineProps<{ title: string }>()
const emit = defineEmits<{ close: [] }>()

const dialog = ref<HTMLDialogElement>()
onMounted(() => dialog.value?.showModal())
</script>

<template>
  <!-- Only its own cancel event (Esc): a file picker inside sends one too. -->
  <dialog
    ref="dialog"
    class="m-auto w-[min(440px,calc(100vw-32px))] rounded-2xl border border-line bg-panel p-0 text-ink shadow-xl backdrop:bg-black/30"
    aria-labelledby="app-dialog-heading"
    @cancel.self.prevent="emit('close')"
  >
    <div class="flex flex-col gap-4 p-6 phone:p-5">
      <h2 id="app-dialog-heading" class="font-display text-xl font-bold">{{ title }}</h2>
      <slot />
    </div>
  </dialog>
</template>
