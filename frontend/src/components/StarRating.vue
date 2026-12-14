<script setup lang="ts">
// Shows 0-5 stars. Empty stars are hidden until hovered, as in desktop players; set
// `showEmpty` where the rating must always be visible. Lists restyle the
// star-on / star-off classes for hover and selection.
//
// Editable: hovering previews, clicking a star sets that rating, clicking the
// current rating's star clears it. It is one slider for the keyboard: arrow
// keys, Home, End or a digit from 0 to 5.
import { computed, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    value: number
    size?: number
    showEmpty?: boolean
    editable?: boolean
    label?: string
  }>(),
  { size: 12, showEmpty: false, editable: false, label: 'Rating' },
)
const emit = defineEmits<{ rate: [stars: number] }>()

// Only a mouse or pen points: a finger's tap would count as pointing until the
// next tap somewhere else, and hide the real rating.
const hovered = ref<number | null>(null)
function pointAt(star: number, event: PointerEvent) {
  if (event.pointerType !== 'touch') hovered.value = star
}
const shown = computed(() => hovered.value ?? props.value)
const valueText = computed(() => `${props.value} of 5 stars`)

function rate(stars: number) {
  emit('rate', Math.max(0, Math.min(5, stars)))
}

function onKey(event: KeyboardEvent) {
  const keys: Record<string, number> = {
    ArrowRight: props.value + 1,
    ArrowUp: props.value + 1,
    ArrowLeft: props.value - 1,
    ArrowDown: props.value - 1,
    Home: 0,
    End: 5,
  }
  const next = /^[0-5]$/.test(event.key) ? Number(event.key) : keys[event.key]
  if (next === undefined) return
  event.preventDefault()
  event.stopPropagation()
  if (next !== props.value) rate(next)
}
</script>

<template>
  <span
    v-if="editable"
    class="star-rating editable inline-flex"
    role="slider"
    tabindex="0"
    :aria-label="label"
    aria-valuemin="0"
    aria-valuemax="5"
    :aria-valuenow="value"
    :aria-valuetext="valueText"
    @keydown="onKey"
    @pointerleave="hovered = null"
  >
    <svg
      v-for="i in 5"
      :key="i"
      viewBox="0 0 20 20"
      :width="size"
      :height="size"
      aria-hidden="true"
      :class="i <= shown ? 'star-on' : 'star-empty'"
      @pointerenter="pointAt(i, $event)"
      @click.stop="rate(i === value ? 0 : i)"
    >
      <path
        fill="currentColor"
        d="M10 1.8l2.5 5.3 5.7.7-4.2 4 1.1 5.7L10 14.7l-5.1 2.8 1.1-5.7-4.2-4 5.7-.7z"
      />
    </svg>
  </span>
  <span v-else class="star-rating inline-flex" role="img" :aria-label="valueText">
    <svg
      v-for="i in 5"
      :key="i"
      viewBox="0 0 20 20"
      :width="size"
      :height="size"
      aria-hidden="true"
      :class="i <= value ? 'star-on' : showEmpty ? 'star-empty' : 'star-off'"
    >
      <path
        fill="currentColor"
        d="M10 1.8l2.5 5.3 5.7.7-4.2 4 1.1 5.7L10 14.7l-5.1 2.8 1.1-5.7-4.2-4 5.7-.7z"
      />
    </svg>
  </span>
</template>

<style scoped>
.star-on {
  color: var(--member);
}
.star-empty {
  color: var(--line);
}
.star-off {
  color: transparent;
}
.editable {
  cursor: pointer;
  border-radius: 3px;
}
/* Unrated stars hide until the row is hovered or the stars are focused. */
.editable:not(:hover, :focus-visible) .star-empty {
  color: var(--star-idle, transparent);
}
.editable svg {
  box-sizing: content-box;
  padding: 0 1px;
}
</style>
