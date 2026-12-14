import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import ImportView from '../ImportView.vue'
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
  await button('Discard…', '[role="toolbar"]').trigger('click')
  expect(page.get('dialog').text()).toContain('Discard 1 song and its file?')
  await button('Cancel', 'dialog').trigger('click')
  expect(page.find('dialog').exists()).toBe(false)
  expect(discarded).toEqual([])

  await button('Discard…', '[role="toolbar"]').trigger('click')
  await button('Discard', 'dialog').trigger('click')
  await flushPromises()
  expect(page.find('dialog').exists()).toBe(false)
  expect(discarded).toEqual([{ track_ids: [7] }])
})
