// The columns a song list can show. Each Member chooses theirs
// per list (stores/preferences.ts); Name is always shown. Phones show songs as
// a list without columns, and sort them from a menu.
import type { MenuItem } from '@/components/MenuButton.vue'
import type { SortKey, ViewSort, ViewSortKey } from '@/music'

export type ColumnKey = SortKey

export const COLUMNS: Record<ColumnKey, { label: string; numeric?: boolean }> = {
  title: { label: 'Name' },
  track_number: { label: 'Track', numeric: true },
  disc_number: { label: 'Disc', numeric: true },
  seconds: { label: 'Time', numeric: true },
  artist: { label: 'Artist' },
  album: { label: 'Album' },
  rating: { label: 'Rating' },
  plays: { label: 'Plays', numeric: true },
  imported_by: { label: 'Imported by' },
  imported_at: { label: 'Date Imported' },
}

/** In the order the column menu lists them, and new columns go. */
export const COLUMN_ORDER = Object.keys(COLUMNS) as ColumnKey[]

/** Which song lists keep their own columns: one setting for all Playlists. */
export const COLUMN_LISTS = ['library', 'collection', 'playlists'] as const
export type ColumnList = (typeof COLUMN_LISTS)[number]

export function defaultColumns(list: ColumnList): ColumnKey[] {
  const common: ColumnKey[] = ['title', 'seconds', 'artist', 'album', 'rating', 'plays']
  return list === 'collection' ? [...common, 'imported_by', 'imported_at'] : common
}

/** The orders to choose from on a phone. Choosing the one it has reverses it;
 * null goes back to the list's `usual` order. */
export function sortMenu(
  list: ColumnList,
  sort: ViewSort | undefined,
  usual: string,
  choose: (key: ViewSortKey | null) => void,
): MenuItem[] {
  const keys: SortKey[] = ['title', 'artist', 'album', 'seconds', 'rating', 'plays']
  if (list === 'collection') keys.push('imported_at')
  return [
    { label: usual, checked: !sort, action: () => choose(null) },
    ...keys.map((key) => ({
      label: COLUMNS[key].label + (sort?.key === key ? (sort.descending ? ' ▾' : ' ▴') : ''),
      checked: sort?.key === key,
      action: () => choose(key),
    })),
  ]
}

/** Show or hide a column. A shown column goes before the first shown one
 * that comes after it in COLUMN_ORDER, so it lands where it usually is. */
export function toggleColumn(shown: ColumnKey[], key: ColumnKey): ColumnKey[] {
  if (key === 'title') return shown
  if (shown.includes(key)) return shown.filter((k) => k !== key)
  const after = COLUMN_ORDER.slice(COLUMN_ORDER.indexOf(key) + 1)
  const at = shown.findIndex((k) => after.includes(k))
  return at === -1 ? [...shown, key] : [...shown.slice(0, at), key, ...shown.slice(at)]
}

/** Move a column in front of another, or to the end (null). */
export function moveColumn(
  shown: ColumnKey[],
  key: ColumnKey,
  before: ColumnKey | null,
): ColumnKey[] {
  if (key === before) return shown
  const rest = shown.filter((k) => k !== key)
  const at = before === null ? rest.length : rest.indexOf(before)
  return [...rest.slice(0, at), key, ...rest.slice(at)]
}
