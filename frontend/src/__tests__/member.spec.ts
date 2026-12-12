import { describe, expect, it } from 'vitest'

import { lastUsed } from '@/member'

describe('lastUsed', () => {
  // Noon, local time.
  const now = new Date(2026, 11, 11, 12, 0)
  // The server's naive UTC time for a local moment.
  const utc = (d: Date) => d.toISOString().slice(0, 19)

  it('says when a Member last used the app, in words', () => {
    expect(lastUsed(null, now)).toBe('Never')
    expect(lastUsed(utc(new Date(2026, 11, 11, 8, 30)), now)).toBe('Today')
    expect(lastUsed(utc(new Date(2026, 11, 10, 23, 50)), now)).toBe('Yesterday')
    expect(lastUsed(utc(new Date(2026, 11, 8, 9, 0)), now)).toBe('3 days ago')
    expect(lastUsed(utc(new Date(2026, 10, 2, 9, 0)), now)).toMatch(/2026/)
  })

  it('reads the server time as UTC, not local', () => {
    // 00:30 local on the 11th is still the 10th in UTC east of Greenwich:
    // read as local, it would wrongly be "Yesterday" there.
    const justAfterMidnight = new Date(2026, 11, 11, 0, 30)
    expect(lastUsed(utc(justAfterMidnight), now)).toBe('Today')
  })
})
