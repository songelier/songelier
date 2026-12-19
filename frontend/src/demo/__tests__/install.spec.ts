import { describe, expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { DEMO } from '@/demo'
import { DEMO_BUILD, installDemo } from '@/demo/install'
import WelcomeView from '@/demo/WelcomeView.vue'

// These run in both builds: `npm test`, and in demo mode with `npm run test:demo`.
describe('the demo build', () => {
  it('is on only in demo mode', () => {
    expect(DEMO).toBe(import.meta.env.MODE === 'demo')
  })

  it('marks the page, and welcomes visitors where they would log in', () => {
    const LoginView = { template: '<form />' }
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', name: 'library', component: { template: '<div />' } },
        { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
      ],
    })

    installDemo(router)

    expect(document.documentElement.dataset.build).toBe(DEMO_BUILD)
    const login = router.resolve({ name: 'login' })
    expect(login.path).toBe('/login')
    expect(login.matched[0]!.components!.default).toBe(WelcomeView)
    expect(login.meta).toMatchObject({ bare: true, public: true })
  })
})
