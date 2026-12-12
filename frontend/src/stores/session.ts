import { ref } from 'vue'
import { defineStore } from 'pinia'

import { api, ApiError } from '@/api'
import { type CodeSent, hasPassed, MIN_PASSWORD_LENGTH, type Member } from '@/member'

const UNREACHABLE = "Can't reach the server. Check that it's running, then try again."

const TOO_SHORT = `Passwords need at least ${MIN_PASSWORD_LENGTH} characters.`

/** Whose invite or reset link was opened. */
export interface OpenedLink {
  username: string
  invited: boolean
}

// Kept for this tab, as a phone may reload the page when someone comes back
// from their mail. Without the code it opens nothing.
const CODE_KEY = 'login-code'

function rememberedCode(): CodeSent | null {
  const sent: CodeSent | null = JSON.parse(sessionStorage.getItem(CODE_KEY) ?? 'null')
  return sent && !hasPassed(sent.expires_at) ? sent : null
}

/**
 * Who is logged in. Actions that can fail in a way the Member should see
 * return an error message, or null when they succeed.
 */
export const useSessionStore = defineStore('session', () => {
  const member = ref<Member | null>(null)
  /** Whether the server has been asked who is logged in yet. */
  const checked = ref(false)
  /** Logging in waits for the code just mailed. */
  const loginCode = ref(rememberedCode())

  function waitForCode(sent: CodeSent | null): void {
    loginCode.value = sent
    if (sent) sessionStorage.setItem(CODE_KEY, JSON.stringify(sent))
    else sessionStorage.removeItem(CODE_KEY)
  }

  async function load(): Promise<void> {
    try {
      member.value = await api<Member>('/me')
    } catch {
      member.value = null
    } finally {
      checked.value = true
    }
  }

  /** Log in, or wait for the code that was mailed: `loginCode` tells. */
  async function login(username: string, password: string): Promise<string | null> {
    try {
      const answer = await api<Member | CodeSent>('/session', {
        method: 'POST',
        body: { username, password },
      })
      if ('token' in answer) waitForCode(answer)
      else member.value = answer
      return null
    } catch (error) {
      return error instanceof ApiError ? error.message : UNREACHABLE
    }
  }

  /** Finish logging in with the code. Once it can't work any more, the Member
   * has to start again. */
  async function enterLoginCode(code: string): Promise<string | null> {
    try {
      member.value = await api<Member>('/session/code', {
        method: 'POST',
        body: { token: loginCode.value?.token ?? '', code },
      })
      waitForCode(null)
      return null
    } catch (error) {
      if (!(error instanceof ApiError)) return UNREACHABLE
      if (error.status !== 404) return error.message
      waitForCode(null)
      return 'That code no longer works. Log in again to get a new one.'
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

  /** Save the Member's email address. With a mail server it waits for the
   * code mailed there, and null means that nothing more is needed. */
  async function changeEmail(
    current: string,
    email: string,
  ): Promise<CodeSent | { error: string } | null> {
    try {
      const answer = await api<Member | CodeSent>('/me/email', {
        method: 'PUT',
        body: { current_password: current, email },
      })
      if ('token' in answer) return answer
      member.value = answer
      return null
    } catch (error) {
      return { error: error instanceof ApiError ? error.message : UNREACHABLE }
    }
  }

  /** Confirm the address with the code mailed to it, or say why not, and
   * whether the code can't work any more. */
  async function confirmEmail(
    token: string,
    code: string,
  ): Promise<{ error: string; codeGone: boolean } | null> {
    try {
      member.value = await api<Member>('/me/email/confirm', {
        method: 'POST',
        body: { token, code },
      })
      return null
    } catch (error) {
      if (!(error instanceof ApiError)) return { error: UNREACHABLE, codeGone: false }
      return { error: error.message, codeGone: error.status === 404 }
    }
  }

  return {
    member,
    checked,
    loginCode,
    load,
    login,
    enterLoginCode,
    forgetLoginCode: () => waitForCode(null),
    requestLink,
    openLink,
    useLink,
    logout,
    updateSettings,
    changePassword,
    changeEmail,
    confirmEmail,
  }
})
