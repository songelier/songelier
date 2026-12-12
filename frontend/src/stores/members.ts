// The family's Members, for the Admin's Members page.
import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api, ApiError } from '@/api'
import type { MemberColor } from '@/member'
import { UNREACHABLE } from './trackList'

export interface MemberRow {
  id: number
  username: string
  admin: boolean
  email: string | null
  email_confirmed: boolean
  color: MemberColor
  created_at: string
  last_seen_at: string | null
  /** Songs in their Library. */
  songs: number
  playlists: number
  /** Songs they brought into the Collection, which stay when they're removed. */
  imported: number
  /** Songs waiting in their Inbox, which go when they're removed. */
  inbox: number
  /** API keys their phone apps log in with. */
  api_keys: number
  /** Added, but they haven't chosen a password yet. */
  invited: boolean
  /** They have a password: not while invited, or logged out by a reset. */
  can_log_in: boolean
  /** When their invite or reset link stops working, if they have one. */
  link_expires_at: string | null
}

/** A link for choosing a password, the only time it can be shown. */
export interface NewLink {
  member: MemberRow
  /** On this instance: "/set-password#...". Null when it was mailed. */
  link: string | null
  expires_at: string
  mailed_to: string | null
  /** Why it couldn't be mailed, when it should have been. */
  mail_problem: string | null
}

/** The server's reason, or that it can't be reached. */
function reason(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.status >= 500 ? fallback : error.message
  return UNREACHABLE
}

export const useMembersStore = defineStore('members', () => {
  const members = ref<MemberRow[]>([])
  const loaded = ref(false)
  const error = ref<string | null>(null)

  function show(row: MemberRow): void {
    members.value = [...members.value.filter((m) => m.id !== row.id), row].sort((a, b) =>
      a.username.localeCompare(b.username, undefined, { sensitivity: 'base' }),
    )
  }

  async function load(): Promise<void> {
    try {
      members.value = (await api<{ members: MemberRow[] }>('/members')).members
      loaded.value = true
      error.value = null
    } catch (e) {
      error.value = reason(e, "Couldn't load the Members.")
    }
  }

  async function forLink(path: string, body: unknown, fallback: string) {
    try {
      const made = await api<NewLink>(path, { method: 'POST', body })
      show(made.member)
      return made
    } catch (e) {
      return { error: reason(e, fallback) }
    }
  }

  /** Add a Member, and mail them their invite link or get it to send them. */
  function add(
    username: string,
    email: string,
    admin: boolean,
    send: boolean,
  ): Promise<NewLink | { error: string }> {
    return forLink('/members', { username, email, admin, send }, "Couldn't add the Member.")
  }

  /** A new invite or reset link, in place of any they had. Nothing else
   * changes until it is used, unless they are logged out everywhere now. */
  function makeLink(
    id: number,
    logOut: boolean,
    send: boolean,
  ): Promise<NewLink | { error: string }> {
    return forLink(`/members/${id}/link`, { log_out: logOut, send }, "Couldn't make a link.")
  }

  /** The other changes return null when done, or why they couldn't be. */
  async function change(
    id: number,
    changes: { admin: boolean } | { email: string },
  ): Promise<string | null> {
    try {
      show(await api<MemberRow>(`/members/${id}`, { method: 'PATCH', body: changes }))
      return null
    } catch (e) {
      return reason(e, "Couldn't change that.")
    }
  }

  /** Revoke all of a Member's API keys, for a lost phone. */
  async function revokeApiKeys(id: number): Promise<string | null> {
    try {
      show(await api<MemberRow>(`/members/${id}/revoke-api-keys`, { method: 'POST' }))
      return null
    } catch (e) {
      return reason(e, "Couldn't revoke the API keys.")
    }
  }

  /** A Member's views back to the defaults. */
  async function resetViews(id: number): Promise<string | null> {
    try {
      await api(`/members/${id}/reset-views`, { method: 'POST' })
      return null
    } catch (e) {
      return reason(e, "Couldn't reset the views.")
    }
  }

  async function remove(id: number): Promise<string | null> {
    try {
      await api(`/members/${id}`, { method: 'DELETE' })
    } catch (e) {
      return reason(e, "Couldn't remove the Member.")
    }
    members.value = members.value.filter((m) => m.id !== id)
    return null
  }

  function reset(): void {
    members.value = []
    loaded.value = false
    error.value = null
  }

  return {
    members,
    loaded,
    error,
    load,
    add,
    makeLink,
    change,
    revokeApiKeys,
    resetViews,
    remove,
    reset,
  }
})
