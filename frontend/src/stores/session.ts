import { ref } from 'vue'
import { defineStore } from 'pinia'

import { api, ApiError } from '@/api'
import { MIN_PASSWORD_LENGTH, type Member } from '@/member'

const UNREACHABLE = "Can't reach the server. Check that it's running, then try again."

/**
 * Who is logged in. Actions that can fail in a way the Member should see
 * return an error message, or null when they succeed.
 */
export const useSessionStore = defineStore('session', () => {
  const member = ref<Member | null>(null)
  /** Whether the server has been asked who is logged in yet. */
  const checked = ref(false)

  async function load(): Promise<void> {
    try {
      member.value = await api<Member>('/me')
    } catch {
      member.value = null
    } finally {
      checked.value = true
    }
  }

  async function login(username: string, password: string): Promise<string | null> {
    try {
      member.value = await api<Member>('/session', {
        method: 'POST',
        body: { username, password },
      })
      return null
    } catch (error) {
      if (!(error instanceof ApiError)) return UNREACHABLE
      if (error.status === 429) {
        const minutes = Math.max(1, Math.ceil((error.retryAfter ?? 60) / 60))
        return `Too many failed logins. Try again in ${minutes} ${minutes === 1 ? 'minute' : 'minutes'}.`
      }
      return error.status === 401 ? 'Wrong username or password.' : error.message
    }
  }

  /** Log out, ending the session on the server. Returns whether it worked. */
  async function logout(): Promise<boolean> {
    try {
      await api('/session', { method: 'DELETE' })
      member.value = null
      return true
    } catch {
      return false
    }
  }

  /** Change the Member's own settings. Shown at once, undone if saving fails. */
  async function updateSettings(
    changes: Partial<Pick<Member, 'color' | 'theme'>>,
  ): Promise<string | null> {
    const before = member.value
    if (!before) return null
    member.value = { ...before, ...changes }
    try {
      member.value = await api<Member>('/me', { method: 'PATCH', body: changes })
      return null
    } catch (error) {
      if (member.value) member.value = before
      return error instanceof ApiError ? "Couldn't save your settings." : UNREACHABLE
    }
  }

  async function changePassword(current: string, next: string): Promise<string | null> {
    if (next.length < MIN_PASSWORD_LENGTH) {
      return `New passwords need at least ${MIN_PASSWORD_LENGTH} characters.`
    }
    try {
      await api('/me/password', {
        method: 'PUT',
        body: { current_password: current, new_password: next },
      })
      return null
    } catch (error) {
      return error instanceof ApiError ? error.message : UNREACHABLE
    }
  }

  return { member, checked, load, login, logout, updateSettings, changePassword }
})
