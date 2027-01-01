import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import TrackListPage from '@/components/TrackListPage.vue'
import { type BrowseView, browseRoute, type Scope } from '@/stores/browse'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'
import AlbumView from '@/views/AlbumView.vue'
import ArtistsView from '@/views/ArtistsView.vue'
import ArtistView from '@/views/ArtistView.vue'
import DiscoverAlbumView from '@/views/DiscoverAlbumView.vue'
import DiscoverView from '@/views/DiscoverView.vue'
import ForgotPasswordView from '@/views/ForgotPasswordView.vue'
import ImportView from '@/views/ImportView.vue'
import LoginView from '@/views/LoginView.vue'
import MembersView from '@/views/MembersView.vue'
import MigrateView from '@/views/MigrateView.vue'
import PlaylistsView from '@/views/PlaylistsView.vue'
import PlaylistView from '@/views/PlaylistView.vue'
import SetPasswordView from '@/views/SetPasswordView.vue'
import SettingsView from '@/views/SettingsView.vue'

declare module 'vue-router' {
  interface RouteMeta {
    /** Render without the app shell. */
    bare?: boolean
    /** Reachable without logging in. */
    public?: boolean
    /** Only for Admins; others are sent to My Library. */
    admin?: boolean
    /** Browsing My Library or the Collection, and how. */
    scope?: Scope
    view?: BrowseView
  }
}

/** Songs, Albums and artists of My Library (at /) or the Collection. */
function browsing(scope: Scope, prefix: string): RouteRecordRaw[] {
  const meta = (view: BrowseView) => ({ scope, view })
  return [
    {
      path: prefix || '/',
      name: scope,
      component: TrackListPage,
      props: { scope },
      meta: meta('songs'),
    },
    {
      path: `${prefix}/albums`,
      name: `${scope}-albums`,
      component: TrackListPage,
      props: { scope, layout: 'albums' },
      meta: meta('albums'),
    },
    {
      path: `${prefix}/albums/:album`,
      name: `${scope}-album`,
      component: AlbumView,
      props: (route) => ({ scope, albumKey: route.params.album }),
      meta: meta('albums'),
    },
    {
      path: `${prefix}/artists`,
      name: `${scope}-artists`,
      component: ArtistsView,
      props: { scope },
      meta: meta('artists'),
    },
    {
      path: `${prefix}/artists/:artist`,
      name: `${scope}-artist`,
      component: ArtistView,
      props: (route) => ({ scope, artistKey: route.params.artist }),
      meta: meta('artists'),
    },
  ]
}

const routes: RouteRecordRaw[] = [
  ...browsing('library', ''),
  ...browsing('collection', '/collection'),
  { path: '/playlists', name: 'playlists', component: PlaylistsView },
  {
    path: '/playlists/:id(\\d+)',
    name: 'playlist',
    component: PlaylistView,
    props: (route) => ({
      id: Number(route.params.id),
      rename: 'rename' in route.query,
      confirmDelete: 'delete' in route.query,
    }),
  },
  { path: '/import', name: 'import', component: ImportView },
  { path: '/discover', name: 'discover', component: DiscoverView },
  {
    path: '/discover/:source/:album',
    name: 'discover-album',
    component: DiscoverAlbumView,
    props: (route) => ({ source: route.params.source, albumId: route.params.album }),
  },
  { path: '/settings', name: 'settings', component: SettingsView },
  { path: '/members', name: 'members', component: MembersView, meta: { admin: true } },
  { path: '/migrate', name: 'migrate', component: MigrateView, meta: { admin: true } },
  { path: '/login', name: 'login', component: LoginView, meta: { bare: true, public: true } },
  // Where invite and reset links lead (people/password_links.py in the backend).
  {
    path: '/set-password',
    name: 'set-password',
    component: SetPasswordView,
    meta: { bare: true, public: true },
  },
  {
    path: '/forgot-password',
    name: 'forgot-password',
    component: ForgotPasswordView,
    meta: { bare: true, public: true },
  },
]

// The style pages exist only in dev builds; production builds drop them.
if (import.meta.env.DEV) {
  routes.push({
    path: '/style',
    name: 'style',
    component: () => import('@/styleguide/StyleView.vue'),
    meta: { bare: true, public: true },
  })
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

// Logged-out visitors go to the login page, and come back afterwards.
// Opening the app, or logging in, onto My Library or the Collection shows
// the view the Member last chose (Songs, Albums or Artists).
let opening = true

router.beforeEach(async (to, from) => {
  const session = useSessionStore()
  if (!session.checked) await session.load()
  const arriving = opening || from.name === 'login' || from.name === 'set-password'
  opening = false
  if (
    arriving &&
    session.member &&
    (to.name === 'library' || to.name === 'collection') &&
    !Object.keys(to.query).length
  ) {
    const view = usePreferencesStore().view
    if (view !== 'songs') return browseRoute(to.name, view)
  }
  if (to.name === 'login' && session.member) return { name: 'library' }
  if (to.meta.admin && session.member && !session.member.admin) return { name: 'library' }
  if (to.meta.public || session.member) return true
  return { name: 'login', query: to.fullPath === '/' ? {} : { redirect: to.fullPath } }
})

export default router
