import { expect, it } from 'vitest'

import { inboxSongs, songName } from '@/inboxSongs'
import type { InboxAlbum, InboxTrack } from '@/stores/inbox'

function album(name: string, tracks: Partial<InboxTrack>[], more: Partial<InboxAlbum> = {}) {
  return {
    album: name,
    artist: 'The Owls',
    held_back: false,
    for_member: null,
    ...more,
    tracks: tracks.map((t) => ({
      title: '',
      source_name: '',
      album: name,
      ...t,
    })),
  } as InboxAlbum
}

const byAlbum = { key: 'album', descending: false } as const

it('keeps songs of one Album title together, by disc and track', () => {
  const songs = inboxSongs(
    [
      album('night', [
        { title: 'C', disc_number: 2, track_number: 1 },
        { title: 'B', track_number: 10 },
      ]),
      album('Day', [{ title: 'D', track_number: 4 }]),
      album('Night', [{ title: 'A', track_number: 2 }]),
    ],
    byAlbum,
  )
  expect(songs.map((s) => s.track.title)).toEqual(['D', 'A', 'B', 'C'])
})

it('names a song without a title by its file', () => {
  const songs = inboxSongs([album('Night', [{ source_name: 'ride.mp3' }])], byAlbum)
  expect(songName(songs[0]!.track)).toBe('ride.mp3')
})

it('says where songs go that a Migration held back', () => {
  const heldBack = (more: Partial<InboxAlbum>) =>
    inboxSongs([album('Night', [{ title: 'A' }], more)], byAlbum)[0]!.heldBack
  expect(heldBack({})).toBe('')
  expect(heldBack({ held_back: true, for_member: 'mette' })).toContain('Library of mette')
  expect(heldBack({ held_back: true })).toContain("nobody's Library")
})
