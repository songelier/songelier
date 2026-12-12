<script setup lang="ts">
// The heading of everything by one artist: the name, a few details and the
// actions on all of it.
defineProps<{ title: string; details: string[] }>()
</script>

<template>
  <div class="border-b border-line p-5 phone:px-4">
    <h2 class="font-display text-2xl leading-tight font-bold tracking-tight">{{ title }}</h2>
    <p v-for="line in details" :key="line" class="text-sm text-muted">{{ line }}</p>
    <div class="mt-3 flex flex-wrap items-center gap-2">
      <slot />
    </div>
  </div>
</template>
