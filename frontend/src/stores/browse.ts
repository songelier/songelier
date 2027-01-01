import { computed, ref, type Ref } from 'vue'
import { defineStore } from 'pinia'

import { fetchRows, PAGE_SIZE } from '@/paging'
import { filterParams, type SongFilter } from './trackList'

export interface ArtistRow {
  key: string
  name: string
  albums: number
  songs: number
  seconds: number
  in_library: number
}

/** Which list a page browses: My Library or the whole Collection. */
export type Scope = 'library' | 'collection'
export type BrowseView = 'songs' | 'albums' | 'artists'

/** The route of a view of My Library or the Collection, with a search, and
 * in the Collection its filters. */
export function browseRoute(
  scope: Scope,
  view: BrowseView,
  search = '',
  filters: CollectionFilters = {},
) {
  return {
    name: view === 'songs' ? scope : `${scope}-${view}`,
    query: {
      ...(search ? { q: search } : {}),
      ...(scope === 'collection' ? filterQuery(filters) : {}),
    },
  }
}

/** The search in a route's query, or ''. */
export function searchOf(query: Record<string, unknown>): string {
  return typeof query.q === 'string' ? query.q : ''
}

/** What the Collection can leave out, in every view: the songs in my Library,
 * and those that didn't come in during the last days. */
export interface CollectionFilters {
  notInLibrary?: boolean
  addedDays?: number
}

/** The spans "Added in the last" offers, in days. */
export const ADDED_DAYS = [7, 30, 90] as const

/** The Collection's filters in a route's query, where they live so that Back,
 * reloading and links keep them. */
export function filtersOf(query: Record<string, unknown>): CollectionFilters {
  const days = Number(query.added)
  return {
    ...(query['not-in-library'] === '1' ? { notInLibrary: true } : {}),
    ...((ADDED_DAYS as readonly number[]).includes(days) ? { addedDays: days } : {}),
  }
}

/** The query that holds these filters. */
export function filterQuery(filters: CollectionFilters): Record<string, string> {
  return {
    ...(filters.notInLibrary ? { 'not-in-library': '1' } : {}),
    ...(filters.addedDays ? { added: String(filters.addedDays) } : {}),
  }
}

/** Whether two lists are filtered the same way. */
export function sameFilters(a: CollectionFilters, b: CollectionFilters): boolean {
  return !!a.notInLibrary === !!b.notInLibrary && (a.addedDays ?? 0) === (b.addedDays ?? 0)
}

/** What a filtered list with nothing in it says, or null if it isn't
 * filtered. */
export function nothingFiltered(filters: CollectionFilters, search: string): string | null {
  const matching = search ? `matching “${search}” ` : ''
  const added =
    filters.addedDays && `came into the Collection in the last ${filters.addedDays} days`
  if (added && filters.notInLibrary) return `Everything ${matching}that ${added} is in your Library`
  if (added) return `Nothing ${matching}${added}`
  if (filters.notInLibrary)
    return `Everything ${matching || 'in the Collection '}is in your Library`
  return null
}

/**
 * Artists of My Library or the Collection, loaded a page at a time,
 * optionally only one (`filter`).
 */
function defineGroupStore<Row>(name: string, path: string, field: 'albums' | 'artists') {
  return defineStore(name, () => {
    const filter = ref<SongFilter>({})
    const rows = ref([]) as Ref<Row[]>
    const total = ref(0)
    const loaded = ref(false)
    const loading = ref(false)
    const error = ref<string | null>(null)
    let generation = 0
    // How far the list is loaded, or being loaded.
    let extent = 0

    const hasMore = computed(() => rows.value.length < total.value)

    async function fetchFrom(from: number): Promise<void> {
      const mine = generation
      loading.value = true
      try {
        const { rows: fetched, page } = await fetchRows(
          `${path}/${field}`,
          filterParams(filter.value),
          (answer: { total: number } & Record<typeof field, Row[]>) => answer[field],
          from,
          extent,
        )
        if (mine !== generation) return
        rows.value = from === 0 ? fetched : [...rows.value, ...fetched]
        total.value = page.total
        loaded.value = true
        error.value = null
      } catch {
        if (mine === generation) error.value = `Couldn't load the ${field}.`
      } finally {
        if (mine === generation) loading.value = false
      }
    }

    /** Load the first page again, optionally of another filter. */
    function load(only: SongFilter = filter.value): Promise<void> {
      if (JSON.stringify(only) !== JSON.stringify(filter.value)) {
        reset()
        filter.value = only
      }
      generation++
      extent = PAGE_SIZE
      return fetchFrom(0)
    }

    /** Load a list in use again, as much of it as there was. */
    function reload(): Promise<void> {
      if (!loaded.value && !loading.value) return Promise.resolve()
      generation++
      return fetchFrom(0)
    }

    function loadMore(): Promise<void> {
      if (loading.value || !hasMore.value) return Promise.resolve()
      extent = rows.value.length + PAGE_SIZE
      return fetchFrom(rows.value.length)
    }

    function reset(): void {
      generation++
      filter.value = {}
      rows.value = []
      total.value = 0
      loaded.value = loading.value = false
      error.value = null
    }

    return { filter, rows, total, loaded, loading, error, hasMore, load, reload, loadMore, reset }
  })
}

export const useLibraryArtistsStore = defineGroupStore<ArtistRow>(
  'library-artists',
  '/library',
  'artists',
)
export const useCollectionArtistsStore = defineGroupStore<ArtistRow>(
  'collection-artists',
  '/collection',
  'artists',
)

export function useBrowseStores() {
  return [useLibraryArtistsStore(), useCollectionArtistsStore()]
}
