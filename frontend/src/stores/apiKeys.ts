// The Member's API keys, for logging in to phone apps over OpenSubsonic
// (Settings, under Phone apps).
import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api, ApiError } from '@/api'
import { UNREACHABLE } from './trackList'

export interface ApiKey {
  id: number
  name: string
  created_at: string
  last_used_at: string | null
  /** Not without the secret key of the server that it was made with. */
  works: boolean
}

/** The server's reason, or that it can't be reached. */
function reason(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.status >= 500 ? fallback : error.message
  return UNREACHABLE
}

export const useApiKeysStore = defineStore('apiKeys', () => {
  const keys = ref<ApiKey[]>([])
  const error = ref<string | null>(null)

  async function load(): Promise<void> {
    try {
      keys.value = await api<ApiKey[]>('/me/api-keys')
      error.value = null
    } catch (e) {
      error.value = reason(e, "Couldn't load your API keys.")
    }
  }

  /** Make a key: the key itself, shown this once, or why it couldn't be made. */
  async function create(name: string): Promise<{ key: string } | { error: string }> {
    try {
      const { key, ...made } = await api<ApiKey & { key: string }>('/me/api-keys', {
        method: 'POST',
        body: { name },
      })
      keys.value = [made, ...keys.value]
      return { key }
    } catch (e) {
      return { error: reason(e, "Couldn't create the key.") }
    }
  }

  /** Null when revoked, or why it couldn't be. */
  async function revoke(id: number): Promise<string | null> {
    try {
      await api(`/me/api-keys/${id}`, { method: 'DELETE' })
      keys.value = keys.value.filter((k) => k.id !== id)
      return null
    } catch (e) {
      return reason(e, "Couldn't revoke the key.")
    }
  }

  return { keys, error, load, create, revoke }
})
