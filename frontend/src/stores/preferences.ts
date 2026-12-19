// A Member's saved choices: the columns of each song list, each list's sort order, and the views last chosen. They're kept
// on the server with the Member, so they follow them between devices; never
// searches. A change shows at once and is saved in the background: a lost
// save is only a lost preference.
import { defineStore } from 'pinia'
import { computed } from 'vue'

import { api } from '@/api'
import { COLUMN_LISTS, COLUMNS, type ColumnKey, type ColumnList, defaultColumns } from '@/columns'
import type { ViewSort } from '@/music'
import type { BrowseView } from './browse'
import { useSessionStore } from './session'

/** The Inbox Album by Album, or as one list of songs. */
export type InboxView = 'albums' | 'songs'

interface Preferences {
  view?: BrowseView
  inbox_view?: InboxView
  /** By list, as "library.wide": narrow windows had their own once. */
  columns?: Record<string, ColumnKey[]>
  /** By list. */
  sort?: Record<string, ViewSort>
}

const VIEWS: readonly unknown[] = ['songs', 'albums', 'artists'] satisfies BrowseView[]
const INBOX_VIEWS: readonly unknown[] = ['albums', 'songs'] satisfies InboxView[]

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isColumn(key: unknown): key is ColumnKey {
  return typeof key === 'string' && Object.hasOwn(COLUMNS, key)
}

/**
 * The preferences as stored, with only what has the shape saved here: the
 * server keeps whatever it is sent, so an old or broken value, or one sent by
 * hand, is left out, and its default is used instead.
 */
export function readable(stored: unknown): Preferences {
  const raw = isRecord(stored) ? stored : {}
  const found: Preferences = {}
  if (VIEWS.includes(raw.view)) found.view = raw.view as BrowseView
  if (INBOX_VIEWS.includes(raw.inbox_view)) found.inbox_view = raw.inbox_view as InboxView
  // Only the lists there are, so no other key is copied.
  if (isRecord(raw.columns)) {
    const columns: Record<string, ColumnKey[]> = {}
    for (const list of COLUMN_LISTS) {
      const keys = raw.columns[`${list}.wide`]
      if (Array.isArray(keys)) columns[`${list}.wide`] = [...new Set(keys.filter(isColumn))]
    }
    found.columns = columns
  }
  if (isRecord(raw.sort)) {
    const sort: Record<string, ViewSort> = {}
    for (const list of COLUMN_LISTS) {
      const state = raw.sort[list]
      if (
        isRecord(state) &&
        (isColumn(state.key) || state.key === 'position') &&
        typeof state.descending === 'boolean'
      )
        sort[list] = { key: state.key, descending: state.descending }
    }
    found.sort = sort
  }
  return found
}

export const usePreferencesStore = defineStore('preferences', () => {
  const session = useSessionStore()
  // Saving starts from these, so a change also puts right what was wrong.
  const saved = computed(() => readable(session.member?.preferences))

  function save(changes: Record<string, unknown>): void {
    const member = session.member
    if (!member) return
    const merged = { ...member.preferences, ...changes }
    for (const [key, value] of Object.entries(changes)) if (value == null) delete merged[key]
    member.preferences = merged
    api('/me/preferences', { method: 'PATCH', body: changes }).catch(() => {})
  }

  function columns(list: ColumnList): ColumnKey[] {
    const chosen = saved.value.columns?.[`${list}.wide`] ?? []
    if (!chosen.length) return defaultColumns(list)
    return chosen.includes('title') ? chosen : ['title', ...chosen]
  }

  /** Save the columns of a list; null goes back to the defaults. */
  function setColumns(list: ColumnList, shown: ColumnKey[] | null): void {
    const all = { ...saved.value.columns }
    if (shown) all[`${list}.wide`] = shown
    else delete all[`${list}.wide`]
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

  const inboxView = computed<InboxView>(() => saved.value.inbox_view ?? 'albums')

  function setInboxView(chosen: InboxView): void {
    if (chosen !== inboxView.value) save({ inbox_view: chosen === 'albums' ? null : chosen })
  }

  /** Every list's columns and sort order, and the views, back to the defaults. Returns what went wrong, if anything. */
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

  return {
    columns,
    setColumns,
    sortOf,
    setSort,
    view,
    setView,
    inboxView,
    setInboxView,
    resetViews,
  }
})
