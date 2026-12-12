<script setup lang="ts" generic="T extends string">
// A small set of mutually exclusive views, e.g. Songs / Albums.
defineProps<{ options: { value: T; label: string }[]; label: string }>()
// `choose` also tells of a click on the option already chosen.
const emit = defineEmits<{ choose: [value: T] }>()
const model = defineModel<T>({ required: true })

function choose(value: T) {
  model.value = value
  emit('choose', value)
}
</script>

<template>
  <div
    class="flex rounded-[10px] border border-line bg-panel p-[3px]"
    role="radiogroup"
    :aria-label="label"
  >
    <button
      v-for="option in options"
      :key="option.value"
      role="radio"
      :aria-checked="model === option.value"
      class="rounded-[7px] px-3.5 py-[3px] text-sm phone:min-h-11 phone:flex-auto phone:px-2 phone:whitespace-nowrap"
      :class="model === option.value ? 'bg-ink text-panel' : 'hover:bg-mist'"
      @click="choose(option.value)"
    >
      {{ option.label }}
    </button>
  </div>
</template>
