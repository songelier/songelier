import { describe, expect, it } from 'vitest'

import { readSong, type SongTags } from '../songTags'
import songs from './songs.json'

// Made by make_tag_samples.py in the backend's tests: a moment of silence in
// every format, with what the server reads from each.
const samples = Object.entries(songs as Record<string, { file: string; server: SongTags | null }>)

describe('reading a song in the browser', () => {
  it.each(samples)('reads %s as the server does', async (_, { file, server }) => {
    const song = await readSong(new Blob([Buffer.from(file, 'base64')]))

    // They don't count a song's length in quite the same way.
    const whole = (tags: SongTags) => ({ ...tags, seconds: Math.round(tags.seconds) })
    expect(song && { ...song, tags: whole(song.tags) }).toEqual(
      server && { tags: whole(server), has_video: false },
    )
  })
})
