<script setup lang="ts">
// Loved, disliked or neither, as desktop music players mark songs: a filled heart for loved, a
// cracked heart for disliked, and an empty heart that only shows on hover.
// Clicking goes neither, loved, disliked, neither.
import { Heart, HeartCrack } from '@lucide/vue'
import { computed } from 'vue'

import type { Mark } from '@/music'

const props = defineProps<{ mark: Mark | null; title: string; editable?: boolean }>()
const emit = defineEmits<{ mark: [mark: Mark | null] }>()

const next = computed<Mark | null>(() =>
  props.mark === null ? 'loved' : props.mark === 'loved' ? 'disliked' : null,
)
const label = computed(() => {
  if (props.mark === 'loved') return `You love “${props.title}”. Mark it as disliked`
  if (props.mark === 'disliked') return `You dislike “${props.title}”. Clear the mark`
  return `Love “${props.title}”`
})
</script>

<template>
  <button
    v-if="editable"
    class="mark grid h-5 w-5 place-items-center rounded"
    :class="mark ?? 'none'"
    :aria-label="label"
    :title="label"
    @click.stop="emit('mark', next)"
    @dblclick.stop
  >
    <HeartCrack v-if="mark === 'disliked'" :size="13" aria-hidden="true" />
    <Heart
      v-else
      :size="13"
      :fill="mark === 'loved' ? 'currentColor' : 'none'"
      aria-hidden="true"
    />
  </button>
  <span v-else-if="mark" class="mark grid h-5 w-5 place-items-center" :class="mark">
    <Heart v-if="mark === 'loved'" :size="13" fill="currentColor" aria-label="Loved" />
    <HeartCrack v-else :size="13" aria-label="Disliked" />
  </span>
  <span v-else class="inline-block h-5 w-5"></span>
</template>

<style scoped>
.mark.loved {
  color: var(--member);
}
.mark.disliked {
  color: var(--muted);
}
.mark.none {
  color: var(--star-idle, transparent);
}
/* Pointing at the heart draws it in the Member's colour: it can be clicked. */
button.mark:hover,
button.mark:focus-visible {
  color: var(--member);
}
</style>
