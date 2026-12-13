// Asking the server again when it is away for a moment, as a Migration takes
// hours.
import { ApiError } from '@/api'

const RETRY_AFTER_MS = [1000, 5000, 15000, 30000]

/** Whether it is the connection, or the server restarting, rather than the
 * server having trouble with this very request. */
function isAway(error: unknown): boolean {
  return error instanceof ApiError ? [502, 503, 504].includes(error.status) : true
}

function refuses(error: unknown): boolean {
  return error instanceof ApiError && (error.status < 500 || error.status === 507)
}

function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, ms)
    signal.addEventListener('abort', () => (clearTimeout(timer), resolve()), { once: true })
  })
}

/** Do some work with the server, again if it fails. With `onAway` it goes on
 * trying for as long as the server is away, and tells whether it is. */
export async function persistently<T>(
  work: () => Promise<T>,
  signal: AbortSignal,
  onAway?: (away: boolean) => void,
): Promise<T> {
  for (let failures = 0; ; failures++) {
    try {
      const answer = await work()
      if (failures) onAway?.(false)
      return answer
    } catch (error) {
      const patient = onAway && isAway(error)
      if (refuses(error) || (failures >= RETRY_AFTER_MS.length && !patient)) throw error
      if (patient) onAway(true)
      await pause(RETRY_AFTER_MS[Math.min(failures, RETRY_AFTER_MS.length - 1)]!, signal)
      signal.throwIfAborted()
    }
  }
}
