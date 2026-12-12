import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import DeleteSongsDialog from '../DeleteSongsDialog.vue'

// jsdom has no modal dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true
}

describe('DeleteSongsDialog', () => {
  it('names whose Libraries and Playlists lose the songs', async () => {
    const wrapper = mount(DeleteSongsDialog, {
      props: {
        what: 'Brothers in Arms',
        preview: {
          songs: 9,
          members: [
            { username: 'mette', songs: 1, playlists: 0 },
            { username: 'michael', songs: 9, playlists: 2 },
          ],
        },
      },
    })

    expect(wrapper.get('h2').text()).toBe('Delete Brothers in Arms from the Collection?')
    expect(wrapper.findAll('li').map((li) => li.text())).toEqual([
      'mette: 1 song',
      'michael: 9 songs, in 2 Playlists',
    ])
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Delete 9 songs')!
      .trigger('click')
    expect(wrapper.emitted('confirm')).toHaveLength(1)
  })

  it("says so when the song isn't in anyone's Library", () => {
    const wrapper = mount(DeleteSongsDialog, {
      props: { what: '“Ride”', preview: { songs: 1, members: [] } },
    })

    expect(wrapper.text()).toContain("It isn't in anyone's Library.")
    expect(wrapper.text()).toContain('Delete 1 song')
  })
})
