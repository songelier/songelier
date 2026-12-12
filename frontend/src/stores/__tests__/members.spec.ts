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
    email: null,
    email_confirmed: false,
    invited: false,
    can_log_in: true,
    link_expires_at: null,
  }
}

const EXPIRES = '2099-12-19T14:30:00'

describe('members store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('adds a Member into the list by name, and gives their invite link', async () => {
    stubServer((method, _url, body) =>
      method === 'GET'
        ? Response.json({ members: [row(1, 'mette', true), row(2, 'michael', true)] })
        : Response.json(
            {
              member: row(3, (body as { username: string }).username),
              link: '/set-password#abc',
              expires_at: EXPIRES,
            },
            { status: 201 },
          ),
    )
    const members = useMembersStore()
    await members.load()

    expect(await members.add('Anna', 'anna@example.com', false, false)).toMatchObject({
      link: '/set-password#abc',
    })

    expect(members.members.map((m) => m.username)).toEqual(['Anna', 'mette', 'michael'])
  })

  it("passes on the server's reason when a change is refused", async () => {
    stubServer(() => apiError(400, 'There must always be at least one Admin.'))
    const members = useMembersStore()

    expect(await members.change(1, { admin: false })).toBe(
      'There must always be at least one Admin.',
    )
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

  it('makes a link, and shows what logging them out took with it', async () => {
    const server = stubServer((method) =>
      method === 'GET'
        ? Response.json({ members: [{ ...row(1, 'mette'), api_keys: 2 }] })
        : Response.json({
            member: { ...row(1, 'mette'), can_log_in: false, link_expires_at: EXPIRES },
            link: '/set-password#abc',
            expires_at: EXPIRES,
          }),
    )
    const members = useMembersStore()
    await members.load()

    expect(await members.makeLink(1, true, false)).toMatchObject({ link: '/set-password#abc' })

    expect(server.mock.lastCall![0]).toBe('/api/members/1/link')
    expect(JSON.parse(server.mock.lastCall![1]!.body as string)).toEqual({
      log_out: true,
      send: false,
    })
    expect(members.members[0]).toMatchObject({ api_keys: 0, can_log_in: false })
  })

  it("says why a link couldn't be made", async () => {
    stubServer(() => apiError(404, 'No such Member.'))

    expect(await useMembersStore().makeLink(1, false, false)).toEqual({ error: 'No such Member.' })
  })
})
