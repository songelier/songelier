<script setup lang="ts">
// The classic desktop player's song list: dense, sortable columns, zebra rows, selected
// rows in the Member's colour. Presentational: the parent owns the rows,
// sorting and selection (see selection.ts for the click gestures), and any
// dragging (rows carry their key in data-key; see dragSongs.ts).
// Rows are told apart by rowKey: a Playlist can hold a song twice.
// With `menu`, each row has a "⋯" and a right-click menu of those actions on
// the selection (see rowMenu.ts). The columns shown are the parent's to keep
// (ticket 25): the header's "⋯" or right-clicking a header shows or hides
// them, and dragging a header moves its column.
import { Check, Ellipsis, Plus, Volume2 } from '@lucide/vue'
import { computed, ref } from 'vue'

import ActionMenu from './ActionMenu.vue'
import MarkButton from './MarkButton.vue'
import type { MenuItem } from './MenuButton.vue'
import StarRating from './StarRating.vue'
import {
  COLUMN_ORDER,
  COLUMNS,
  type ColumnKey,
  defaultColumns,
  moveColumn,
  toggleColumn,
} from '@/columns'
import {
  formatDate,
  formatDuration,
  type Mark,
  rowKey,
  type SongRow,
  type ViewSort,
  type ViewSortKey,
} from '@/music'
import { useRowMenu } from '@/rowMenu'
import type { SelectGesture } from '@/selection'

const props = defineProps<{
  songs: SongRow[]
  sort?: ViewSort
  selectedIds?: Set<string>
  playingId?: string
  /** Collection view: adds Imported by and at, and the in-my-Library marker.
   * Ratings and marks are only shown there, never edited. */
  collection?: boolean
  /** A Playlist: in its own order, so the columns don't sort. */
  unsorted?: boolean
  /** Rows can be dragged, such as to a Playlist. */
  draggable?: boolean
  /** Where dragged songs would land: above a row, or after the last (null). */
  dropBefore?: string | null
  /** The actions on the selected songs, for each row's menu. */
  menu?: MenuItem[]
  /** A Playlist: each row's place in it, shown as a first "#" column that
   * sorts by the Playlist's own order (ticket 28). */
  positions?: Map<string, number>
  /** The columns shown, in order; the defaults when not given. With
   * `chooseColumns`, the Member can change them. */
  columns?: ColumnKey[]
  chooseColumns?: boolean
}>()

const emit = defineEmits<{
  sort: [key: ViewSortKey]
  select: [id: string, gesture: SelectGesture]
  play: [id: string]
  addToLibrary: [id: string]
  rate: [id: string, stars: number]
  mark: [id: string, mark: Mark | null]
  /** The Member chose other columns; null goes back to the defaults. */
  columns: [columns: ColumnKey[] | null]
}>()

const shown = computed(
  () => props.columns ?? defaultColumns(props.collection ? 'collection' : 'library', 'wide'),
)
const headers = computed(() => shown.value.map((key) => ({ key, ...COLUMNS[key] })))

// Choosing columns: every column but Name, with a check mark if shown.
const columnMenu = computed<MenuItem[]>(() => [
  ...COLUMN_ORDER.filter((key) => key !== 'title').map((key) => ({
    label: COLUMNS[key].label,
    checked: shown.value.includes(key),
    action: () => emit('columns', toggleColumn(shown.value, key)),
  })),
  { label: 'Reset columns', divider: true, action: () => emit('columns', null) },
])
const columnsAt = ref<{ x: number; top: number; bottom: number; end?: boolean } | null>(null)
const columnsButton = ref<HTMLButtonElement>()

function openColumns(event?: MouseEvent) {
  if (!props.chooseColumns) return
  event?.preventDefault()
  if (event && event.clientX + event.clientY > 0) {
    columnsAt.value = { x: event.clientX, top: event.clientY, bottom: event.clientY }
  } else if (columnsAt.value) {
    closeColumns(true)
  } else {
    const box = columnsButton.value!.getBoundingClientRect()
    columnsAt.value = { x: box.right, top: box.top, bottom: box.bottom, end: true }
  }
}

function closeColumns(refocus: boolean) {
  columnsAt.value = null
  if (refocus) columnsButton.value?.focus()
}

