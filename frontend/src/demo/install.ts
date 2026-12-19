// What the demo changes when the app starts.
import { Info } from '@lucide/vue'
import type { Router } from 'vue-router'

import { added } from '@/additions'
import CreditsDialog from './CreditsDialog.vue'
import { showCredits } from './credits'
import DemoImportView from './ImportView.vue'
import WelcomeView from './WelcomeView.vue'

/** The mark of the demo's build. CI checks that no other build holds it. */
export const DEMO_BUILD = 'songelier-demo-build'

export function installDemo(router: Router): void {
  document.documentElement.dataset.build = DEMO_BUILD
  // The welcome page takes the login page's place, under its name, so whatever
  // sends a visitor to log in (the router, a session that ended, logging out)
  // brings them there.
  router.addRoute({
    path: '/login',
    name: 'login',
    component: WelcomeView,
    meta: { bare: true, public: true },
  })
  // Nobody adds music: the Import page explains it instead (ImportExplained).
  router.addRoute({ path: '/import', name: 'import', component: DemoImportView })
  // The credits the music's licences ask for: once by themselves, and a link.
  added.links.push({ label: 'Music credits', icon: Info, action: showCredits })
  added.layers.push(CreditsDialog)
}
