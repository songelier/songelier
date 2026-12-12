// Dragging songs: from a song list onto a Playlist in the sidebar, or within
// a Playlist to reorder it. The songs travel as their ids in a type of our
// own, so other drops (files, text) are never mistaken for them.

const TYPE = 'application/x-songelier-songs'

export interface DraggedSongs {
  trackIds: number[]
  /** Dragged within a Playlist: its id and the entries being moved. */
  playlistId?: number
  entryIds?: string[]
}

export function startDrag(event: DragEvent, songs: DraggedSongs, label: string): void {
  const data = event.dataTransfer
  if (!data) return
  data.effectAllowed = songs.entryIds ? 'copyMove' : 'copy'
  data.setData(TYPE, JSON.stringify(songs))
  data.setData('text/plain', label)
  // A small label to drag rather than a picture of the row(s).
  const ghost = document.createElement('div')
  ghost.textContent = label
  ghost.className = 'drag-label'
  document.body.append(ghost)
  data.setDragImage(ghost, -12, -12)
  requestAnimationFrame(() => ghost.remove())
}

/** Whether a drag carries songs; the ids themselves are only readable on drop. */
export function carriesSongs(event: DragEvent): boolean {
  return event.dataTransfer?.types.includes(TYPE) ?? false
}

export function droppedSongs(event: DragEvent): DraggedSongs | null {
  const raw = event.dataTransfer?.getData(TYPE)
  if (!raw) return null
  try {
    return JSON.parse(raw) as DraggedSongs
  } catch {
    return null
  }
}
