// A Playlist seen sorted or searched (ticket 28): the view changes, the
// Playlist's own order doesn't. "position" is that order.
import type { SongRow, ViewSort } from '@/music'

function value(row: SongRow, key: ViewSort['key']): string | number {
  switch (key) {
    case 'title':
      return row.title
    case 'artist':
      return row.artist
    case 'album':
      return row.album
    case 'imported_by':
      return row.importedBy ?? ''
    case 'imported_at':
      return row.importedAt ?? ''
    case 'seconds':
      return row.seconds
    case 'rating':
      return row.rating
    case 'plays':
      return row.plays
    case 'track_number':
      return row.trackNumber ?? -1
    case 'disc_number':
      return row.discNumber ?? -1
    case 'position':
      return 0 // the order given
  }
}

/** The rows sorted for the view; equal ones keep the Playlist's order. */
export function sortedView(rows: SongRow[], sort: ViewSort): SongRow[] {
  const sign = sort.descending ? -1 : 1
  if (sort.key === 'position') return sort.descending ? [...rows].reverse() : rows
  return rows
    .map((row, index) => ({ row, index }))
    .sort((a, b) => {
      const x = value(a.row, sort.key)
      const y = value(b.row, sort.key)
      const order =
        typeof x === 'number' && typeof y === 'number'
          ? x - y
          : String(x).localeCompare(String(y), undefined, { sensitivity: 'base' })
      return sign * order || a.index - b.index
    })
    .map(({ row }) => row)
}

function words(text: string): string[] {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean)
}

/** Whether every word searched for starts a word of the song's title,
 * artist or Album, as the search of My Library and the Collection finds. */
export function matchesSearch(row: SongRow, query: string): boolean {
  const own = words(`${row.title} ${row.artist} ${row.album}`)
  return words(query).every((w) => own.some((o) => o.startsWith(w)))
}
