import { vi } from 'vitest'

export type Handler = (method: string, url: string, body: unknown) => Response | Promise<Response>

/** Stand in for the server: the handler answers each request. */
export function stubServer(handler: Handler) {
  const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(
    async (url, init) => {
      const raw = init?.body
      const body = typeof raw === 'string' ? JSON.parse(raw) : raw
      return handler(init?.method ?? 'GET', url, body)
    },
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export function apiError(status: number, detail: string): Response {
  return Response.json({ detail }, { status })
}
