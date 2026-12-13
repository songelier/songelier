<script setup lang="ts" generic="T">
// A list that may run to thousands: the first of them, and the rest if asked.
import { computed, ref } from 'vue'

import BaseButton from './BaseButton.vue'

const FIRST = 200

const props = defineProps<{ items: T[] }>()

const all = ref(false)
const shown = computed(() => (all.value ? props.items : props.items.slice(0, FIRST)))
</script>

<template>
  <ul>
    <li v-for="(item, index) in shown" :key="index">
      <slot :item="item" />
    </li>
  </ul>
  <BaseButton v-if="shown.length < items.length" small variant="quiet" @click="all = true">
    Show {{ (items.length - shown.length).toLocaleString() }} more
  </BaseButton>
</template>
