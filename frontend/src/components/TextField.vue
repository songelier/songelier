<script setup lang="ts">
// Extra attributes (placeholder, type, ...) go to the input, not the label.
defineOptions({ inheritAttrs: false })
defineProps<{ label: string }>()
const model = defineModel<string>({ default: '' })
</script>

<template>
  <label class="flex flex-col gap-1.5 text-sm font-bold">
    {{ label }}
    <input
      v-model="model"
      v-bind="$attrs"
      class="h-12 rounded-[10px] border border-line bg-panel px-3.5 text-base font-normal text-ink focus:border-member focus:shadow-[0_0_0_3px_color-mix(in_oklab,var(--member)_25%,transparent)] focus:outline-none disabled:opacity-45"
    />
  </label>
</template>
