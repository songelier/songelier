import { ref, type Ref } from 'vue'

import { isPhone } from '@/phone'

export interface SelectGesture {
  /** Cmd or Ctrl held: add or remove one row. */
  toggle: boolean
  /** Shift held: select from the last clicked row to this one. */
  range: boolean
}

/** What a click in the Inbox's lists selects. Without those keys, a phone's
 * taps add and remove one at a time. */
export function gestureOf(event: MouseEvent): SelectGesture {
  return { toggle: event.metaKey || event.ctrlKey || isPhone.value, range: event.shiftKey }
}

/** Multiple selection in a list, the way desktop music apps do it. */
export function useSelection(ids: () => string[]) {
  const selected: Ref<Set<string>> = ref(new Set())
  let anchor: string | undefined

  function select(id: string, { toggle, range }: SelectGesture): void {
    const all = ids()
    const from = anchor === undefined ? -1 : all.indexOf(anchor)
    if (range && from !== -1) {
      const to = all.indexOf(id)
      const span = all.slice(Math.min(from, to), Math.max(from, to) + 1)
      selected.value = new Set(toggle ? [...selected.value, ...span] : span)
      return
    }
    if (toggle) {
      const next = new Set(selected.value)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      selected.value = next
    } else {
      selected.value = new Set([id])
    }
    anchor = id
  }

  function clear(): void {
    selected.value = new Set()
    anchor = undefined
  }

  return { selected, select, clear }
}
