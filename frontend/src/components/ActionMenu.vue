<script setup lang="ts">
// The menu of actions itself, opened by MenuButton's "⋯" or by right-clicking
// a song row. Arrow keys move between the items, Enter chooses, Right opens a
// submenu (such as Add to Playlist) and Left closes it again; Escape, Tab or
// a click elsewhere closes the menu. A divider starts a new group, and
// check-mark items toggle without closing it.
// Placed by the parent through its classes, or, with `at`, fixed at a point
// on the screen (a right-click, or below a row's "⋯"), kept inside the window.
import { Check } from '@lucide/vue'
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

import type { MenuItem } from './MenuButton.vue'

const props = defineProps<{
  items: MenuItem[]
  label: string
  /** Fixed at this point: x, and the top and bottom of what it opens from.
   * It opens below, or above when there's no room; `end` lines up its right
   * edge with x. */
  at?: { x: number; top: number; bottom: number; end?: boolean }
  /** Clicks here don't close it, such as the button that toggles it. */
  ignore?: HTMLElement
  /** Which item gets the focus when it opens. */
  focus?: 'first' | 'last'
  /** A submenu: opens beside its item, and Left closes it. */
  sub?: boolean
}>()

const emit = defineEmits<{
  /** Closed; refocus: give the focus back to what opened it. */
  close: [refocus: boolean]
  /** A submenu's item was chosen: the whole menu closes. */
  chosen: []
}>()

function done() {
  if (props.sub) emit('chosen')
  else emit('close', true)
}

const menu = ref<HTMLElement>()
const place = ref<Record<string, string>>({})
// The item whose submenu is open, by index.
const opened = ref<number | null>(null)
const subFocus = ref<'first' | undefined>()

function menuItems(): HTMLElement[] {
  return [...(menu.value?.querySelectorAll<HTMLElement>(':scope > div > [role^="menuitem"]') ?? [])]
}

function focusItem(index: number) {
  const all = menuItems()
  all[(index + all.length) % all.length]?.focus()
}

function openSub(index: number, focusFirst: boolean) {
  subFocus.value = focusFirst ? 'first' : undefined
  opened.value = index
}

function closeSub(refocus: boolean) {
  const index = opened.value
  opened.value = null
  if (refocus && index !== null) focusItem(index)
}

function choose(item: MenuItem, index: number) {
  if (item.unavailable) return
  if (item.items) return openSub(index, true)
  if (item.checked !== undefined) return item.action?.()
  done()
  item.action?.()
}

function onKey(event: KeyboardEvent) {
  const all = menuItems()
  const current = all.indexOf(document.activeElement as HTMLElement)
  if (current === -1) return // in the submenu: it handles its own keys
  const moves: Record<string, number> = {
    ArrowDown: current + 1,
    ArrowUp: current - 1,
    Home: 0,
    End: -1,
  }
  if (event.key in moves) {
    event.preventDefault()
    closeSub(false)
    focusItem(moves[event.key]!)
  } else if (event.key === 'ArrowRight' && props.items[current]?.items) {
    event.preventDefault()
    openSub(current, true)
  } else if (event.key === 'ArrowLeft' && props.sub) {
    event.preventDefault()
    event.stopPropagation()
    emit('close', true)
  } else if (event.key === 'Escape') {
    event.preventDefault()
    event.stopPropagation()
    emit('close', true)
  } else if (event.key === 'Tab') {
    emit('close', false)
  }
}

function outside(event: Event) {
  const target = event.target as Node
  if (menu.value?.contains(target) || props.ignore?.contains(target)) return
  emit('close', false)
}

// Scrolling the page under a menu fixed to the screen would leave it behind,
// so the wheel or a moving finger outside it closes it. (Not the scroll event
// itself: one from a scroll just before the menu opened can arrive after.)
function scrolled(event: Event) {
  if (!menu.value?.contains(event.target as Node)) emit('close', false)
}

onMounted(async () => {
  if (!props.sub) document.addEventListener('mousedown', outside)
  if (props.at) {
    window.addEventListener('wheel', scrolled, { capture: true, passive: true })
    window.addEventListener('touchmove', scrolled, { capture: true, passive: true })
  }
  await nextTick()
  const box = menu.value!.getBoundingClientRect()
  if (props.at) {
    const { x, top, bottom, end } = props.at
    const left = Math.min(Math.max(8, end ? x - box.width : x), innerWidth - box.width - 8)
    const below = bottom + 4 + box.height <= innerHeight - 8
    place.value = {
      left: `${left}px`,
      top: `${below ? bottom + 4 : Math.max(8, top - 4 - box.height)}px`,
    }
  } else if (props.sub && box.right > innerWidth - 8) {
    place.value = { left: 'auto', right: '100%' } // no room on the right: open left
  }
  if (props.focus) focusItem(props.focus === 'first' ? 0 : -1)
})

onBeforeUnmount(() => {
  document.removeEventListener('mousedown', outside)
  window.removeEventListener('wheel', scrolled, { capture: true })
  window.removeEventListener('touchmove', scrolled, { capture: true })
})
</script>

<template>
  <div
    ref="menu"
    role="menu"
    :aria-label="label"
    class="z-30 flex min-w-56 flex-col rounded-[10px] border border-line bg-panel p-1 text-sm text-ink shadow-lg"
    :class="[
      at ? 'fixed' : '',
      sub ? 'absolute top-[-5px] left-full max-h-[min(28rem,calc(100vh-16px))] overflow-auto' : '',
      items.some((i) => i.items) ? '' : 'max-h-[min(28rem,calc(100vh-16px))] overflow-auto',
    ]"
    :style="place"
    @keydown="onKey"
  >
    <div v-for="(item, index) in items" :key="index" class="relative">
      <hr v-if="item.divider" class="mx-2 my-1 border-line" />
      <button
        :role="item.checked === undefined ? 'menuitem' : 'menuitemcheckbox'"
        :aria-checked="item.checked"
        tabindex="-1"
        class="flex w-full items-center justify-between gap-4 rounded-[7px] px-3 py-1.5 text-left whitespace-nowrap hover:bg-mist focus:bg-mist focus:outline-none"
        :class="{
          'text-danger': item.danger && !item.unavailable,
          'cursor-default text-muted': item.unavailable,
          'bg-mist': opened === index,
        }"
        :aria-disabled="item.unavailable ? 'true' : undefined"
        :aria-haspopup="item.items ? 'menu' : undefined"
        :aria-expanded="item.items ? opened === index : undefined"
        @click="choose(item, index)"
        @mouseenter="item.items ? openSub(index, false) : closeSub(false)"
      >
        <span class="flex items-start gap-2">
          <span v-if="items.some((i) => i.checked !== undefined)" class="w-4 shrink-0">
            <Check v-if="item.checked" :size="16" aria-hidden="true" class="mt-px" />
          </span>
          <span>
            {{ item.label }}
            <span v-if="item.unavailable" class="block text-xs whitespace-normal">
              {{ item.unavailable }}
            </span>
          </span>
        </span>
        <span v-if="item.items" aria-hidden="true" class="text-muted">›</span>
      </button>
      <ActionMenu
        v-if="item.items && opened === index"
        :items="item.items"
        :label="item.label"
        :focus="subFocus"
        sub
        @close="(refocus) => (refocus ? closeSub(true) : emit('close', false))"
        @chosen="done"
      />
    </div>
  </div>
</template>
