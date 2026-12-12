// The columns a song list can show (ticket 25). Each Member chooses theirs
// per list and per size class (stores/preferences.ts); Name is always shown.
import { onBeforeUnmount, ref } from 'vue'

import type { SortKey } from '@/music'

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
export type ColumnList = 'library' | 'collection' | 'playlists'

/** Narrow windows (phones) fit fewer columns than wide ones. */
export type SizeClass = 'wide' | 'narrow'

export function defaultColumns(list: ColumnList, size: SizeClass): ColumnKey[] {
  if (size === 'narrow') return ['title', 'artist', 'seconds']
  const common: ColumnKey[] = ['title', 'seconds', 'artist', 'album', 'rating', 'plays']
  return list === 'collection' ? [...common, 'imported_by', 'imported_at'] : common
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

const NARROW = '(max-width: 699px)'

/** The window's size class, kept up to date as it's resized. */
export function useSizeClass() {
  const query = typeof window.matchMedia === 'function' ? window.matchMedia(NARROW) : null
  const size = ref<SizeClass>(query?.matches ? 'narrow' : 'wide')
  const change = (event: MediaQueryListEvent) => (size.value = event.matches ? 'narrow' : 'wide')
  query?.addEventListener('change', change)
  onBeforeUnmount(() => query?.removeEventListener('change', change))
  return size
}
