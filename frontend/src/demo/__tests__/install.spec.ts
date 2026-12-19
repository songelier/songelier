import { describe, expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { added } from '@/additions'
import { DEMO } from '@/demo'
import CreditsDialog from '@/demo/CreditsDialog.vue'
import { DEMO_BUILD, installDemo } from '@/demo/install'
import DemoImportView from '@/demo/ImportView.vue'
import DemoSettingsView from '@/demo/SettingsView.vue'
import WelcomeView from '@/demo/WelcomeView.vue'

// These run in both builds: `npm test`, and in demo mode with `npm run test:demo`.
describe('the demo build', () => {
  it('is on only in demo mode', () => {
    expect(DEMO).toBe(import.meta.env.MODE === 'demo')
  })

  it('marks the page and puts in its own pages and credits', () => {
    const LoginView = { template: '<form />' }
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', name: 'library', component: { template: '<div />' } },
        { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
        { path: '/import', name: 'import', component: { template: '<div />' } },
        { path: '/settings', name: 'settings', component: { template: '<div />' } },
      ],
    })

    installDemo(router)

    expect(document.documentElement.dataset.build).toBe(DEMO_BUILD)
    const login = router.resolve({ name: 'login' })
    expect(login.path).toBe('/login')
    expect(login.matched[0]!.components!.default).toBe(WelcomeView)
    expect(login.meta).toMatchObject({ bare: true, public: true })
    expect(router.resolve({ name: 'import' }).matched[0]!.components!.default).toBe(DemoImportView)
    expect(router.resolve({ name: 'settings' }).matched[0]!.components!.default).toBe(
      DemoSettingsView,
    )
    expect(added.links.map((l) => l.label)).toEqual(['Music credits'])
    expect(added.layers).toEqual([CreditsDialog])
  })
})
