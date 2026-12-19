import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { defaultColumns } from '@/columns'
import { usePreferencesStore } from '../preferences'
import { useSessionStore } from '../session'
import { stubServer } from './fakeServer'

function logIn(preferences: Record<string, unknown> = {}) {
  useSessionStore().member = {
    username: 'miles',
    admin: true,
    color: 'cobalt',
    theme: 'system',
    email: null,
    email_confirmed: false,
    preferences,
  }
}

describe('preferences store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('gives the defaults until a Member chooses', () => {
    logIn()
    const preferences = usePreferencesStore()

    expect(preferences.columns('library')).toEqual([
      'title',
      'seconds',
      'artist',
      'album',
      'rating',
      'plays',
    ])
    expect(preferences.view).toBe('songs')
    expect(preferences.sortOf('library')).toBeUndefined()
  })

  it('shows a choice at once and saves it, by list', async () => {
    const server = stubServer(() => Response.json({}))
    logIn({ columns: { 'collection.wide': ['title', 'album'] } })
    const preferences = usePreferencesStore()

    preferences.setColumns('library', ['title', 'track_number'])

    expect(preferences.columns('library')).toEqual(['title', 'track_number'])
    expect(preferences.columns('playlists')).toHaveLength(6)
    const [url, init] = server.mock.calls[0]!
    expect(url).toBe('/api/me/preferences')
    expect(JSON.parse(init!.body as string)).toEqual({
      columns: {
        'collection.wide': ['title', 'album'],
        'library.wide': ['title', 'track_number'],
      },
    })
  })

  it('goes back to the default columns on reset, and keeps Name whatever was saved', () => {
    stubServer(() => Response.json({}))
    logIn({ columns: { 'playlists.wide': ['artist'] } })
    const preferences = usePreferencesStore()

    expect(preferences.columns('playlists')).toEqual(['title', 'artist'])
    preferences.setColumns('playlists', null)
    expect(preferences.columns('playlists')).toHaveLength(6)
  })

  it('remembers the sort order of each list and the view', () => {
    stubServer(() => Response.json({}))
    logIn()
    const preferences = usePreferencesStore()

    preferences.setSort('collection', { key: 'plays', descending: true })
    preferences.setView('albums')

    expect(preferences.sortOf('collection')).toEqual({ key: 'plays', descending: true })
    expect(preferences.sortOf('library')).toBeUndefined()
    expect(preferences.view).toBe('albums')
    preferences.setView('songs')
    expect(useSessionStore().member!.preferences).toEqual({
      sort: { collection: { key: 'plays', descending: true } },
    })
  })

  it('uses the defaults for whatever has another shape than it saves', () => {
    for (const wrong of [5, 'everything', null, true, [], {}]) {
      logIn({
        view: wrong,
        inbox_view: wrong,
        columns: { 'library.wide': wrong, 'collection.wide': [wrong, 'nonsense', 'constructor'] },
        sort: { library: wrong, collection: { key: wrong, descending: false } },
      })
      const preferences = usePreferencesStore()

      expect(preferences.view).toBe('songs')
      expect(preferences.inboxView).toBe('albums')
      expect(preferences.columns('library')).toEqual(defaultColumns('library'))
      expect(preferences.columns('collection')).toEqual(defaultColumns('collection'))
      expect(preferences.sortOf('library')).toBeUndefined()
      expect(preferences.sortOf('collection')).toBeUndefined()
    }
    for (const wrong of [5, 'x', null, [['title']]]) {
      logIn({ columns: wrong, sort: wrong })
      expect(usePreferencesStore().columns('library')).toEqual(defaultColumns('library'))
      expect(usePreferencesStore().sortOf('library')).toBeUndefined()
    }
    logIn(5 as unknown as Record<string, unknown>)
    expect(usePreferencesStore().view).toBe('songs')
  })

  it('keeps what fits of a list, and saves it put right', () => {
    const server = stubServer(() => Response.json({}))
    // As the server answers: a key such as __proto__ is the stored object's own.
    logIn(
      JSON.parse(`{
        "columns": {
          "library.wide": ["artist", "nonsense", "artist", 7, "album"],
          "collection.wide": "artist",
          "__proto__": ["title"],
          "library.narrow": ["title"]
        },
        "sort": {
          "playlists": { "key": "position", "descending": true },
          "library": { "key": "artist" }
        }
      }`),
    )
    const preferences = usePreferencesStore()

    expect(preferences.columns('library')).toEqual(['title', 'artist', 'album'])
    expect(preferences.sortOf('playlists')).toEqual({ key: 'position', descending: true })
    expect(preferences.sortOf('library')).toBeUndefined()

    preferences.setColumns('playlists', ['title', 'plays'])
    preferences.setSort('collection', { key: 'plays', descending: false })

    const [columns, sort] = server.mock.calls.map(([, init]) => JSON.parse(init!.body as string))
    expect(columns).toEqual({
      columns: { 'library.wide': ['artist', 'album'], 'playlists.wide': ['title', 'plays'] },
    })
    expect(sort).toEqual({
      sort: {
        playlists: { key: 'position', descending: true },
        collection: { key: 'plays', descending: false },
      },
    })
  })

  it('resets the views to the defaults, keeping anything else', async () => {
    const server = stubServer(() => Response.json({ other: 1 }))
    logIn({ view: 'albums', columns: { 'library.wide': ['title'] }, other: 1 })
    const preferences = usePreferencesStore()

    expect(await preferences.resetViews()).toBeNull()

    expect(server.mock.lastCall![0]).toBe('/api/me/preferences/reset-views')
    expect(preferences.view).toBe('songs')
    expect(preferences.columns('library')).toContain('artist')
    expect(useSessionStore().member!.preferences).toEqual({ other: 1 })
  })
})
