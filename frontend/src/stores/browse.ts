import { computed, ref, type Ref } from 'vue'
import { defineStore } from 'pinia'

import { api } from '@/api'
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

/** The route of a view of My Library or the Collection, with a search. */
export function browseRoute(scope: Scope, view: BrowseView, search = '') {
  return {
    name: view === 'songs' ? scope : `${scope}-${view}`,
    query: search ? { q: search } : {},
  }
}

/** The search in a route's query, or ''. */
export function searchOf(query: Record<string, unknown>): string {
  return typeof query.q === 'string' ? query.q : ''
}

const PAGE_SIZE = 200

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

    const hasMore = computed(() => rows.value.length < total.value)

    async function fetchPage(offset: number): Promise<void> {
      const mine = generation
      const params = filterParams(filter.value)
      params.set('offset', String(offset))
      params.set('limit', String(PAGE_SIZE))
      loading.value = true
      try {
        const page = await api<{ total: number } & Record<typeof field, Row[]>>(
          `${path}/${field}?${params}`,
        )
        if (mine !== generation) return
        rows.value = offset === 0 ? page[field] : [...rows.value, ...page[field]]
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
      return fetchPage(0)
    }

    function loadMore(): Promise<void> {
      if (loading.value || !hasMore.value) return Promise.resolve()
      return fetchPage(rows.value.length)
    }

    function reset(): void {
      generation++
      filter.value = {}
      rows.value = []
      total.value = 0
      loaded.value = loading.value = false
      error.value = null
    }

    return { filter, rows, total, loaded, loading, error, hasMore, load, loadMore, reset }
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
