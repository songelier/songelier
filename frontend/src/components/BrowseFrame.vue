<script setup lang="ts">
// The frame of every page browsing My Library or the Collection: the heading
// with the search box in the middle and Songs / Albums / Artists on the right
// (with a ring beside them while background jobs run), in the Collection its
// filters below them,
// a scrolling panel that asks for more as its end comes into view, and the
// status line below it (or the page's own footer, such as selection actions).
// A page of its own, such as a Playlist, leaves out the scope and gives its
// heading instead; it has no search or view switch.
// One Album's or artist's page (`part`) has a way back under the heading, named
// after where it leads, such as "Artists". On a phone the page scrolls as a
// whole, heading included, and such a page has only the way back above it.
import { ChevronLeft } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted, onUpdated, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import BrowseSearch from './BrowseSearch.vue'
import CollectionFilters from './CollectionFilters.vue'
import JobsIndicator from './JobsIndicator.vue'
import ViewSwitch from './ViewSwitch.vue'
import { useKeepPlace } from '@/keepPlace'
import { isPhone } from '@/phone'
import { browseRoute, type Scope } from '@/stores/browse'

const props = defineProps<{
  scope?: Scope
  /** One Album or artist, reached from a list of them. */
  part?: boolean
  /** The list a `part` without a scope is reached from: its route and name. */
  list?: { route: string; name: string }
  /** Show the `empty` slot in place of the panel. */
  empty?: boolean
  hasMore: boolean
  status: string
  statusIsError?: boolean
}>()
const emit = defineEmits<{ more: []; backgroundClick: [] }>()

const page = ref<HTMLElement>()
const panel = ref<HTMLElement>()
const sentinel = ref<HTMLElement>()
const scroller = computed(() => (isPhone.value ? page.value : panel.value))
useKeepPlace(() => scroller.value)

let observer: IntersectionObserver | undefined
function observe() {
  observer?.disconnect()
  if (!sentinel.value || !scroller.value) return
  observer = new IntersectionObserver(
    (entries) => entries.some((e) => e.isIntersecting) && emit('more'),
    {
      root: scroller.value,
      rootMargin: '600px',
    },
  )
  observer.observe(sentinel.value)
}
onMounted(observe)
watch([scroller, sentinel], observe, { flush: 'post' })
// The observer only tells of changes: after a page of few rows, such as songs
// of only a few Albums, the end can still be in view. Not after an error, as
// that would try again and again.
onUpdated(() => {
  if (sentinel.value && !props.statusIsError) observe()
})
onBeforeUnmount(() => observer?.disconnect())

const route = useRoute()
const router = useRouter()

function back() {
  if (window.history.state?.back) router.back()
  else if (props.scope) router.push(browseRoute(props.scope, route.meta.view ?? 'songs'))
  else if (props.list) router.push({ name: props.list.route })
}

const VIEW_NAMES = { songs: 'Songs', albums: 'Albums', artists: 'Artists' } as const

// Where Back leads: the page before, if there was one here, else the list of
// this view. A list is named by its view, or by its scope if it's the other's.
const backTo = computed(() => {
  void route.fullPath // the history changes with the route
  const before: unknown = window.history.state?.back
  if (typeof before !== 'string') {
    return props.list?.name ?? VIEW_NAMES[route.meta.view ?? 'songs']
  }
  const to = router.resolve(before)
  if (props.list && to.name === props.list.route) return props.list.name
  const { scope, view } = to.meta
  if (!scope || !view || (to.name !== scope && to.name !== `${scope}-${view}`)) return 'Back'
  if (scope !== props.scope) return scope === 'collection' ? 'Collection' : 'My Library'
  return VIEW_NAMES[view]
})
const backLabel = computed(() => (backTo.value === 'Back' ? 'Back' : `Back to ${backTo.value}`))
</script>

<template>
  <section
    ref="page"
    class="grid h-full min-h-0 grid-rows-[auto_1fr_auto] phone:-mx-4 phone:-mt-[18px] phone:h-[calc(100%+18px)] phone:block phone:overflow-auto phone:pt-[18px]"
  >
    <header v-if="part && isPhone" class="-mt-2.5 mb-1 flex items-center gap-2 px-2">
      <button
        class="flex min-h-11 items-center gap-1 px-2 font-bold text-member"
        :aria-label="backLabel"
        @click="back"
      >
        <ChevronLeft :size="20" aria-hidden="true" /> {{ backTo }}
      </button>
      <div class="ml-auto"><JobsIndicator /></div>
      <div class="empty:hidden"><slot name="message" /></div>
    </header>
    <header
      v-else
      class="mb-3.5 grid min-h-10 grid-cols-[1fr_minmax(0,26rem)_1fr] items-center gap-4 phone:flex phone:flex-wrap phone:gap-x-2 phone:gap-y-3 phone:px-4"
    >
      <slot name="heading">
        <h1
          class="flex-1 font-display text-3xl leading-none font-bold tracking-tight phone:leading-11"
        >
          {{ scope === 'collection' ? 'Collection' : 'My Library' }}
        </h1>
      </slot>
      <BrowseSearch v-if="scope" :scope="scope" class="phone:order-1" />
      <div v-else class="phone:hidden"></div>
      <div class="flex items-center gap-2 justify-self-end phone:contents">
        <!-- Elsewhere it is in the player bar's display. -->
        <JobsIndicator v-if="isPhone" />
        <slot name="tools" />
        <ViewSwitch v-if="scope" :scope="scope" class="phone:order-2 phone:w-full" />
      </div>
      <button
        v-if="part"
        class="col-span-3 -mt-1 -ml-1 flex w-fit items-center gap-0.5 rounded-md py-1 pr-2 text-sm font-bold text-member hover:bg-member-soft"
        :aria-label="backLabel"
        @click="back"
      >
        <ChevronLeft :size="18" aria-hidden="true" /> {{ backTo }}
      </button>
      <CollectionFilters
        v-else-if="scope === 'collection'"
        class="col-span-3 -mt-1 phone:order-3 phone:w-full"
      />
      <div class="col-span-3 empty:hidden phone:order-3 phone:w-full"><slot name="message" /></div>
    </header>

    <div v-if="empty" class="mt-12 text-center phone:px-4">
      <slot name="empty" />
    </div>
    <template v-else>
      <div
        ref="panel"
        class="min-h-0 overflow-auto rounded-t-[10px] border border-b-0 border-line bg-panel phone:overflow-visible phone:rounded-none phone:border-x-0"
        @click.self="emit('backgroundClick')"
      >
        <slot />
        <div v-if="hasMore" ref="sentinel" class="h-px"></div>
      </div>
      <!-- The status line, or what the page puts there, e.g. the actions on
           the selected songs. Always the same height, so the list never jumps. -->
      <div
        class="mb-3.5 flex h-11 items-center gap-3 rounded-b-[10px] border border-line bg-panel px-3 text-[13px] phone:mb-0 phone:rounded-none phone:border-x-0"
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
