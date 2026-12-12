import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { api, setUnauthorizedHandler } from '@/api'
import type { Member } from '@/member'
import { useSessionStore } from '../session'

const michael: Member = {
  username: 'Michael',
  admin: true,
  color: 'cobalt',
  theme: 'system',
  preferences: {},
  email: null,
  email_confirmed: false,
}

type Handler = (method: string, path: string, body: unknown) => Response | Promise<Response>

/** Stand in for the server: the handler answers each request. */
function stubServer(handler: Handler) {
  const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(
    async (url, init) =>
      handler(init?.method ?? 'GET', url, init?.body ? JSON.parse(init.body as string) : undefined),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function error(status: number, detail: string, headers: HeadersInit = {}) {
  return Response.json({ detail }, { status, headers })
}

function networkDown(): never {
  throw new TypeError('Failed to fetch')
}

describe('session store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  describe('load', () => {
    it('knows the logged-in Member', async () => {
      stubServer(() => Response.json(michael))
      const session = useSessionStore()

      await session.load()

      expect(session.member).toEqual(michael)
      expect(session.checked).toBe(true)
    })

    it('is logged out without a session', async () => {
      stubServer(() => error(401, 'Not logged in.'))
      const session = useSessionStore()

      await session.load()

      expect(session.member).toBeNull()
      expect(session.checked).toBe(true)
    })

    it('is logged out when the server is unreachable', async () => {
      stubServer(networkDown)
      const session = useSessionStore()

      await session.load()

      expect(session.member).toBeNull()
      expect(session.checked).toBe(true)
    })
  })

  describe('login', () => {
    it('logs in with username and password', async () => {
      const fetchMock = stubServer(() => Response.json(michael))
      const session = useSessionStore()

      expect(await session.login('michael', 'secret secret')).toBeNull()

      expect(session.member).toEqual(michael)
      expect(fetchMock).toHaveBeenCalledWith('/api/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: 'michael', password: 'secret secret' }),
      })
    })

    it('says when the username or password is wrong', async () => {
      stubServer(() => error(401, 'Wrong username or password.'))
      const session = useSessionStore()

      expect(await session.login('michael', 'nope')).toBe('Wrong username or password.')
      expect(session.member).toBeNull()
    })

    it('says how long to wait when rate-limited', async () => {
      stubServer(() => error(429, 'Too many failed logins.', { 'Retry-After': '540' }))

      expect(await useSessionStore().login('michael', 'nope')).toBe(
        'Too many failed logins. Try again in 9 minutes.',
      )
    })

    it('says when the server is unreachable', async () => {
      stubServer(networkDown)

      expect(await useSessionStore().login('michael', 'secret')).toMatch(/Can't reach the server/)
    })
  })

  describe('logout', () => {
    it('ends the session on the server', async () => {
      const fetchMock = stubServer(() => Response.json(michael))
      const session = useSessionStore()
      await session.login('michael', 'secret secret')
      fetchMock.mockImplementation(async () => new Response(null, { status: 204 }))

      expect(await session.logout()).toBe(true)

      expect(session.member).toBeNull()
      expect(fetchMock).toHaveBeenLastCalledWith('/api/session', { method: 'DELETE' })
    })

    it('stays logged in when the server could not end the session', async () => {
      stubServer(() => Response.json(michael))
      const session = useSessionStore()
      await session.login('michael', 'secret secret')
      stubServer(networkDown)

      expect(await session.logout()).toBe(false)

      expect(session.member).toEqual(michael)
    })
  })

  describe('settings', () => {
    it('shows a change at once and keeps what the server saved', async () => {
      stubServer(() => Response.json(michael))
      const session = useSessionStore()
      await session.load()
      let answer: (response: Response) => void = () => {}
      stubServer(() => new Promise((resolve) => (answer = resolve)))

      const saving = session.updateSettings({ theme: 'dark' })
      expect(session.member?.theme).toBe('dark')
      answer(Response.json({ ...michael, theme: 'dark' }))

      expect(await saving).toBeNull()
      expect(session.member?.theme).toBe('dark')
    })

    it('undoes a change the server did not save', async () => {
      stubServer(() => Response.json(michael))
      const session = useSessionStore()
      await session.load()
      stubServer(() => error(500, 'Internal Server Error'))

      expect(await session.updateSettings({ color: 'plum' })).toBe("Couldn't save your settings.")

      expect(session.member?.color).toBe('cobalt')
    })
  })

  describe('changePassword', () => {
    it('sends the current and the new password', async () => {
      const fetchMock = stubServer(() => new Response(null, { status: 204 }))

      expect(await useSessionStore().changePassword('old secret', 'new secret')).toBeNull()

      expect(fetchMock).toHaveBeenCalledWith('/api/me/password', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_password: 'old secret', new_password: 'new secret' }),
      })
    })

    it('passes on why the server refused', async () => {
      stubServer(() => error(400, 'Current password is wrong.'))

      expect(await useSessionStore().changePassword('wrong', 'new secret')).toBe(
        'Current password is wrong.',
      )
    })

    it('refuses a short new password without asking the server', async () => {
      const fetchMock = stubServer(() => new Response(null, { status: 204 }))

      expect(await useSessionStore().changePassword('old secret', 'short')).toMatch(
        /at least 8 characters/,
      )
      expect(fetchMock).not.toHaveBeenCalled()
    })
  })
})

describe('api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    setUnauthorizedHandler(() => {})
  })

  it('reports a lost session, but not a failed login', async () => {
    const lost = vi.fn<() => void>()
    setUnauthorizedHandler(lost)
    stubServer(() => error(401, 'Not logged in.'))

    await expect(api('/session', { method: 'POST', body: {} })).rejects.toThrow('Not logged in.')
    expect(lost).not.toHaveBeenCalled()

    await expect(api('/me')).rejects.toThrow('Not logged in.')
    expect(lost).toHaveBeenCalledOnce()
  })
})
