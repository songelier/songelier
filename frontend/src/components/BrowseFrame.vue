<script setup lang="ts">
// The frame of every page browsing My Library or the Collection: the heading
// with the search box in the middle and Songs / Albums / Artists on the right
// (with a ring beside them while background jobs run),
// a scrolling panel that asks for more as its end comes into view, and the
// status line below it (or the page's own footer, such as selection actions).
// A page of its own, such as a Playlist, leaves out the scope and gives its
// heading instead; it has no search or view switch.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

import BrowseSearch from './BrowseSearch.vue'
import JobsIndicator from './JobsIndicator.vue'
import ViewSwitch from './ViewSwitch.vue'
import type { Scope } from '@/stores/browse'

defineProps<{
  scope?: Scope
  /** Show the `empty` slot in place of the panel. */
  empty?: boolean
  hasMore: boolean
  status: string
  statusIsError?: boolean
}>()
const emit = defineEmits<{ more: []; backgroundClick: [] }>()

const scroller = ref<HTMLElement>()
const sentinel = ref<HTMLElement>()

let observer: IntersectionObserver | undefined
onMounted(() => {
  observer = new IntersectionObserver(
    (entries) => entries.some((e) => e.isIntersecting) && emit('more'),
    {
      root: scroller.value,
      rootMargin: '600px',
    },
  )
  if (sentinel.value) observer.observe(sentinel.value)
})
watch(sentinel, (element, previous) => {
  if (previous) observer?.unobserve(previous)
  if (element) observer?.observe(element)
})
onBeforeUnmount(() => observer?.disconnect())

defineExpose({ scroller })
</script>

<template>
  <section class="grid h-full min-h-0 grid-rows-[auto_1fr_auto]">
    <header class="mb-3.5 grid min-h-10 grid-cols-[1fr_minmax(0,26rem)_1fr] items-center gap-4">
      <slot name="heading">
        <h1 class="font-display text-3xl leading-none font-bold tracking-tight">
          {{ scope === 'collection' ? 'Collection' : 'My Library' }}
        </h1>
      </slot>
      <BrowseSearch v-if="scope" :scope="scope" />
      <div v-else></div>
      <div class="flex items-center gap-2 justify-self-end">
        <JobsIndicator />
        <ViewSwitch v-if="scope" :scope="scope" />
      </div>
      <div class="col-span-3 empty:hidden"><slot name="message" /></div>
    </header>

    <div v-if="empty" class="mt-12 text-center">
      <slot name="empty" />
    </div>
    <template v-else>
      <div
        ref="scroller"
        class="min-h-0 overflow-auto rounded-t-[10px] border border-b-0 border-line bg-panel"
        @click.self="emit('backgroundClick')"
      >
        <slot />
        <div v-if="hasMore" ref="sentinel" class="h-px"></div>
      </div>
      <!-- The status line, or what the page puts there, e.g. the actions on
           the selected songs. Always the same height, so the list never jumps. -->
      <div
        class="mb-3.5 flex h-11 items-center gap-3 rounded-b-[10px] border border-line bg-panel px-3 text-[13px]"
      >
        <slot name="footer">
          <p class="flex-1 text-center" :class="statusIsError ? 'text-danger' : 'text-muted'">
            {{ status }}
          </p>
        </slot>
      </div>
    </template>
  </section>
</template>
