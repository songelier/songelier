import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import TagEditor from '../TagEditor.vue'
import { useFeaturesStore } from '@/stores/features'
import type { Tags } from '@/stores/inbox'
import { stubServer } from '@/stores/__tests__/fakeServer'

const rent: Tags & { id: number } = {
  id: 1,
  title: 'Rent',
  artist: 'Pet Shop Boys',
  album: 'Actually',
  album_artist: 'Pet Shop Boys',
  genre: 'Pop',
  year: 1987,
  track_number: 2,
  track_count: 10,
  disc_number: 1,
  disc_count: 1,
  compilation: false,
}
const sin: Tags & { id: number } = {
  ...rent,
  id: 2,
  title: "It's a Sin",
  track_number: 1,
  genre: 'Synth-pop',
}

function render(songs: (Tags & { id: number })[]) {
  return mount(TagEditor, { props: { songs }, attachTo: document.body })
}

function field(wrapper: ReturnType<typeof render>, label: string) {
  const input = wrapper
    .findAll('label')
    .find((l) => l.text().trim() === label)
    ?.find('input')
  return input ?? wrapper.get(`input[aria-label="${label}"]`)
}

describe('TagEditor', () => {
  // jsdom has no modal dialogs.
  beforeAll(() => {
    HTMLDialogElement.prototype.showModal = function () {
      this.open = true
    }
    URL.createObjectURL = () => 'blob:cover'
    URL.revokeObjectURL = () => {}
  })
  beforeEach(() => setActivePinia(createPinia()))

  it('fills in one song and saves only what changed', async () => {
    const wrapper = render([rent])

    expect((field(wrapper, 'Title').element as HTMLInputElement).value).toBe('Rent')
    await field(wrapper, 'Album').setValue('Actually (Further Listening)')
    await field(wrapper, 'Year').setValue('')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('save')).toEqual([
      [{ album: 'Actually (Further Listening)', year: null }, null],
    ])
  })

  it('shows where several songs differ, and leaves those fields alone', async () => {
    const wrapper = render([rent, sin])

    expect(wrapper.text()).not.toContain('Title')
    expect(field(wrapper, 'Genre').attributes('placeholder')).toBe('Mixed')
    expect((field(wrapper, 'Album').element as HTMLInputElement).value).toBe('Actually')
    await field(wrapper, 'Disc count').setValue('2')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('save')).toEqual([[{ disc_count: 2 }, null]])
  })

  it('says what is wrong with a number instead of saving', async () => {
    const wrapper = render([rent])

    await field(wrapper, 'Year').setValue('87')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('save')).toBeUndefined()
    expect(wrapper.get('[role=alert]').text()).toBe('The year is four digits, like 1985.')
  })

  it('closes without saving when nothing changed', async () => {
    const wrapper = render([rent])

    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('save')).toBeUndefined()
    expect(wrapper.emitted('close')).toHaveLength(1)
  })

  it('saves a new cover for all the songs, and only JPEG or PNG', async () => {
    const wrapper = render([rent, sin])
    const input = wrapper.get('input[type=file]')
    function choose(file: File) {
      Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
      return input.trigger('change')
    }

    await choose(new File(['GIF89a'], 'cover.gif', { type: 'image/gif' }))
    expect(wrapper.get('[role=alert]').text()).toBe('Choose a JPEG or PNG image.')

    const cover = new File(['jpeg'], 'cover.jpg', { type: 'image/jpeg' })
    await choose(cover)
    expect(wrapper.text()).toContain('The new cover goes on all 2 songs.')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('save')).toEqual([[{}, cover]])
  })

  it('stays open when the cover picker is cancelled, and closes on Esc', async () => {
    const wrapper = render([rent])

    // A dismissed file picker sends a cancel event that bubbles to the dialog.
    wrapper
      .get('input[type=file]')
      .element.dispatchEvent(new Event('cancel', { bubbles: true, cancelable: true }))
    expect(wrapper.emitted('close')).toBeUndefined()

    wrapper.get('dialog').element.dispatchEvent(new Event('cancel', { cancelable: true }))
    expect(wrapper.emitted('close')).toHaveLength(1)
  })

  it('finds a cover by the Album as the form has it, and saves the one picked', async () => {
    const server = stubServer((_, url) =>
      url === '/api/covers/search'
        ? Response.json({ covers: [{ id: 'a', width: 1200, height: 1200 }] })
        : new Response('jpg', { headers: { 'Content-Type': 'image/jpeg' } }),
    )
    const wrapper = render([rent, sin])
    await field(wrapper, 'Album artist').setValue('PSB')

    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Find cover…')!
      .trigger('click')
    await flushPromises()
    expect(JSON.parse(server.mock.calls[0]![1]!.body as string)).toEqual({
      artist: 'PSB',
      album: 'Actually',
    })
    await wrapper.get('[aria-label^="Use this cover"]').trigger('click')
    await flushPromises()

    expect(wrapper.find('[aria-label="Find a cover"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('The new cover goes on all 2 songs.')
    await wrapper.get('form').trigger('submit')
    const [[changes, cover]] = wrapper.emitted('save') as [[unknown, File]]
    expect(changes).toEqual({ album_artist: 'PSB' })
    expect(cover.type).toBe('image/jpeg')
    vi.unstubAllGlobals()
  })

  it('opens on finding a cover, without an artist for a Compilation', async () => {
    const server = stubServer(() => Response.json({ covers: [] }))
    mount(TagEditor, {
      props: { songs: [{ ...rent, compilation: true }], findCover: true },
      attachTo: document.body,
    })
    await flushPromises()

    expect(JSON.parse(server.mock.calls[0]![1]!.body as string)).toEqual({
      artist: null,
      album: 'Actually',
    })
    vi.unstubAllGlobals()
  })
  it('neither offers nor opens a cover search when the server has it off', async () => {
    useFeaturesStore().coverSearch = false
    const server = stubServer(() => Response.json({ covers: [] }))
    const wrapper = mount(TagEditor, {
      props: { songs: [rent], findCover: true },
      attachTo: document.body,
    })
    await flushPromises()

    expect(wrapper.findAll('button').some((b) => b.text() === 'Find cover…')).toBe(false)
    expect(wrapper.find('[aria-label="Find a cover"]').exists()).toBe(false)
    expect(server).not.toHaveBeenCalled()
    wrapper.unmount()
    vi.unstubAllGlobals()
  })
})
