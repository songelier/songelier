// Where My Library and the Collection lead, in the sidebar and a phone's tabs.
//
// Switching between them keeps the view and the search: Albums stay Albums,
// and a search of my Library becomes a search of the Collection. Both are
// remembered while another page is open, such as a Playlist or Settings.
// The view is also saved with the Member's preferences; the
// search only lasts the visit.
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { type BrowseView, browseRoute, type Scope, searchOf } from '@/stores/browse'
import { usePreferencesStore } from '@/stores/preferences'

const SCOPES: { scope: Scope; name: string; hint: string }[] = [
  { scope: 'library', name: 'My Library', hint: 'Music you picked' },
  { scope: 'collection', name: 'Collection', hint: "Everyone's music" },
]

export function useScopeLinks() {
  const route = useRoute()
  const preferences = usePreferencesStore()
  // Until a list has been open it's the saved view, read only when it's needed:
  // the sidebar is there before the server has said who is logged in.
  const last = ref<{ view: BrowseView; search: string }>()
  watch(
    () => route.fullPath,
    () => {
      if (!route.meta.view) return
      last.value = { view: route.meta.view, search: searchOf(route.query) }
      preferences.setView(route.meta.view)
    },
    { immediate: true },
  )
  return computed(() =>
    SCOPES.map((s) => ({
      ...s,
      to: browseRoute(s.scope, last.value?.view ?? preferences.view, last.value?.search ?? ''),
      active: route.meta.scope === s.scope,
    })),
  )
}
