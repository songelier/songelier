// Content for the dev style page: real albums by the artists we test with.
// Member names are placeholders.
import type { NowPlaying, SongRow } from '@/music'

function songs(
  album: string,
  artist: string,
  importedBy: string,
  rows: [string, string, number, number, boolean?][],
): SongRow[] {
  return rows.map(([title, time, rating, plays, inLibrary = true]) => {
    const [m, s] = time.split(':').map(Number)
    return {
      id: `${album}/${title}`,
      title,
      artist,
      album,
      seconds: (m ?? 0) * 60 + (s ?? 0),
      rating,
      plays,
      importedBy,
      inLibrary,
    }
  })
}

export const songRows: SongRow[] = [
  ...songs('Brothers in Arms', 'Dire Straits', 'Michael', [
    ['So Far Away', '5:12', 4, 31],
    ['Money for Nothing', '8:26', 5, 58],
    ['Walk of Life', '4:12', 4, 44],
    ['Your Latest Trick', '6:33', 5, 37],
    ['Why Worry', '8:31', 3, 12],
    ['Brothers in Arms', '6:55', 5, 41],
  ]),
  ...songs('Violator', 'Depeche Mode', 'Michael', [
    ['World in My Eyes', '4:26', 4, 22],
    ['Personal Jesus', '4:56', 5, 63],
    ['Enjoy the Silence', '6:12', 5, 71],
    ['Policy of Truth', '4:55', 4, 26],
  ]),
  ...songs('Actually', 'Pet Shop Boys', 'Mette', [
    ['What Have I Done to Deserve This?', '4:18', 5, 9],
    ['Rent', '5:08', 4, 6],
    ['Hit Music', '4:44', 0, 0, false],
    ["It's a Sin", '4:59', 5, 14],
  ]),
  ...songs('The White Room', 'The KLF', 'Ida', [
    ['What Time Is Love?', '5:20', 4, 5],
    ['3 a.m. Eternal', '3:15', 5, 11],
    ['Make It Rain', '6:52', 0, 0, false],
    ['Last Train to Trancentral', '6:33', 5, 8],
  ]),
]

export const albums = [
  { title: 'Brothers in Arms', artist: 'Dire Straits' },
  { title: 'Violator', artist: 'Depeche Mode' },
  { title: 'Actually', artist: 'Pet Shop Boys' },
  { title: 'The White Room', artist: 'The KLF' },
]

export const playlists = ['Kitchen disco', 'Road trip', 'Sunday morning', 'Synth classics'].map(
  (name, i) => ({ id: i + 1, name }),
)

export const nowPlaying: NowPlaying = {
  title: 'Enjoy the Silence',
  artist: 'Depeche Mode',
  album: 'Violator',
  seconds: 372,
  elapsed: 141,
}
