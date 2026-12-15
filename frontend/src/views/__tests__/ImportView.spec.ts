import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import ImportView from '../ImportView.vue'
import { usePlayerStore } from '@/stores/player'
import { useSessionStore } from '@/stores/session'
import { stubServer } from '@/stores/__tests__/fakeServer'

const song = { id: 7, title: 'Ride', seconds: 180, source_name: 'ride.mp3', warnings: [] }

// jsdom has no dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => vi.unstubAllGlobals())

it('asks before the selected songs are discarded, as their files are deleted', async () => {
  const discarded: unknown[] = []
  stubServer((_method, url, body) => {
    if (url === '/api/inbox/discard') discarded.push(body)
    const album = { album: 'Night', artist: 'The Owls', warnings: [], tracks: [song] }
    return Response.json({ count: 1, albums: [album] })
  })
  const page = mount(ImportView)
  await flushPromises()
  const button = (name: string, within = '') =>
    page.findAll(`${within} button`).find((b) => b.text() === name)!

  await page.get('tbody tr').trigger('click')
  await page.get('button[aria-label="Discard the selected songs"]').trigger('click')
  expect(page.get('dialog').text()).toContain('Discard 1 song and its file?')
  await button('Cancel', 'dialog').trigger('click')
  expect(page.find('dialog').exists()).toBe(false)
  expect(discarded).toEqual([])

  await page.get('button[aria-label="Discard the selected songs"]').trigger('click')
  await button('Discard', 'dialog').trigger('click')
  await flushPromises()
  expect(page.find('dialog').exists()).toBe(false)
  expect(discarded).toEqual([{ track_ids: [7] }])
})

it('shows the Inbox as one list, where a split compilation is selected at once', async () => {
  const track = (id: number, title: string, artist: string, track_number: number) => ({
    ...song,
    id,
    title,
    artist,
    track_number,
    album: 'Summer Hits',
  })
  const albums = [
    { artist: 'Abba', tracks: [track(1, 'Second', 'Abba', 2)] },
    { artist: 'Cher', tracks: [track(2, 'Other', 'Cher', 1)].map((t) => ({ ...t, album: 'It' })) },
    { artist: 'Wham!', tracks: [track(3, 'First', 'Wham!', 1), track(4, 'Third', 'Wham!', 3)] },
  ].map((a) => ({ ...a, album: a.tracks[0]!.album, warnings: [] }))
  const saved: unknown[] = []
  stubServer((_method, url, body) => {
    if (url === '/api/me/preferences') saved.push(body)
    return Response.json({ count: 4, albums })
  })
  useSessionStore().member = { username: 'michael', preferences: {} } as never
  const page = mount(ImportView)
  await flushPromises()
  const titles = () => page.findAll('tbody .title').map((t) => t.text())
  const press = (name: string) =>
    page
      .findAll('button')
      .find((b) => b.text().startsWith(name))!
      .trigger('click')

  expect(page.findAll('article')).toHaveLength(3)
  await press('Songs')
  expect(page.findAll('article')).toHaveLength(0)
  expect(saved).toEqual([{ inbox_view: 'songs' }])
  expect(titles()).toEqual(['Other', 'First', 'Second', 'Third'])

  // Shift selects in the order shown, not the order of the Albums.
  const rows = page.findAll('tbody tr')
  await rows[1]!.trigger('click')
  await rows[3]!.trigger('click', { shiftKey: true })
  await page.get('button[aria-label="Edit the selected songs"]').trigger('click')
  expect(page.get('dialog').text()).toContain('3 songs')
  await press('Cancel')

  await press('Name')
  expect(titles()).toEqual(['First', 'Other', 'Second', 'Third'])
  await press('Name')
  expect(titles()).toEqual(['Third', 'Second', 'Other', 'First'])

  // The selection is still there among the Albums.
  await press('Albums')
  expect(page.findAll('article')).toHaveLength(3)
  expect(page.findAll('tr.selected')).toHaveLength(3)
})

it('plays an Album or the selected songs from the Inbox, and stops a song once discarded', async () => {
  const untitled = { ...song, id: 8, title: '', source_name: 'track 2.mp3' }
  const album = { album: 'Night', artist: 'The Owls', warnings: [], tracks: [song, untitled] }
  let albums = [album]
  stubServer((_method, url) => {
    if (url === '/api/inbox/discard') albums = []
    return Response.json({ count: albums.length * 2, albums })
  })
  const player = usePlayerStore()
  const page = mount(ImportView)
  await flushPromises()

  await page.get('button[aria-label="Play Night"]').trigger('click')
  expect(player.queue.map((e) => e.id)).toEqual(['7', '8'])
  expect(player.source).toBe('Night')
  expect(player.current).toMatchObject({ title: 'Ride', inInbox: true })

  await page.findAll('tbody tr')[1]!.trigger('click')
  await page.get('button[aria-label="Play the selected songs"]').trigger('click')
  expect(player.queue.map((e) => e.id)).toEqual(['8'])
  expect(player.current?.title).toBe('track 2.mp3')
  expect(player.source).toBe('Inbox')

  await page.get('button[aria-label="Discard Night"]').trigger('click')
  await page
    .findAll('button')
    .find((b) => b.text() === 'Discard')!
    .trigger('click')
  await flushPromises()
  expect(player.queue).toEqual([])
})
