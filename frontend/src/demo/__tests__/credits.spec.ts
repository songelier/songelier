import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

import CreditsDialog from '@/demo/CreditsDialog.vue'
import { credits, creditsOpen, SEEN, showCredits } from '@/demo/credits'
import { stubServer } from '@/stores/__tests__/fakeServer'

// jsdom has no dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

const albums = [
  {
    album: 'Night Swim',
    artist: 'The Example Band',
    year: 2012,
    licence: { name: 'CC BY 4.0', url: 'https://creativecommons.org/licenses/by/4.0/' },
    source: 'https://example.org/night-swim',
    also: [{ text: 'Cover photograph by A. Example', url: 'https://example.org/photo' }],
  },
  {
    album: 'Morning',
    artist: 'Example Duo',
    licence: { name: 'CC0 1.0', url: 'https://creativecommons.org/publicdomain/zero/1.0/' },
    source: 'https://example.org/morning',
  },
]

async function visit() {
  const dialog = mount(CreditsDialog, { attachTo: document.body })
  await flushPromises()
  return dialog
}

describe('the music credits', () => {
  let answer: () => Response

  beforeEach(() => {
    localStorage.clear()
    credits.value = null
    creditsOpen.value = false
    answer = () => Response.json({ albums })
    stubServer(() => answer())
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows on the first visit, and not once closed', async () => {
    const first = await visit()
    expect(first.get('h2').text()).toBe('Thank you to the artists')

    await first
      .findAll('button')
      .find((b) => b.text() === 'Close')!
      .trigger('click')
    expect(first.find('dialog').exists()).toBe(false)
    expect(localStorage.getItem(SEEN)).toBe('yes')
    first.unmount()

    const again = await visit()
    expect(again.find('dialog').exists()).toBe(false)
  })

  it('lists each Album with its artist, licence and where it comes from', async () => {
    const dialog = await visit()

    const [night, morning] = dialog.findAll('li')
    expect(night!.text()).toContain('The Example Band, 2012')
    const links = night!.findAll('a').map((a) => [a.text(), a.attributes('href')])
    expect(links).toEqual([
      ['Night Swim', 'https://example.org/night-swim'],
      ['CC BY 4.0', 'https://creativecommons.org/licenses/by/4.0/'],
      ['Cover photograph by A. Example', 'https://example.org/photo'],
    ])
    expect(morning!.text()).toContain('Example Duo')
    expect(morning!.text()).toContain('CC0 1.0')
  })

  it('waits for another visit when the credits can not be had', async () => {
    answer = () => new Response(null, { status: 404 })
    const dialog = await visit()

    expect(dialog.find('dialog').exists()).toBe(false)
    expect(localStorage.getItem(SEEN)).toBeNull()
  })

  it('opens from the link at any time, and says so if the credits fail', async () => {
    localStorage.setItem(SEEN, 'yes')
    answer = () => new Response(null, { status: 502 })
    const dialog = await visit()
    expect(dialog.find('dialog').exists()).toBe(false)

    await showCredits()
    await flushPromises()
    expect(dialog.get('[role="alert"]').text()).toContain("The credits can't be loaded")

    answer = () => Response.json({ albums })
    await showCredits()
    await flushPromises()
    expect(dialog.findAll('li')).toHaveLength(2)
  })
})
