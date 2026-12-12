import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { type MemberRow, useMembersStore } from '../members'
import { apiError, stubServer } from './fakeServer'

function row(id: number, username: string, admin = false): MemberRow {
  return {
    id,
    username,
    admin,
    color: 'cobalt',
    created_at: '2026-12-01T10:00:00',
    last_seen_at: null,
    songs: 0,
    playlists: 0,
    imported: 0,
    inbox: 0,
    api_keys: 0,
  }
}

describe('members store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('adds a Member into the list by name', async () => {
    stubServer((method, _url, body) =>
      method === 'GET'
        ? Response.json({ members: [row(1, 'mette', true), row(2, 'michael', true)] })
        : Response.json(row(3, (body as { username: string }).username), { status: 201 }),
    )
    const members = useMembersStore()
    await members.load()

    expect(await members.add('Anna', 'first-password', false)).toBeNull()

    expect(members.members.map((m) => m.username)).toEqual(['Anna', 'mette', 'michael'])
  })

  it("passes on the server's reason when a change is refused", async () => {
    stubServer(() => apiError(400, 'There must always be at least one Admin.'))
    const members = useMembersStore()

    expect(await members.setAdmin(1, false)).toBe('There must always be at least one Admin.')
  })

  it('takes a removed Member off the list', async () => {
    stubServer((method) =>
      method === 'GET'
        ? Response.json({ members: [row(1, 'anna'), row(2, 'michael', true)] })
        : new Response(null, { status: 204 }),
    )
    const members = useMembersStore()
    await members.load()

    expect(await members.remove(1)).toBeNull()

    expect(members.members.map((m) => m.username)).toEqual(['michael'])
  })

  it("resets a Member's views", async () => {
    const server = stubServer(() => new Response(null, { status: 204 }))

    expect(await useMembersStore().resetViews(7)).toBeNull()
    expect(server.mock.lastCall![0]).toBe('/api/members/7/reset-views')
    expect(server.mock.lastCall![1]!.method).toBe('POST')
  })

  it("revokes a Member's API keys and shows them gone", async () => {
    const server = stubServer((method) =>
      method === 'GET'
        ? Response.json({ members: [{ ...row(1, 'mette'), api_keys: 2 }] })
        : Response.json(row(1, 'mette')),
    )
    const members = useMembersStore()
    await members.load()

    expect(await members.revokeApiKeys(1)).toBeNull()

    expect(server.mock.lastCall![0]).toBe('/api/members/1/revoke-api-keys')
    expect(server.mock.lastCall![1]!.method).toBe('POST')
    expect(members.members[0]!.api_keys).toBe(0)
  })

  it("shows a Member's API keys gone after a password reset", async () => {
    stubServer((method) =>
      method === 'GET'
        ? Response.json({ members: [{ ...row(1, 'mette'), api_keys: 2 }] })
        : new Response(null, { status: 204 }),
    )
    const members = useMembersStore()
    await members.load()

    expect(await members.resetPassword(1, 'a brand new password')).toBeNull()

    expect(members.members[0]!.api_keys).toBe(0)
  })
})
