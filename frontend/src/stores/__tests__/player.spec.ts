import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { coverMissing, type SongRow } from '@/music'
import { usePlayerStore, type AudioLike } from '../player'
import { useLibraryStore, type TrackRow } from '../trackList'
import { stubServer } from './fakeServer'

/** An <audio> element that plays instantly and lets tests fire its events. */
class FakeAudio extends EventTarget {
  src = ''
  currentTime = 0
  duration = NaN
  paused = true
  volume = 1
  refuse = false

  play = vi.fn<() => Promise<void>>(async () => {
    if (this.refuse) throw new DOMException('Not allowed', 'NotAllowedError')
    this.paused = false
    this.fire('playing')
  })

  pause = vi.fn<() => void>(() => {
    this.paused = true
    this.fire('pause')
  })

  load = vi.fn<() => void>()

  removeAttribute(name: string) {
    if (name === 'src') this.src = ''
  }

  fire(type: string) {
    this.dispatchEvent(new Event(type))
  }

  /** Play to the end, as the browser does. */
  finish() {
    this.paused = true
    this.fire('pause')
    this.fire('ended')
  }
}

function song(id: string | number, inLibrary = true): SongRow {
  return {
    id: String(id),
    title: `Song ${id}`,
    artist: 'Dire Straits',
    album: 'Brothers in Arms',
    seconds: 252,
    rating: 0,
    plays: 3,
    inLibrary,
  }
}

function songs(...ids: number[]): SongRow[] {
  return ids.map((id) => song(id))
}

function apiTrack(id: number): TrackRow {
  return {
    id,
    title: `Song ${id}`,
    artist: 'Dire Straits',
    album: 'Brothers in Arms',
    album_key: 'brothers in arms\u001fdire straits',
    album_artist: 'Dire Straits',
    year: 1985,
    disc_number: 1,
    track_number: id,
    seconds: 252,
    has_artwork: false,
    imported_by: 'miles',
    imported_at: '2026-12-11T09:00:00',
    in_library: true,
    in_inbox: false,
    rating: 0,
    mark: null,
    plays: 3,
    added_at: '2026-12-11T09:00:00',
  }
}

function setUp() {
  const audio = new FakeAudio()
  const player = usePlayerStore()
  player.attach(audio as unknown as AudioLike)
  return { audio, player }
}

/** Ids of the song playing and of Up Next, in order. */
function order(player: ReturnType<typeof usePlayerStore>) {
  return [player.queue[player.position]?.id, ...player.upNext.map((e) => e.id)]
}

