import { describe, expect, it } from 'vitest'

import { DEMO } from '@/demo'
import { DEMO_BUILD, installDemo } from '@/demo/install'

// These run in both builds: `npm test`, and in demo mode with `npm run test:demo`.
describe('the demo build', () => {
  it('is on only in demo mode', () => {
    expect(DEMO).toBe(import.meta.env.MODE === 'demo')
  })

  it('marks the page as the demo', () => {
    installDemo()
    expect(document.documentElement.dataset.build).toBe(DEMO_BUILD)
  })
})
