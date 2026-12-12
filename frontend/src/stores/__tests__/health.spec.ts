import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { useHealthStore } from '../health'

function stubFetch(impl: () => Promise<Response>) {
  vi.stubGlobal('fetch', vi.fn(impl))
}

describe('health store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('starts unknown', () => {
    expect(useHealthStore().status).toBe('unknown')
  })

  it('is ok when the API answers ok', async () => {
    stubFetch(async () => Response.json({ status: 'ok' }))
    const store = useHealthStore()

    await store.check()

    expect(store.status).toBe('ok')
    expect(fetch).toHaveBeenCalledWith('/api/health')
  })

  it('is unreachable when the API errors', async () => {
    stubFetch(async () => new Response('nope', { status: 502 }))
    const store = useHealthStore()

    await store.check()

    expect(store.status).toBe('unreachable')
  })

  it('is unreachable when the network fails', async () => {
    stubFetch(async () => {
      throw new TypeError('Failed to fetch')
    })
    const store = useHealthStore()

    await store.check()

    expect(store.status).toBe('unreachable')
  })
})
