import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { type ApiKey, useApiKeysStore } from '../apiKeys'
import { apiError, stubServer } from './fakeServer'

function key(id: number, name: string): ApiKey {
  return { id, name, created_at: '2026-12-12T10:00:00', last_used_at: null, works: true }
}

describe('API keys store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('puts a new key first and hands back the key itself once', async () => {
    stubServer((method) =>
      method === 'GET'
        ? Response.json([key(1, 'iPad')])
        : Response.json({ ...key(2, 'iPhone'), key: 'SECRET' }, { status: 201 }),
    )
    const keys = useApiKeysStore()
    await keys.load()

    expect(await keys.create('iPhone')).toEqual({ key: 'SECRET' })

    expect(keys.keys.map((k) => k.name)).toEqual(['iPhone', 'iPad'])
    expect(keys.keys[0]).not.toHaveProperty('key')
  })

  it('takes a revoked key off the list', async () => {
    stubServer((method) =>
      method === 'GET' ? Response.json([key(1, 'iPad')]) : new Response(null, { status: 204 }),
    )
    const keys = useApiKeysStore()
    await keys.load()

    expect(await keys.revoke(1)).toBeNull()

    expect(keys.keys).toEqual([])
  })

  it("passes on the server's reason when a key can't be made", async () => {
    stubServer(() => apiError(422, 'Name the key.'))

    expect(await useApiKeysStore().create(' ')).toEqual({ error: 'Name the key.' })
  })
})
