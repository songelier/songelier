// Going back to a list returns to the place it was left at. (Only Back does:
// opening a list from a link or a tab starts at its top, freshly loaded.)
import { onBeforeUnmount, onMounted, onUpdated } from 'vue'
import { onBeforeRouteLeave, useRoute } from 'vue-router'

const places = new Map<string, number>()

// The full player on a phone is a "#…" of the page it opened on.
const addressOf = (fullPath: string) => fullPath.split('#')[0]!

/** Whether this page was left earlier, and come back to with Back: the
 * router then notes the page that Forward leads to. */
export function cameBack(fullPath: string): boolean {
  return !!window.history.state?.forward && places.has(addressOf(fullPath))
}

export function useKeepPlace(scroller: () => HTMLElement | null | undefined) {
  const { fullPath } = useRoute()
  let wanted = cameBack(fullPath) ? places.get(addressOf(fullPath))! : 0

  onBeforeRouteLeave((_to, from) => {
    places.set(addressOf(from.fullPath), scroller()?.scrollTop ?? 0)
  })

  // As soon as enough is loaded, unless they scroll somewhere themselves first.
  function goThere() {
    const box = scroller()
    if (!wanted || !box || box.scrollHeight - box.clientHeight < wanted) return
    box.scrollTop = wanted
    wanted = 0
  }
  const forget = () => (wanted = 0)
  const gestures = ['wheel', 'touchstart', 'mousedown', 'keydown']

  onMounted(() => {
    goThere()
    for (const g of gestures) window.addEventListener(g, forget, { passive: true })
  })
  onUpdated(goThere)
  onBeforeUnmount(() => {
    for (const g of gestures) window.removeEventListener(g, forget)
  })
}
