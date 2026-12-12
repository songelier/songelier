import { describe, expect, it } from 'vitest'

import { defaultColumns, moveColumn, sortMenu, toggleColumn } from '@/columns'
import type { ViewSort } from '@/music'

describe('columns', () => {
  it('shows a column where it usually goes, and hides it again', () => {
    const shown = defaultColumns('library')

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

  it('shows who Imported a song in the Collection only', () => {
    expect(defaultColumns('collection')).toContain('imported_by')
    expect(defaultColumns('library')).not.toContain('imported_by')
  })
})

describe('the sort menu of a phone', () => {
  it('marks the order the list has, and says which way it goes', () => {
    const labels = (sort?: ViewSort) =>
      sortMenu('library', sort, 'Usual', () => {})
        .filter((item) => item.checked)
        .map((item) => item.label)

    expect(labels()).toEqual(['Usual'])
    expect(labels({ key: 'title', descending: false })).toEqual(['Name ▴'])
    expect(labels({ key: 'plays', descending: true })).toEqual(['Plays ▾'])
  })

  it('offers the date a song was Imported in the Collection', () => {
    const chosen: (string | null)[] = []
    const items = sortMenu('collection', undefined, 'Usual', (key) => chosen.push(key))

    items.find((item) => item.label === 'Date Imported')!.action!()
    items[0]!.action!()

    expect(chosen).toEqual(['imported_at', null])
  })
})
