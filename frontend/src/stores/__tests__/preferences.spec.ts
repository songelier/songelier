import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { usePreferencesStore } from '../preferences'
import { useSessionStore } from '../session'
import { stubServer } from './fakeServer'

function logIn(preferences: Record<string, unknown> = {}) {
  useSessionStore().member = {
    username: 'michael',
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

    expect(preferences.columns('library', 'wide')).toEqual([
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

  it('shows a choice at once and saves it, by list and size class', async () => {
    const server = stubServer(() => Response.json({}))
    logIn({ columns: { 'collection.wide': ['title', 'album'] } })
    const preferences = usePreferencesStore()

    preferences.setColumns('library', 'narrow', ['title', 'track_number'])

    expect(preferences.columns('library', 'narrow')).toEqual(['title', 'track_number'])
    expect(preferences.columns('library', 'wide')).toHaveLength(6)
    const [url, init] = server.mock.calls[0]!
    expect(url).toBe('/api/me/preferences')
    expect(JSON.parse(init!.body as string)).toEqual({
      columns: {
        'collection.wide': ['title', 'album'],
        'library.narrow': ['title', 'track_number'],
      },
    })
  })

  it('goes back to the default columns on reset, and keeps Name whatever was saved', () => {
    stubServer(() => Response.json({}))
    logIn({ columns: { 'playlists.wide': ['artist'] } })
    const preferences = usePreferencesStore()

    expect(preferences.columns('playlists', 'wide')).toEqual(['title', 'artist'])
    preferences.setColumns('playlists', 'wide', null)
    expect(preferences.columns('playlists', 'wide')).toHaveLength(6)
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

  it('resets the views to the defaults, keeping anything else', async () => {
    const server = stubServer(() => Response.json({ other: 1 }))
    logIn({ view: 'albums', columns: { 'library.wide': ['title'] }, other: 1 })
    const preferences = usePreferencesStore()

    expect(await preferences.resetViews()).toBeNull()

    expect(server.mock.lastCall![0]).toBe('/api/me/preferences/reset-views')
    expect(preferences.view).toBe('songs')
    expect(preferences.columns('library', 'wide')).toContain('artist')
    expect(useSessionStore().member!.preferences).toEqual({ other: 1 })
  })
})
