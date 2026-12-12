// Calls to the JSON API under /api. Failed calls throw ApiError; a network
// failure throws the browser's TypeError.

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** Seconds to wait before trying again (rate-limited requests). */
    readonly retryAfter: number | null = null,
  ) {
    super(message)
  }
}

/**
 * Why the server turned an upload away, when the Member can do something about
 * it: the wrong kind of file, too much at once or a full disk. Null otherwise.
 */
export function uploadRefusal(error: unknown): string | null {
  return error instanceof ApiError && [400, 413, 507].includes(error.status) ? error.message : null
}

let onUnauthorized: () => void = () => {}

/** Called when the server says the session is gone (expired or logged out). */
export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler
}

export async function api<T = void>(
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const { body } = options
  const response = await fetch(`/api${path}`, {
    method: options.method ?? 'GET',
    // FormData (file uploads) sets its own multipart Content-Type.
    ...(body instanceof FormData
      ? { body }
      : body !== undefined && {
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }),
  })
  if (response.ok) {
    return (response.status === 204 ? undefined : await response.json()) as T
  }
  const answer = await response.json().catch(() => null)
  const detail =
    response.status === 413
      ? 'That is too much to send at once. Try fewer or smaller files.'
      : typeof answer?.detail === 'string'
        ? answer.detail
        : response.statusText
  const retryAfter = Number(response.headers.get('Retry-After')) || null
  // A failed login is not a lost session.
  if (response.status === 401 && path !== '/session') onUnauthorized()
  throw new ApiError(response.status, detail, retryAfter)
}
