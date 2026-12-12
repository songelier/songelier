// A Member's saved choices (ticket 25): the columns of each song list per
// size class, each list's sort order, and the view last chosen. They're kept
// on the server with the Member, so they follow them between devices; never
// searches. A change shows at once and is saved in the background: a lost
// save is only a lost preference.
import { defineStore } from 'pinia'
import { computed } from 'vue'

import { api } from '@/api'
import { COLUMNS, type ColumnKey, type ColumnList, defaultColumns, type SizeClass } from '@/columns'
import type { ViewSort } from '@/music'
import type { BrowseView } from './browse'
import { useSessionStore } from './session'

interface Preferences {
  view?: BrowseView
  /** By list and size class, e.g. "library.wide". */
  columns?: Record<string, ColumnKey[]>
  /** By list. */
  sort?: Record<string, ViewSort>
}

export const usePreferencesStore = defineStore('preferences', () => {
  const session = useSessionStore()
  const saved = computed(() => (session.member?.preferences ?? {}) as Preferences)

  function save(changes: Record<string, unknown>): void {
    const member = session.member
    if (!member) return
    const merged = { ...member.preferences, ...changes }
    for (const [key, value] of Object.entries(changes)) if (value == null) delete merged[key]
    member.preferences = merged
    api('/me/preferences', { method: 'PATCH', body: changes }).catch(() => {})
  }

  function columns(list: ColumnList, size: SizeClass): ColumnKey[] {
    const chosen = (saved.value.columns?.[`${list}.${size}`] ?? []).filter((k) => k in COLUMNS)
    if (!chosen.length) return defaultColumns(list, size)
    return chosen.includes('title') ? chosen : ['title', ...chosen]
  }

  /** Save the columns of a list; null goes back to the defaults. */
  function setColumns(list: ColumnList, size: SizeClass, shown: ColumnKey[] | null): void {
    const all = { ...saved.value.columns }
    if (shown) all[`${list}.${size}`] = shown
    else delete all[`${list}.${size}`]
    save({ columns: all })
  }

  function sortOf(list: ColumnList): ViewSort | undefined {
    return saved.value.sort?.[list]
  }

  function setSort(list: ColumnList, state: ViewSort | undefined): void {
    const all = { ...saved.value.sort }
    if (state) all[list] = state
    else delete all[list]
    save({ sort: all })
  }

  const view = computed<BrowseView>(() => saved.value.view ?? 'songs')

  function setView(chosen: BrowseView): void {
    if (chosen !== view.value) save({ view: chosen === 'songs' ? null : chosen })
  }

  /** Every list's columns and sort order, and the view, back to the defaults
   * (ticket 30). Returns what went wrong, if anything. */
  async function resetViews(): Promise<string | null> {
    try {
      const left = await api<Record<string, unknown>>('/me/preferences/reset-views', {
        method: 'POST',
      })
      if (session.member) session.member.preferences = left
      return null
    } catch {
      return "Couldn't reset the views. Try again."
    }
  }

  return { columns, setColumns, sortOf, setSort, view, setView, resetViews }
})
