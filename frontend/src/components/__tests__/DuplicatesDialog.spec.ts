import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import DuplicatesDialog from '../DuplicatesDialog.vue'

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

const buttons = (wrapper: ReturnType<typeof mount>) =>
  wrapper.findAll('button').map((b) => b.text())

describe('DuplicatesDialog', () => {
  it('asks about one song already in the Playlist', async () => {
    const wrapper = mount(DuplicatesDialog, {
      props: { question: { playlist: 'Mix', repeats: ['Walk of Life'], songs: 1 } },
    })

    expect(wrapper.get('h2').text()).toBe('“Walk of Life” is already in “Mix”')
    expect(buttons(wrapper)).toEqual(['Cancel', 'Add it anyway'])
    await wrapper.findAll('button')[1]!.trigger('click')
    expect(wrapper.emitted('answer')).toEqual([['add']])
  })

  it('offers adding only the new songs when some are new', async () => {
    const wrapper = mount(DuplicatesDialog, {
      props: { question: { playlist: 'Mix', repeats: ['Walk of Life', 'Ride'], songs: 5 } },
    })

    expect(wrapper.get('h2').text()).toBe('2 songs are already in “Mix”')
    expect(wrapper.text()).toContain('The other 3 songs aren’t.')
    expect(buttons(wrapper)).toEqual(['Cancel', 'Add only the 3 new songs', 'Add them anyway'])
    await wrapper.findAll('button')[1]!.trigger('click')
    expect(wrapper.emitted('answer')).toEqual([['skip']])
  })
})
