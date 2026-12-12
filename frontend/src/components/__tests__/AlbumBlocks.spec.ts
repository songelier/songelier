import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

import AlbumBlocks from '../AlbumBlocks.vue'
import type { SongRow } from '@/music'
import type { Scope } from '@/stores/browse'

const router = createRouter({
  history: createMemoryHistory(),
  // The pages Album blocks link to.
  routes: ['library', 'collection'].flatMap((scope) => [
    { path: `/${scope}/albums/:album`, name: `${scope}-album`, component: { template: '<div />' } },
    {
      path: `/${scope}/artists/:artist`,
      name: `${scope}-artist`,
      component: { template: '<div />' },
    },
  ]),
})

function song(id: number, inLibrary: boolean): SongRow {
  return {
    id: String(id),
    title: `Song ${id}`,
    artist: 'Dire Straits',
    album: 'Brothers in Arms',
    albumKey: 'brothers in arms\u001fdire straits',
    albumArtist: 'Dire Straits',
    trackNumber: id,
    seconds: 200,
    rating: 0,
    plays: 0,
    inLibrary,
  }
}

function render(scope: Scope, songs: SongRow[], canDelete = false) {
  return mount(AlbumBlocks, {
    props: { songs, scope, canDelete },
    global: { plugins: [router] },
  })
}

async function menu(wrapper: ReturnType<typeof render>) {
  await wrapper.get('button[aria-label="More for Brothers in Arms"]').trigger('click')
  return wrapper.findAll('[role="menuitem"]').map((item) => item.text())
}

const add = 'button[aria-label="Add Brothers in Arms to my Library"]'

describe('AlbumBlocks', () => {
  it('adds a whole Album from the Collection with one click', async () => {
    const wrapper = render('collection', [song(1, false), song(2, false)])

    await wrapper.get(add).trigger('click')

    expect(wrapper.emitted('addAlbum')).toEqual([['brothers in arms\u001fdire straits']])
  })

  it('adds the rest when some of it is in my Library already', () => {
    const wrapper = render('collection', [song(1, true), song(2, false)])

    expect(wrapper.get(add).attributes('title')).toBe('Add the 1 song not in my Library yet')
  })

  it('shows a ✓ instead once all of it is in my Library', () => {
    const wrapper = render('collection', [song(1, true), song(2, true)])

    expect(wrapper.find(add).exists()).toBe(false)
    expect(wrapper.get('[aria-label="Brothers in Arms is in my Library"]').element.tagName).toBe(
      'SPAN',
    )
  })

  it('has no "+" in My Library', () => {
    const wrapper = render('library', [song(1, true)])

    expect(wrapper.find(add).exists()).toBe(false)
    expect(wrapper.find('[aria-label$="is in my Library"]').exists()).toBe(false)
  })

  it('offers deleting the Album to Admins in the Collection only', async () => {
    const admin = render('collection', [song(1, true)], true)
    expect(await menu(admin)).toContain('Delete Album from the Collection…')

    await admin
      .findAll('[role="menuitem"]')
      .find((item) => item.text() === 'Delete Album from the Collection…')!
      .trigger('click')
    expect(admin.emitted('deleteAlbum')).toEqual([['brothers in arms\u001fdire straits']])

    expect(await menu(render('collection', [song(1, true)]))).not.toContain(
      'Delete Album from the Collection…',
    )
  })
})