// Moving a column: drag its header onto another; it lands before that one
// or, past the middle of the last, at the end.
const COLUMN_TYPE = 'application/x-songelier-column'
const draggedColumn = ref<ColumnKey | null>(null)
const columnDrop = ref<{ key: ColumnKey; after: boolean } | null>(null)

function dragColumn(event: DragEvent, key: ColumnKey) {
  draggedColumn.value = key
  event.dataTransfer?.setData(COLUMN_TYPE, key)
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}

function overColumn(event: DragEvent, key: ColumnKey) {
  if (!draggedColumn.value || !event.dataTransfer?.types.includes(COLUMN_TYPE)) return
  event.preventDefault()
  const box = (event.currentTarget as HTMLElement).getBoundingClientRect()
  columnDrop.value = { key, after: event.clientX > box.left + box.width / 2 }
}

function dropColumn(event: DragEvent) {
  const moving = draggedColumn.value
  const drop = columnDrop.value
  endColumnDrag()
  if (!moving || !drop || drop.key === moving) return
  event.preventDefault()
  const rest = shown.value.filter((k) => k !== moving)
  const before = drop.after ? (rest[rest.indexOf(drop.key) + 1] ?? null) : drop.key
  emit('columns', moveColumn(shown.value, moving, before))
}

function endColumnDrag() {
  draggedColumn.value = null
  columnDrop.value = null
}

function select(id: string, event: MouseEvent) {
  emit('select', id, { toggle: event.metaKey || event.ctrlKey, range: event.shiftKey })
}

const rowMenu = useRowMenu(
  (key) => !!props.selectedIds?.has(key),
  (key) => emit('select', key, { toggle: false, range: false }),
)

function ariaSort(key: ViewSortKey) {
  if (props.sort?.key !== key) return 'none'
  return props.sort.descending ? 'descending' : 'ascending'
}
</script>

