<script setup lang="ts">
// A "⋯" button opening a menu of actions (see ActionMenu for the keys).
// With `text` it's a small text button instead (a rounded rectangle, like
// every button that doesn't play), such as "Actions" in a bar; `up` opens
// the menu above it, for bars at the bottom of the page, and `end` lines it
// up with the button's right edge. `small` is a 30px "⋯", for tight rows
// such as the Member row. On a phone the menu comes up from the bottom of the
// screen instead, and the button is large enough for a thumb.
import { Ellipsis } from '@lucide/vue'
import { ref } from 'vue'

import ActionMenu from './ActionMenu.vue'
import ActionSheet from './ActionSheet.vue'
import { isPhone } from '@/phone'

export interface MenuItem {
  label: string
  /** Removing or deleting: shown in the danger colour. */
  danger?: boolean
  /** Why it can't be chosen now: shown greyed out, with this as its hint. */
  unavailable?: string
  /** Starts a new group, with a line above it. */
  divider?: boolean
  /** A submenu, such as the Playlists to add to, instead of an action. */
  items?: MenuItem[]
  /** A check-mark item, such as a column to show: choosing it toggles it
   * and leaves the menu open. */
  checked?: boolean
  action?: () => void
}

defineProps<{
  label: string
  items: MenuItem[]
  text?: string
  up?: boolean
  end?: boolean
  small?: boolean
}>()

const open = ref<'first' | 'last' | null>(null)
const button = ref<HTMLButtonElement>()

function close(refocus: boolean) {
  open.value = null
  if (refocus) button.value?.focus()
}
</script>

<template>
  <div class="relative">
    <button
      ref="button"
      :class="
        text
          ? 'inline-flex h-8 phone:h-11 items-center justify-center gap-2 rounded-[10px] px-3 text-sm font-bold whitespace-nowrap text-member hover:bg-member-soft'
          : small
            ? 'grid size-[30px] phone:size-11 place-items-center rounded-full hover:bg-member-soft hover:text-member'
            : 'grid size-10 phone:size-11 place-items-center rounded-full border border-line bg-panel hover:bg-mist'
      "
      :aria-label="text ? undefined : label"
      :title="label"
      aria-haspopup="menu"
      :aria-expanded="!!open"
      @click="open ? close(true) : (open = 'first')"
      @keydown.down.prevent="open = 'first'"
      @keydown.up.prevent="open = 'last'"
    >
      <template v-if="text"><slot name="icon" />{{ text }}</template>
      <Ellipsis v-else :size="small ? 16 : 18" aria-hidden="true" />
    </button>
    <ActionSheet v-if="open && isPhone" :items="items" :label="label" @close="close" />
    <ActionMenu
      v-else-if="open"
      :items="items"
      :label="label"
      :focus="open"
      :ignore="button"
      class="absolute"
      :class="[up ? 'bottom-full mb-1' : 'top-full mt-1', end ? 'right-0' : 'left-0']"
      @close="close"
    />
  </div>
</template>
