<script setup lang="ts">
// danger: a soft red button, for removing or deleting things.
// small: for tight bars, such as the selection actions under a list.
withDefaults(
  defineProps<{ variant?: 'primary' | 'secondary' | 'quiet' | 'danger'; small?: boolean }>(),
  { variant: 'secondary' },
)
</script>

<template>
  <button
    class="inline-flex items-center justify-center gap-2 rounded-[10px] font-bold whitespace-nowrap disabled:opacity-45"
    :class="{
      'h-10 px-4 phone:h-11': !small,
      'h-8 px-3 text-sm phone:h-11': small,
      'bg-member text-on-member': variant === 'primary',
      'border border-line bg-panel hover:enabled:bg-mist': variant === 'secondary',
      'text-member hover:enabled:bg-member-soft': variant === 'quiet',
      'border border-danger/30 bg-danger-soft text-danger hover:enabled:border-danger/60 hover:enabled:bg-danger/20':
        variant === 'danger',
    }"
  >
    <slot />
  </button>
</template>
