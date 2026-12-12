import { ref } from 'vue'
import { defineStore } from 'pinia'

import { api, ApiError } from '@/api'
import { MIN_PASSWORD_LENGTH, type Member } from '@/member'

const UNREACHABLE = "Can't reach the server. Check that it's running, then try again."

const TOO_SHORT = `Passwords need at least ${MIN_PASSWORD_LENGTH} characters.`

/** Whose invite or reset link was opened. */
export interface OpenedLink {
  username: string
  invited: boolean
}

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

  /** Ask for a reset link by email. Null only says that it was asked for. */
  async function requestLink(username: string): Promise<string | null> {
    try {
      await api('/password-links/request', { method: 'POST', body: { username } })
      return null
    } catch (error) {
      return error instanceof ApiError ? error.message : UNREACHABLE
    }
  }

  /** Whose invite or reset link this is. It can still be used after this. */
  async function openLink(token: string): Promise<OpenedLink | { error: string }> {
    try {
      return await api<OpenedLink>('/password-links/open', { method: 'POST', body: { token } })
    } catch (error) {
      return { error: error instanceof ApiError ? error.message : UNREACHABLE }
    }
  }

  /** Choose a password with a link and log in, or say why not, and whether
   * the link is to blame. */
  async function useLink(
    token: string,
    password: string,
  ): Promise<{ error: string; linkGone: boolean } | null> {
    if (password.length < MIN_PASSWORD_LENGTH) {
      return { error: TOO_SHORT, linkGone: false }
    }
    try {
      member.value = await api<Member>('/password-links/use', {
        method: 'POST',
        body: { token, password },
      })
      return null
    } catch (error) {
      if (!(error instanceof ApiError)) return { error: UNREACHABLE, linkGone: false }
      return { error: error.message, linkGone: error.status === 404 }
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

  /** Change the Member's email address, or remove it when empty. */
  async function changeEmail(current: string, email: string): Promise<string | null> {
    try {
      member.value = await api<Member>('/me/email', {
        method: 'PUT',
        body: { current_password: current, email },
      })
      return null
    } catch (error) {
      return error instanceof ApiError ? error.message : UNREACHABLE
    }
  }

  /** Mail a link to confirm the Member's address with. */
  async function sendConfirmation(): Promise<string | null> {
    try {
      await api('/me/email/send-confirmation', { method: 'POST' })
      return null
    } catch (error) {
      return error instanceof ApiError ? error.message : UNREACHABLE
    }
  }

  async function confirmEmail(token: string): Promise<string | null> {
    try {
      member.value = await api<Member>('/me/email/confirm', { method: 'POST', body: { token } })
      return null
    } catch (error) {
      return error instanceof ApiError ? error.message : UNREACHABLE
    }
  }

  return {
    member,
    checked,
    load,
    login,
    requestLink,
    openLink,
    useLink,
    logout,
    updateSettings,
    changePassword,
    changeEmail,
    sendConfirmation,
    confirmEmail,
  }
})