describe('player store: playing', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    stubServer(() => Response.json({ tracks: [] }))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('plays a song from a list by streaming it', () => {
    const { audio, player } = setUp()

    player.playList(songs(1, 2, 3), '2', 'My Library')

    expect(audio.src).toBe('/api/tracks/2/stream')
    expect(player.playing).toBe(true)
    expect(player.current?.title).toBe('Song 2')
    expect(player.source).toBe('My Library')
    expect(player.nowPlaying).toMatchObject({ title: 'Song 2', seconds: 252, elapsed: 0 })
  })

  it('pauses and resumes', () => {
    const { audio, player } = setUp()
    player.playList(songs(1), '1', 'My Library')

    player.toggle()
    expect(player.playing).toBe(false)
    expect(audio.pause).toHaveBeenCalled()

    player.toggle()
    expect(player.playing).toBe(true)
  })

  it('follows the time and the real duration, and seeks', () => {
    const { audio, player } = setUp()
    player.playList(songs(1), '1', 'My Library')

    audio.duration = 251.4
    audio.fire('durationchange')
    audio.currentTime = 30
    audio.fire('timeupdate')
    expect(player.nowPlaying).toMatchObject({ seconds: 251.4, elapsed: 30 })

    player.seek(120)
    expect(audio.currentTime).toBe(120)
    expect(player.elapsed).toBe(120)
  })

  it('shows artwork when the song has some', () => {
    const { player } = setUp()
    player.playList([{ ...song(1), hasArtwork: true }], '1', 'My Library')
    expect(player.nowPlaying?.artworkUrl).toBe('/api/tracks/1/artwork?size=160')
  })

  it("shows no artwork once its cover couldn't be loaded", () => {
    const { player } = setUp()
    const preview = {
      ...song('discover:jamendo:301', false),
      preview: {
        streamUrl: '/api/discover/jamendo/songs/301/stream',
        coverUrl: '/api/discover/jamendo/albums/103/cover',
      },
    }
    player.playList([preview], preview.id, 'Bare on Jamendo')

    coverMissing('/api/discover/jamendo/albums/103/cover')

    expect(player.nowPlaying?.artworkUrl).toBeUndefined()
  })

  it("plays a preview from Discover's source, with its cover, and counts no play", async () => {
    const fetchMock = stubServer(() => Response.json({ tracks: [] }))
    const { audio, player } = setUp()
    const preview = {
      ...song('discover:jamendo:201', false),
      preview: {
        streamUrl: '/api/discover/jamendo/songs/201/stream',
        coverUrl: '/api/discover/jamendo/albums/101/cover',
      },
    }

    player.playList([preview], preview.id, 'Harbour Lights on Jamendo')
    expect(audio.src).toBe('/api/discover/jamendo/songs/201/stream')
    expect(player.nowPlaying?.artworkUrl).toBe('/api/discover/jamendo/albums/101/cover')

    audio.finish()
    await player.refresh()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('says when a song cannot be played', () => {
    const { audio, player } = setUp()
    player.playList(songs(7), '7', 'My Library')

    audio.fire('error')

    expect(player.error).toBe("Can't play “Song 7”.")
    expect(player.playing).toBe(false)
  })

  it('tries a song that failed again, from where it was', () => {
    const { audio, player } = setUp()
    player.playList(songs(7), '7', 'My Library')
    audio.currentTime = 63
    audio.fire('timeupdate')
    // The connection drops: the element stays "playing", but is of no use
    // until it gets its address again.
    audio.src = 'broken'
    audio.fire('error')

    player.toggle()

    expect(audio.pause).not.toHaveBeenCalled()
    expect(audio.src).toBe('/api/tracks/7/stream')
    expect(audio.currentTime).toBe(63)
    expect(player.elapsed).toBe(63)
    expect(player.playing).toBe(true)
    expect(player.error).toBeNull()
  })

  it('a refused play leaves the song paused', async () => {
    const { audio, player } = setUp()
    audio.refuse = true

    player.playList(songs(7), '7', 'My Library')
    await Promise.resolve()

    expect(player.current?.id).toBe('7')
    expect(player.playing).toBe(false)
  })

  it('stops and empties the queue', () => {
    const { audio, player } = setUp()
    player.playList(songs(1, 2), '1', 'My Library')

    player.stop()

    expect(player.current).toBeUndefined()
    expect(player.nowPlaying).toBeUndefined()
    expect(player.upNext).toEqual([])
    expect(audio.src).toBe('')
    expect(audio.load).toHaveBeenCalled()
  })

  it('sets the volume', () => {
    const { audio, player } = setUp()
    player.setVolume(0.4)
    expect(audio.volume).toBe(0.4)
  })
})

describe('player store: the queue', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    stubServer(() => Response.json({ tracks: [] }))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('queues the rest of the list, and keeps the songs before for previous', () => {
    const { player } = setUp()

    player.playList(songs(1, 2, 3, 4), '2', 'My Library')

    expect(order(player)).toEqual(['2', '3', '4'])
    player.previous()
    expect(player.current?.id).toBe('1')
  })

  it('starts at the place asked for when a Playlist holds the song twice', () => {
    const { player } = setUp()

    player.playList(songs(1, 2, 1, 3), '1', 'Sunday morning', undefined, 2)

    expect(order(player)).toEqual(['1', '3'])
    player.previous()
    expect(player.current?.id).toBe('2')
  })

  it('drops deleted songs from the queue, keeping the song playing', () => {
    const { player } = setUp()
    player.playList(songs(1, 2, 3, 4, 2), '3', 'My Library')

    player.forget(['2', '4'])

    expect(order(player)).toEqual(['3'])
    player.previous()
    expect(player.current?.id).toBe('1')
  })

  it('stops when the song playing is deleted', () => {
    const { audio, player } = setUp()
    player.playList(songs(1, 2), '1', 'My Library')

    player.forget(['1'])

    expect(player.current).toBeUndefined()
    expect(player.queue).toEqual([])
    expect(audio.src).toBe('')
  })

  it('plays the next song at the end, and stops after the last', () => {
    const { audio, player } = setUp()
    player.playList(songs(1, 2), '1', 'My Library')

    audio.finish()
    expect(player.current?.id).toBe('2')
    expect(audio.src).toBe('/api/tracks/2/stream')
    expect(player.playing).toBe(true)

    audio.finish()
    expect(player.current?.id).toBe('2')
    expect(player.playing).toBe(false)
    expect(player.canGoNext).toBe(false)
  })

  it('next skips ahead; previous restarts a song that has played a while', () => {
    const { audio, player } = setUp()
    player.playList(songs(1, 2, 3), '1', 'My Library')

    player.next()
    expect(player.current?.id).toBe('2')

    audio.currentTime = 10
    audio.fire('timeupdate')
    player.previous()
    expect(player.current?.id).toBe('2')
    expect(audio.currentTime).toBe(0)

    player.previous()
    expect(player.current?.id).toBe('1')
  })

  it('previous on the first song restarts it', () => {
    const { player } = setUp()
    player.playList(songs(1, 2), '1', 'My Library')
    player.previous()
    expect(player.current?.id).toBe('1')
  })

  it('repeat all starts the queue again; repeat one replays the song', () => {
    const { audio, player } = setUp()
    player.playList(songs(1, 2), '2', 'My Library')

    player.cycleRepeat()
    expect(player.repeat).toBe('all')
    audio.finish()
    expect(player.current?.id).toBe('1')

    player.cycleRepeat()
    expect(player.repeat).toBe('one')
    audio.finish()
    expect(player.current?.id).toBe('1')
    expect(player.playing).toBe(true)

    player.cycleRepeat()
    expect(player.repeat).toBe('off')
  })

  it('next still moves on with repeat one', () => {
    const { player } = setUp()
    player.playList(songs(1, 2), '1', 'My Library')
    player.cycleRepeat()
    player.cycleRepeat()

    player.next()

    expect(player.current?.id).toBe('2')
  })

  it('shuffle plays the chosen song first, then the whole list in some order', () => {
    const { player } = setUp()
    player.setShuffle(true)

    player.playList(songs(1, 2, 3, 4, 5), '3', 'My Library')

    expect(player.current?.id).toBe('3')
    expect([...order(player)].sort()).toEqual(['1', '2', '3', '4', '5'])
  })

  it('turning shuffle on keeps the song playing and shuffles what is to come', () => {
    const { player } = setUp()
    vi.spyOn(Math, 'random').mockReturnValue(0) // swaps the two songs to come
    player.playList(songs(1, 2, 3, 4), '2', 'My Library')

    player.setShuffle(true)
    vi.restoreAllMocks()

    expect(order(player)).toEqual(['2', '4', '3'])
    player.previous()
    expect(player.current?.id).toBe('1')
  })

  it('turning shuffle off carries on in list order after the song playing', () => {
    const { player } = setUp()
    player.setShuffle(true)
    player.playList(songs(1, 2, 3, 4, 5), '3', 'My Library')

    player.setShuffle(false)

    expect(order(player)).toEqual(['3', '4', '5'])
  })

  it('toggling shuffle never duplicates songs', () => {
    const { player } = setUp()
    player.playList(songs(1, 2, 3, 4, 5), '1', 'My Library')
    player.next()
    player.next()

    for (let i = 0; i < 3; i++) {
      player.setShuffle(true)
      player.setShuffle(false)
    }

    expect(player.queue.map((e) => e.id)).toEqual(['1', '2', '3', '4', '5'])
    expect(new Set(player.queue.map((e) => e.key)).size).toBe(5)
  })

  it('songs played while shuffling come round again when shuffle is off', () => {
    const { player } = setUp()
    vi.spyOn(Math, 'random').mockReturnValue(0.99) // keeps the order
    player.setShuffle(true)
    player.playList(songs(1, 2, 3, 4), '1', 'My Library')
    vi.restoreAllMocks()
    player.next() // 2
    player.next() // 3
    player.previous() // back to 2 (elapsed 0)

    player.setShuffle(false)

    expect(order(player)).toEqual(['2', '3', '4'])
  })

  it('play next goes straight after the current song', () => {
    const { player } = setUp()
    player.playList(songs(1, 2, 3), '1', 'My Library')

    player.playNext(songs(8))
    player.playNext(songs(9))

    expect(order(player)).toEqual(['1', '9', '8', '2', '3'])
  })

  it('add to Up Next goes after the songs added by hand', () => {
    const { player } = setUp()
    player.playList(songs(1, 2, 3), '1', 'My Library')

    player.addToUpNext(songs(8))
    player.addToUpNext(songs(9, 10))
    player.playNext(songs(7))

    expect(order(player)).toEqual(['1', '7', '8', '9', '10', '2', '3'])
    expect(player.upNext.map((e) => e.added)).toEqual([true, true, true, true, false, false])
  })

  it('songs added by hand stay first when shuffling', () => {
    const { player } = setUp()
    player.playList(songs(1, 2, 3, 4), '1', 'My Library')
    player.addToUpNext(songs(8, 9))

    player.setShuffle(true)
    expect(order(player).slice(0, 3)).toEqual(['1', '8', '9'])
    player.setShuffle(false)
    expect(order(player)).toEqual(['1', '8', '9', '2', '3', '4'])
  })

  it('with nothing playing, queueing songs starts them', () => {
    const { player } = setUp()

    player.addToUpNext(songs(8, 9))

    expect(player.current?.id).toBe('8')
    expect(order(player)).toEqual(['8', '9'])
    expect(player.source).toBe('Up Next')
  })

  it('Up Next can be reordered and pruned', () => {
    const { player } = setUp()
    player.playList(songs(1, 2, 3, 4), '1', 'My Library')

    player.moveUpNext(2, 0)
    expect(order(player)).toEqual(['1', '4', '2', '3'])
    expect(player.upNext[0]!.added).toBe(true) // moved to the top: plays next

    player.moveUpNext(1, 2)
    expect(order(player)).toEqual(['1', '4', '3', '2'])
    expect(player.upNext[2]!.added).toBe(false)

    player.removeUpNext(1)
    expect(order(player)).toEqual(['1', '4', '2'])
  })

  it('jumps to a song in Up Next, skipping the ones before it', () => {
    const { player } = setUp()
    player.playList(songs(1, 2, 3, 4), '1', 'My Library')

    player.playFromUpNext(1)

    expect(order(player)).toEqual(['3', '4'])
    player.previous()
    expect(player.current?.id).toBe('2')
  })

  it('clearing Up Next lets the current song finish, then stops', () => {
    const { audio, player } = setUp()
    player.playList(songs(1, 2, 3), '2', 'My Library')
    player.addToUpNext(songs(9))

    player.clearUpNext()

    expect(order(player)).toEqual(['2'])
    expect(player.canGoNext).toBe(false)
    audio.finish()
    expect(player.current?.id).toBe('2')
    expect(player.playing).toBe(false)
    player.previous()
    expect(player.current?.id).toBe('1') // what was played stays
  })

  it('a list still arriving does not refill a cleared Up Next', async () => {
    const { player } = setUp()
    let deliver!: (ids: string[]) => void
    const allIds = () => new Promise<string[]>((resolve) => (deliver = resolve))

    const playing = player.playList(songs(1, 2), '1', 'My Library', allIds)
    player.clearUpNext()
    deliver(['1', '2', '3'])
    await playing

    expect(order(player)).toEqual(['1'])
  })

  it('grows the queue to the whole list when its ids arrive', async () => {
    const { player } = setUp()
    let deliver!: (ids: string[]) => void
    const allIds = () => new Promise<string[]>((resolve) => (deliver = resolve))

    const playing = player.playList(songs(1, 2), '2', 'My Library', allIds)
    player.addToUpNext(songs(9))
    deliver(['1', '2', '3', '4'])
    await playing

    expect(order(player)).toEqual(['2', '9', '3', '4'])
    player.previous()
    expect(player.current?.id).toBe('1')
  })

  it('ignores the whole list if another song was started meanwhile', async () => {
    const { player } = setUp()
    let deliver!: (ids: string[]) => void
    const allIds = () => new Promise<string[]>((resolve) => (deliver = resolve))

    const first = player.playList(songs(1, 2), '1', 'My Library', allIds)
    player.playList(songs(5, 6), '5', 'Collection')
    deliver(['1', '2', '3'])
    await first

    expect(order(player)).toEqual(['5', '6'])
  })

  it('fetches details of queued songs it has not seen', async () => {
    const asked: string[] = []
    stubServer((_method, url) => {
      asked.push(url)
      return Response.json({ tracks: [apiTrack(3), apiTrack(4)] })
    })
    const { player } = setUp()

    await player.playList(songs(1, 2), '2', 'My Library', async () => ['1', '2', '3', '4'])
    await vi.waitFor(() => expect(player.songs.get('4')?.title).toBe('Song 4'))

    expect(asked).toEqual(['/api/tracks?ids=3&ids=4'])
  })
})

describe('player store: counting plays', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('counts a play at the end and shows it in the list', async () => {
    const posted: string[] = []
    stubServer((method, url) => {
      if (method === 'POST') {
        posted.push(url)
        return Response.json({ plays: 4, last_played: '2026-12-11T10:00:00' })
      }
      return Response.json({ total: 1, total_albums: 1, total_seconds: 252, tracks: [apiTrack(7)] })
    })
    const library = useLibraryStore()
    await library.load()
    const { audio, player } = setUp()
    player.playList(songs(7), '7', 'My Library')

    audio.finish()
    await vi.waitFor(() => expect(library.rows[0]!.plays).toBe(4))

    expect(posted).toEqual(['/api/library/7/plays'])
    expect(player.playing).toBe(false)
    expect(player.elapsed).toBe(0)
  })

  it('a song outside my Library is not counted, quietly', async () => {
    stubServer((method) =>
      method === 'POST'
        ? Response.json({ detail: 'Not in your Library.' }, { status: 404 })
        : Response.json({ tracks: [] }),
    )
    const { audio, player } = setUp()
    player.playList(songs(7, 8), '7', 'Collection')

    audio.finish()

    expect(player.current?.id).toBe('8')
    expect(player.error).toBeNull()
  })
})