<template>
  <table class="song-rows w-full border-collapse text-sm select-none">
    <thead @contextmenu="openColumns($event)">
      <tr>
        <th class="w-9" aria-label="Status"></th>
        <th v-if="positions" class="numeric w-12" :aria-sort="ariaSort('position')">
          <button
            class="sort-button"
            title="The Playlist's own order"
            @click="emit('sort', 'position')"
          >
            #
            <span v-if="sort?.key === 'position'" aria-hidden="true">{{
              sort.descending ? '▾' : '▴'
            }}</span>
          </button>
        </th>
        <th
          v-for="c in headers"
          :key="c.key"
          :aria-sort="ariaSort(c.key)"
          :class="{
            numeric: c.numeric,
            'drop-before': columnDrop?.key === c.key && !columnDrop.after,
            'drop-after': columnDrop?.key === c.key && columnDrop.after,
          }"
          :draggable="chooseColumns || undefined"
          @dragstart="chooseColumns && dragColumn($event, c.key)"
          @dragover="overColumn($event, c.key)"
          @drop="dropColumn"
          @dragend="endColumnDrag"
        >
          <span v-if="unsorted">{{ c.label }}</span>
          <button v-else class="sort-button" @click="emit('sort', c.key)">
            {{ c.label }}
            <span v-if="sort?.key === c.key" aria-hidden="true">{{
              sort.descending ? '▾' : '▴'
            }}</span>
          </button>
        </th>
        <th v-if="menu || chooseColumns" class="row-actions w-10">
          <button
            v-if="chooseColumns"
            ref="columnsButton"
            class="row-menu columns-button"
            aria-label="Choose columns"
            title="Choose columns"
            aria-haspopup="menu"
            :aria-expanded="columnsAt !== null"
            @click="openColumns()"
          >
            <Ellipsis :size="16" aria-hidden="true" />
          </button>
        </th>
      </tr>
    </thead>
    <tbody>
      <tr
        v-for="(song, index) in songs"
        :key="rowKey(song)"
        :data-key="rowKey(song)"
        :draggable="draggable || undefined"
        :class="{
          selected: selectedIds?.has(rowKey(song)),
          playing: song.id === playingId,
          'drop-above': dropBefore === rowKey(song),
          'drop-below': dropBefore === null && index === songs.length - 1,
        }"
        @mousedown="$event.shiftKey && $event.preventDefault()"
        @click="select(rowKey(song), $event)"
        @dblclick="emit('play', rowKey(song))"
        @contextmenu="menu && rowMenu.fromPointer(rowKey(song), $event)"
      >
        <td class="status">
          <Volume2 v-if="song.id === playingId" :size="14" aria-label="Playing" />
          <Check
            v-else-if="collection && song.inLibrary"
            :size="14"
            class="in-library"
            aria-label="In my Library"
          />
          <button
            v-else-if="collection"
            class="add-button"
            :aria-label="`Add ${song.title} to my Library`"
            @click.stop="emit('addToLibrary', song.id)"
          >
            <Plus :size="14" aria-hidden="true" />
          </button>
        </td>
        <td v-if="positions" class="numeric muted-cell">{{ positions.get(rowKey(song)) }}</td>
        <template v-for="c in shown" :key="c">
          <td v-if="c === 'title'" class="title">{{ song.title }}</td>
          <td v-else-if="c === 'seconds'" class="numeric">{{ formatDuration(song.seconds) }}</td>
          <td v-else-if="c === 'artist'">{{ song.artist }}</td>
          <td v-else-if="c === 'album'">{{ song.album }}</td>
          <td v-else-if="c === 'rating'" class="rating">
            <span class="flex items-center gap-1">
              <MarkButton
                :mark="song.mark ?? null"
                :title="song.title"
                :editable="!collection"
                @mark="emit('mark', song.id, $event)"
              />
              <StarRating
                :value="song.rating"
                :editable="!collection"
                :label="`Rating for “${song.title}”`"
                @rate="emit('rate', song.id, $event)"
                @dblclick.stop
              />
            </span>
          </td>
          <td v-else-if="c === 'plays'" class="numeric">{{ song.plays || '' }}</td>
          <td v-else-if="c === 'imported_by'">{{ song.importedBy }}</td>
          <td v-else-if="c === 'imported_at'" class="numeric">
            {{ song.importedAt && formatDate(song.importedAt) }}
          </td>
          <td v-else-if="c === 'track_number'" class="numeric">{{ song.trackNumber ?? '' }}</td>
          <td v-else-if="c === 'disc_number'" class="numeric">{{ song.discNumber ?? '' }}</td>
        </template>
        <td v-if="menu || chooseColumns" class="row-actions">
          <button
            v-if="menu"
            class="row-menu"
            :aria-label="`Actions for ${song.title}`"
            aria-haspopup="menu"
            :aria-expanded="rowMenu.isOpenOn(rowKey(song))"
            @click.stop="rowMenu.fromButton(rowKey(song), $event.currentTarget as HTMLElement)"
            @keydown="rowMenu.fromKey(rowKey(song), $event)"
            @dblclick.stop
          >
            <Ellipsis :size="16" aria-hidden="true" />
          </button>
        </td>
      </tr>
    </tbody>
    <Teleport to="body">
      <ActionMenu
        v-if="menu && rowMenu.at.value"
        :items="menu"
        label="Actions"
        :at="rowMenu.at.value"
        :ignore="rowMenu.opener.value ?? undefined"
        focus="first"
        @close="rowMenu.close"
      />
      <ActionMenu
        v-if="columnsAt"
        :items="columnMenu"
        label="Columns"
        :at="columnsAt"
        :ignore="columnsButton"
        focus="first"
        @close="closeColumns"
      />
    </Teleport>
  </table>
</template>

<style scoped>
th {
  position: sticky;
  top: 0;
  z-index: 1;
  height: 30px;
  padding: 0 10px;
  text-align: left;
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  color: var(--muted);
  background: var(--panel);
  border-bottom: 1px solid var(--line);
}
th + th {
  border-left: 1px solid var(--line);
}
th[aria-sort='ascending'],
th[aria-sort='descending'] {
  color: var(--ink);
}
.sort-button {
  display: inline-flex;
  gap: 4px;
  width: 100%;
}
th.numeric .sort-button {
  justify-content: flex-end;
}
/* Where a dragged column header would land. */
th.drop-before {
  box-shadow: inset 2px 0 0 var(--member);
}
th.drop-after {
  box-shadow: inset -2px 0 0 var(--member);
}
th[draggable='true'] {
  cursor: grab;
}
/* The header's "⋯" for choosing columns is always shown. */
.song-rows .columns-button {
  opacity: 1;
  margin-left: auto;
}
</style>
