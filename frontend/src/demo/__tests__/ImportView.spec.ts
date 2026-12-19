import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import DemoImportView from '@/demo/ImportView.vue'
import { stubServer } from '@/stores/__tests__/fakeServer'

const song = { id: 7, title: 'Ride', seconds: 180, source_name: 'ride.mp3', warnings: [] }
const album = { album: 'Night', artist: 'The Owls', warnings: ['No year'], tracks: [song] }

async function open(albums: unknown[]) {
  stubServer(() => Response.json({ count: albums.length, albums }))
  const page = mount(DemoImportView)
  await flushPromises()
  return page
}

describe('the Import page in the demo', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('explains how music gets in, in place of the drop zone', async () => {
    const page = await open([])

    expect(page.find('input[type="file"]').exists()).toBe(false)
    expect(page.text()).not.toContain('Drop songs or a zip here')
    expect(page.get('h2').text()).toBe('How music gets in')
    expect(page.findAll('h3').map((h) => h.text())).toEqual([
      'Import, for everyone in the family',
      'Migration, for an Admin',
    ])
    expect(page.text()).toContain("John Doe's Inbox starts with a few Albums")
  })

  it('keeps to one line while the Inbox has songs, which work as usual', async () => {
    const page = await open([album])

    expect(page.find('input[type="file"]').exists()).toBe(false)
    expect(page.text()).toContain('Adding music is left out of the demo.')
    expect(page.find('h3').exists()).toBe(false)
    expect(page.get('tbody').text()).toContain('Ride')

    await page
      .findAll('button')
      .find((b) => b.text() === 'How music gets in')!
      .trigger('click')

    expect(page.findAll('h3')).toHaveLength(2)
    expect(page.text()).toContain('The Albums below came in with mistakes')
  })
})
