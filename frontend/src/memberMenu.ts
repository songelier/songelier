// What the logged-in Member finds under their name in the sidebar, and under
// More on a phone.
import { useRouter } from 'vue-router'

import type { MenuItem } from '@/components/MenuButton.vue'

export function useMemberMenu() {
  const router = useRouter()
  return (admin: boolean | undefined, logOut: () => void): MenuItem[] => [
    { label: 'Settings', action: () => router.push({ name: 'settings' }) },
    ...(admin
      ? [
          { label: 'Members', action: () => router.push({ name: 'members' }) },
          { label: 'Migrate music', action: () => router.push({ name: 'migrate' }) },
        ]
      : []),
    { label: 'Log out', action: logOut },
  ]
}
