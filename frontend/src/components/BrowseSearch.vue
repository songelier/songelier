<script setup lang="ts">
// The search box of My Library and the Collection. Typing narrows the view
// you're in (songs, Albums or artists); the search lives in the address as
// ?q=, so Back, reloading and links keep it. On one Album's or artist's page
// a search goes back to the whole list.
//
// "/" (as on GitHub and YouTube) and Cmd/Ctrl+F (as in Apple Music) jump to
// the box from anywhere on the page. Cmd/Ctrl+F takes over the browser's find
// on these pages: it would only see the songs loaded so far.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import SearchField from './SearchField.vue'
import { browseRoute, filtersOf, type Scope, searchOf } from '@/stores/browse'

const props = defineProps<{ scope: Scope }>()
const route = useRoute()
const router = useRouter()

const text = ref(searchOf(route.query))
// Follow the address, e.g. after Back or a link.
watch(
  () => searchOf(route.query),
  (search) => {
    if (search.trim() !== text.value.trim()) text.value = search
  },
)

let timer: ReturnType<typeof setTimeout> | undefined
watch(text, (typed) => {
  clearTimeout(timer)
  timer = setTimeout(() => search(typed.trim()), 250)
})
onBeforeUnmount(() => clearTimeout(timer))

const field = ref<InstanceType<typeof SearchField>>()

function typingSomewhere(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))
  )
}

function jumpToSearch(event: KeyboardEvent): void {
  const slash =
    event.key === '/' &&
    !event.metaKey &&
    !event.ctrlKey &&
    !event.altKey &&
    !typingSomewhere(event.target)
  const find =
    event.key.toLowerCase() === 'f' &&
    (event.metaKey || event.ctrlKey) &&
    !event.altKey &&
    !event.shiftKey
  if (!slash && !find) return
  event.preventDefault()
  field.value?.focus()
}

onMounted(() => window.addEventListener('keydown', jumpToSearch))
onBeforeUnmount(() => window.removeEventListener('keydown', jumpToSearch))

function search(words: string) {
  if (words === searchOf(route.query)) return
  const target = browseRoute(props.scope, route.meta.view ?? 'songs', words, filtersOf(route.query))
  // Stay on the list's address while typing; leave a single Album or artist.
  if (route.name === target.name) router.replace(target)
  else router.push(target)
}
</script>

<template>
  <SearchField
    ref="field"
    v-model="text"
    shortcut="/"
    class="w-full"
    :placeholder="scope === 'collection' ? 'Search the Collection' : 'Search my Library'"
    @keydown.esc="text = ''"
  />
</template>
