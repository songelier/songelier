<script setup lang="ts">
// Pick one of the Member colours.
import { Check } from '@lucide/vue'

import { MEMBER_COLORS, type MemberColor } from '@/member'

defineProps<{ label: string }>()
const model = defineModel<MemberColor>({ required: true })
</script>

<template>
  <div class="flex flex-wrap gap-2" role="radiogroup" :aria-label="label">
    <button
      v-for="color in MEMBER_COLORS"
      :key="color"
      type="button"
      role="radio"
      :aria-checked="model === color"
      :aria-label="color"
      :title="color"
      class="grid size-8 place-items-center rounded-full text-white phone:size-11 ring-offset-2 ring-offset-panel"
      :class="{ 'ring-2 ring-ink': model === color }"
      :style="{ background: `var(--${color})` }"
      @click="model = color"
    >
      <Check v-if="model === color" :size="16" :stroke-width="3" aria-hidden="true" />
    </button>
  </div>
</template>
