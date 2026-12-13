import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

import MemberRow from '../MemberRow.vue'

function setUp(admin: boolean) {
  const page = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: page },
      { path: '/settings', name: 'settings', component: page },
      { path: '/members', name: 'members', component: page },
    ],
  })
  const wrapper = mount(MemberRow, {
    props: { name: 'michael', admin },
    global: { plugins: [router] },
    attachTo: document.body,
  })
  return { wrapper, router }
}

async function menuItems(wrapper: ReturnType<typeof setUp>['wrapper']) {
  await wrapper.get('button[aria-haspopup="menu"]').trigger('click')
  return wrapper.findAll('[role="menuitem"]')
}

describe('MemberRow', () => {
  it('offers Settings, Members to Admins, and Log out', async () => {
    const { wrapper, router } = setUp(true)

    const items = await menuItems(wrapper)
    expect(items.map((i) => i.text())).toEqual(['Settings', 'Members', 'Migrate music', 'Log out'])

    await items[1]!.trigger('click')
    await router.isReady()
    await new Promise((resolve) => setTimeout(resolve))
    expect(router.currentRoute.value.name).toBe('members')
    wrapper.unmount()
  })

  it('leaves Members out for everyone else, and logs out', async () => {
    const { wrapper } = setUp(false)

    const items = await menuItems(wrapper)
    expect(items.map((i) => i.text())).toEqual(['Settings', 'Log out'])

    await items[1]!.trigger('click')
    expect(wrapper.emitted('logOut')).toHaveLength(1)
    wrapper.unmount()
  })
})
