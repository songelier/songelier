import { describe, expect, it } from 'vitest'

import { defaultColumns, moveColumn, toggleColumn } from '@/columns'

describe('columns', () => {
  it('shows a column where it usually goes, and hides it again', () => {
    const shown = defaultColumns('library', 'wide')

    const withTrack = toggleColumn(shown, 'track_number')

    expect(withTrack).toEqual([
      'title',
      'track_number',
      'seconds',
      'artist',
      'album',
      'rating',
      'plays',
    ])
    expect(toggleColumn(withTrack, 'track_number')).toEqual(shown)
  })

  it('always keeps Name', () => {
    expect(toggleColumn(['title', 'artist'], 'title')).toEqual(['title', 'artist'])
  })

  it('moves a column in front of another, or to the end', () => {
    const shown = ['title', 'seconds', 'artist'] as const

    expect(moveColumn([...shown], 'artist', 'seconds')).toEqual(['title', 'artist', 'seconds'])
    expect(moveColumn([...shown], 'title', null)).toEqual(['seconds', 'artist', 'title'])
  })

  it('has fewer columns by default on narrow screens', () => {
    expect(defaultColumns('collection', 'narrow')).toEqual(['title', 'artist', 'seconds'])
    expect(defaultColumns('collection', 'wide')).toContain('imported_by')
  })
})
