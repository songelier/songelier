// The music credits: shown by themselves on a browser's first visit to the app,
// and from the "Music credits" link at any time.
import { ref } from 'vue'

import { type AlbumCredit, demoCredits } from './server'

/** Set once the credits have been shown and closed in this browser. */
export const SEEN = 'songelier-demo-credits-seen'

export const creditsOpen = ref(false)
export const credits = ref<AlbumCredit[] | null>(null)
export const creditsFailed = ref(false)

async function load(): Promise<boolean> {
  if (!credits.value) credits.value = await demoCredits()
  creditsFailed.value = !credits.value
  return !creditsFailed.value
}

export async function showCredits(): Promise<void> {
  creditsOpen.value = true
  await load()
}

/** On the first visit, once there is something to show. */
export async function showCreditsFirstTime(): Promise<void> {
  if (localStorage.getItem(SEEN)) return
  if (await load()) creditsOpen.value = true
}

export function closeCredits(): void {
  creditsOpen.value = false
  if (credits.value) localStorage.setItem(SEEN, 'yes')
}
