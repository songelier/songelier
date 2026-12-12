import { describe, expect, it } from 'vitest'

import { albumGroups, artistKeyOf, type SongRow } from '../music'

function song(id: string, albumKey: string): SongRow {
  return { id, title: id, artist: 'x', album: 'x', seconds: 1, rating: 0, plays: 0, albumKey }
}

describe('albumGroups', () => {
  it('groups songs that follow each other on the same Album', () => {
    const groups = albumGroups([
      song('1', 'a\u001fx'),
      song('2', 'a\u001fx'),
      song('3', 'b\u001fx'),
    ])

    expect(groups.map((g) => [g.key, g.songs.map((s) => s.id)])).toEqual([
      ['a\u001fx', ['1', '2']],
      ['b\u001fx', ['3']],
    ])
  })

  it('has no groups for no songs', () => {
    expect(albumGroups([])).toEqual([])
  })
})

it("takes an artist's key from an album key", () => {
  expect(artistKeyOf('brothers in arms\u001fdire straits')).toBe('dire straits')
})
