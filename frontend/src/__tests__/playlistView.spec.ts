import { describe, expect, it } from 'vitest'

import type { SongRow } from '@/music'
import { matchesSearch, sortedView } from '@/playlistView'

function song(id: number, title: string, artist: string, plays = 0): SongRow {
  return {
    id: String(id),
    title,
    artist,
    album: 'Brothers in Arms',
    seconds: 200,
    rating: 0,
    plays,
    entryId: String(100 + id),
  }
}

const rows = [
  song(1, 'Walk of Life', 'Dire Straits', 3),
  song(2, 'Always on My Mind', 'Pet Shop Boys', 9),
  song(3, 'Doctorin’ the Tardis', 'The KLF', 3),
]

describe('a Playlist sorted and searched in view', () => {
  it('keeps its own order by #, and sorts by any column without changing it', () => {
    const titles = (shown: SongRow[]) => shown.map((r) => r.title)

    expect(titles(sortedView(rows, { key: 'position', descending: false }))).toEqual([
      'Walk of Life',
      'Always on My Mind',
      'Doctorin’ the Tardis',
    ])
    expect(titles(sortedView(rows, { key: 'title', descending: false }))).toEqual([
      'Always on My Mind',
      'Doctorin’ the Tardis',
      'Walk of Life',
    ])
    // Equal plays keep the Playlist's order.
    expect(titles(sortedView(rows, { key: 'plays', descending: true }))).toEqual([
      'Always on My Mind',
      'Walk of Life',
      'Doctorin’ the Tardis',
    ])
    expect(titles(sortedView(rows, { key: 'position', descending: true }))[0]).toBe(
      'Doctorin’ the Tardis',
    )
    expect(rows[0]!.title).toBe('Walk of Life')
  })

  it('finds songs by the start of words in titles, artists and Albums', () => {
    const found = (query: string) => rows.filter((r) => matchesSearch(r, query)).map((r) => r.id)

    expect(found('pet')).toEqual(['2'])
    expect(found('my mi')).toEqual(['2'])
    expect(found('brothers')).toEqual(['1', '2', '3'])
    expect(found('ink')).toEqual([])
    expect(found('')).toEqual(['1', '2', '3'])
  })
})
