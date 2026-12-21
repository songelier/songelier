import { ref } from 'vue'
import { defineStore } from 'pinia'

import { api } from '@/api'

/** What this instance is set up for. */
export const useFeaturesStore = defineStore('features', () => {
  /** It can mail links into an account, and logging in takes a mailed code.
   * Off until the server has answered. */
  const mail = ref(false)

  /** Phone apps can log in: the instance has a secret key for their API keys. */
  const phoneApps = ref(true)

  /** The most API keys one Member may have. Null until the server has answered. */
  const maxApiKeys = ref<number | null>(null)

  /** Covers can be found online (ADR-0006). On until the server says otherwise. */
  const coverSearch = ref(true)

  /** Music can be found and downloaded (ADR-0012). On until the server says otherwise. */
  const discover = ref(true)

  async function load(): Promise<void> {
    try {
      const features = await api<{
        mail: boolean
        phone_apps: boolean
        max_api_keys: number
        cover_search: boolean
        discover: boolean
      }>('/features')
      mail.value = features.mail
      phoneApps.value = features.phone_apps
      maxApiKeys.value = features.max_api_keys
      coverSearch.value = features.cover_search
      discover.value = features.discover
    } catch {
      mail.value = false
    }
  }

  return { mail, phoneApps, maxApiKeys, coverSearch, discover, load }
})
