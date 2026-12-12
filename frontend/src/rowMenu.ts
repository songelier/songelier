// A song row's menu (ticket 23): opened by the row's "⋯" button, by
// right-clicking the row, or by the menu key or Shift+F10 on its "⋯".
// Opening it on a row that isn't selected selects that row alone, so the
// menu always acts on the selection, as in desktop music players.
import { ref, shallowRef } from 'vue'

export interface MenuPoint {
  x: number
  top: number
  bottom: number
  end?: boolean
}

export function useRowMenu(
  isSelected: (key: string) => boolean,
  selectOnly: (key: string) => void,
) {
  const at = ref<MenuPoint | null>(null)
  /** The "⋯" it was opened from: clicking it again closes the menu, and the
   * focus goes back to it. */
  const opener = shallowRef<HTMLElement | null>(null)
  /** The row it was opened on. */
  const row = ref<string | null>(null)

  function fromButton(key: string, button: HTMLElement) {
    if (at.value && opener.value === button) return close(true)
    if (!isSelected(key)) selectOnly(key)
    opener.value = button
    row.value = key
    const box = button.getBoundingClientRect()
    at.value = { x: box.right, top: box.top, bottom: box.bottom, end: true }
  }

  function fromPointer(key: string, event: MouseEvent) {
    event.preventDefault()
    const button = (event.currentTarget as HTMLElement).querySelector<HTMLElement>('.row-menu')
    // The menu key or Shift+F10: no pointer, so open below the "⋯".
    if (event.clientX === 0 && event.clientY === 0 && button) {
      close(false)
      return fromButton(key, button)
    }
    if (!isSelected(key)) selectOnly(key)
    opener.value = null
    row.value = key
    at.value = { x: event.clientX, top: event.clientY, bottom: event.clientY }
  }

  /** The menu key or Shift+F10 on a row's "⋯". Browsers don't all turn
   * these into a right-click (Chrome on a Mac never does), so they're
   * handled here. */
  function fromKey(key: string, event: KeyboardEvent) {
    if (event.key !== 'ContextMenu' && !(event.shiftKey && event.key === 'F10')) return
    event.preventDefault()
    if (at.value) close(false)
    fromButton(key, event.currentTarget as HTMLElement)
  }

  function close(refocus: boolean) {
    at.value = null
    if (refocus) opener.value?.focus()
    opener.value = null
    row.value = null
  }

  /** Whether the menu is open on this row, for its "⋯"'s aria-expanded. */
  function isOpenOn(key: string): boolean {
    return at.value !== null && row.value === key
  }

  return { at, opener, fromButton, fromPointer, fromKey, close, isOpenOn }
}
