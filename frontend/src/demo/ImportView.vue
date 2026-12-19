<script setup lang="ts">
// The Import page in the demo: the Inbox as usual, with an explanation in the
// drop zone's place.
import ImportView from '@/views/ImportView.vue'
import ImportExplained from './ImportExplained.vue'
</script>

<template>
  <ImportView>
    <template #intake="{ compact }">
      <ImportExplained :compact="compact" />
    </template>
  </ImportView>
</template>
