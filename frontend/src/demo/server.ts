// What the demo's own server offers besides the app (issue #51). In the dev loop,
// vite.demo.ts stands in for it.
//
// - POST /demo/login/<username>: logs in as one of the family, through the app's
//   own POST /api/session with a password the browser never sees, and answers
//   with the session cookie. 404 for anyone else.
// - GET /demo/status.json: when the demo was put back last, and when next.
// - GET /demo/credits.json: the music's credits, which CC BY and BY-SA ask for
//   wherever the music is shown. They are kept with the music, in the demo's repo.

export interface DemoStatus {
  /** ISO times. */
  last_reset: string
  next_reset: string
}

/** Log in as one of the family: null when logged in, or why not. */
export async function logInAs(username: string): Promise<string | null> {
  try {
    const response = await fetch(`/demo/login/${encodeURIComponent(username)}`, {
      method: 'POST',
    })
    if (response.ok) return null
  } catch {
    // Unreachable: said below, as any other failure.
  }
  return "Couldn't log in just now. Try again in a moment."
}

/** When the demo resets, or null when the server doesn't say. */
export async function demoStatus(): Promise<DemoStatus | null> {
  try {
    const response = await fetch('/demo/status.json')
    if (!response.ok) return null
    const status = (await response.json()) as DemoStatus
    return status.next_reset && status.last_reset ? status : null
  } catch {
    return null
  }
}

export interface AlbumCredit {
  album: string
  artist: string
  year?: number | null
  licence: { name: string; url: string }
  /** Where the Album comes from. */
  source: string
  /** Credits from inside the Album, such as the cover's artist. */
  also?: { text: string; url?: string }[]
}

/** The credits, or null when they can't be had just now. */
export async function demoCredits(): Promise<AlbumCredit[] | null> {
  try {
    const response = await fetch('/demo/credits.json')
    if (!response.ok) return null
    const credits = (await response.json()) as { albums?: AlbumCredit[] }
    return Array.isArray(credits.albums) ? credits.albums : null
  } catch {
    return null
  }
}
