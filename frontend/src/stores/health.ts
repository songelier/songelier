import { ref } from 'vue'
import { defineStore } from 'pinia'

export type HealthStatus = 'unknown' | 'ok' | 'unreachable'

/** Whether the backend API answers. The walking skeleton's end-to-end check. */
export const useHealthStore = defineStore('health', () => {
  const status = ref<HealthStatus>('unknown')

  async function check(): Promise<void> {
    try {
      const response = await fetch('/api/health')
      const body = response.ok ? await response.json() : null
      status.value = body?.status === 'ok' ? 'ok' : 'unreachable'
    } catch {
      status.value = 'unreachable'
    }
  }

  return { status, check }
})
