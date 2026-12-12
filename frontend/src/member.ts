// The logged-in Member, as the API returns them.

export const MEMBER_COLORS = ['cobalt', 'teal', 'plum', 'amber', 'rose', 'forest'] as const
export type MemberColor = (typeof MEMBER_COLORS)[number]

export const THEMES = ['system', 'light', 'dark'] as const
export type Theme = (typeof THEMES)[number]

export const MIN_PASSWORD_LENGTH = 8

export interface Member {
  username: string
  admin: boolean
  color: MemberColor
  theme: Theme
  /** Their choices in the app (see stores/preferences.ts). */
  preferences: Record<string, unknown>
}

/** Tint the app in the Member's colour and apply their theme. */
export function applyAppearance(member: Pick<Member, 'color' | 'theme'> | null): void {
  const root = document.documentElement
  if (member && member.theme !== 'system') root.dataset.theme = member.theme
  else delete root.dataset.theme
  if (member) root.dataset.memberColor = member.color
  else delete root.dataset.memberColor
}

/**
 * When a Member last used the app, in words: "Never", "Today", "Yesterday",
 * "3 days ago", or the date. The server's times are UTC without a zone mark.
 */
export function lastUsed(iso: string | null, now = new Date()): string {
  if (!iso) return 'Never'
  const seen = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`)
  const day = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const days = Math.round((day(now) - day(seen)) / 86_400_000)
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 7) return `${days} days ago`
  return seen.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}
