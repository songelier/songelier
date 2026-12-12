// Where the Member is logged in (Settings, under Where you're logged in).
import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api, ApiError } from '@/api'
import { UNREACHABLE } from './trackList'

export interface Login {
  id: string
  /** Such as "Safari on iPhone". */
  device: string
  last_used_at: string
  /** This very browser. */
  here: boolean
}

export const useLoginsStore = defineStore('logins', () => {
  const logins = ref<Login[]>([])
  const error = ref<string | null>(null)

  /** Do the work, and then show how it is now, whether it worked or not. */
  async function run(problem: string, work?: () => Promise<unknown>): Promise<boolean> {
    error.value = null
    for (const step of [work, refresh]) {
      try {
        await step?.()
      } catch (e) {
        error.value ??= e instanceof ApiError ? problem : UNREACHABLE
      }
    }
    return error.value === null
  }

  async function refresh(): Promise<void> {
    logins.value = await api<Login[]>('/me/logins')
  }

  const load = () => run("Couldn't load where you're logged in.")

  const logOut = (id: string) =>
    run("Couldn't log that device out.", async () => {
      try {
        await api(`/me/logins/${id}`, { method: 'DELETE' })
      } catch (e) {
        // Logged out already, which is what was asked for.
        if (!(e instanceof ApiError && e.status === 404)) throw e
      }
    })

  const logOutOthers = () =>
    run("Couldn't log the others out.", () => api('/me/logins/log-out-others', { method: 'POST' }))

  return { logins, error, load, logOut, logOutOthers }
})
