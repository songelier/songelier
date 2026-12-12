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

  async function load(): Promise<void> {
    try {
      const features = await api<{ mail: boolean; phone_apps: boolean }>('/features')
      mail.value = features.mail
      phoneApps.value = features.phone_apps
    } catch {
      mail.value = false
    }
  }

  return { mail, phoneApps, load }
})
