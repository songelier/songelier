import { ref } from 'vue'
import { defineStore } from 'pinia'

import { api } from '@/api'

/** What this instance is set up for. */
export const useFeaturesStore = defineStore('features', () => {
  /** It can mail links into an account, and logging in takes a mailed code.
   * Off until the server has answered. */
  const mail = ref(false)

  async function load(): Promise<void> {
    try {
      mail.value = (await api<{ mail: boolean }>('/features')).mail
    } catch {
      mail.value = false
    }
  }

  return { mail, load }
})
