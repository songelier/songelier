// The logged-in Member, as the API returns them.

export const MEMBER_COLORS = ['cobalt', 'teal', 'plum', 'amber', 'rose', 'forest'] as const
export type MemberColor = (typeof MEMBER_COLORS)[number]

export const THEMES = ['system', 'light', 'dark'] as const
export type Theme = (typeof THEMES)[number]

// The server also refuses passwords that many people use (people/passwords.py).
export const MIN_PASSWORD_LENGTH = 10
export const PASSWORD_HINT = `At least ${MIN_PASSWORD_LENGTH} characters. Three or four words that don't belong together work well.`

export interface Member {
  username: string
  admin: boolean
  /** Only they and Admins see it. */
  email: string | null
  /** Mail sent there has reached them, so a reset link can be mailed there. */
  email_confirmed: boolean
  color: MemberColor
  theme: Theme
  /** Their choices in the app (see stores/preferences.ts). */
  preferences: Record<string, unknown>
}

/** A code was mailed to an address, and is needed to go on. */
export interface CodeSent {
  token: string
  mailed_to: string
  expires_at: string
}

/** Tint the app in the Member's colour and apply their theme. */
export function applyAppearance(member: Pick<Member, 'color' | 'theme'> | null): void {
  const root = document.documentElement
  if (member && member.theme !== 'system') root.dataset.theme = member.theme
  else delete root.dataset.theme
  if (member) root.dataset.memberColor = member.color
  else delete root.dataset.memberColor
}

/** A time from the server, which are UTC without a zone mark. */
function serverTime(iso: string): Date {
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`)
}

/** When a link stops working, such as "19 Dec, 14:30". */
export function linkTime(iso: string): string {
  return serverTime(iso).toLocaleString(undefined, {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** Whether a link has stopped working by now. */
export function hasPassed(iso: string, now = new Date()): boolean {
  return serverTime(iso) <= now
}

/**
 * When a Member last used the app, in words: "Never", "Today", "Yesterday",
 * "3 days ago", or the date.
 */
export function lastUsed(iso: string | null, now = new Date()): string {
  if (!iso) return 'Never'
  const seen = serverTime(iso)
  const day = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const days = Math.round((day(now) - day(seen)) / 86_400_000)
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 7) return `${days} days ago`
  return seen.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}
