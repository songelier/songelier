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

  async function load(): Promise<void> {
    try {
      const features = await api<{ mail: boolean; phone_apps: boolean; max_api_keys: number }>(
        '/features',
      )
      mail.value = features.mail
      phoneApps.value = features.phone_apps
      maxApiKeys.value = features.max_api_keys
    } catch {
      mail.value = false
    }
  }

  return { mail, phoneApps, maxApiKeys, load }
})
