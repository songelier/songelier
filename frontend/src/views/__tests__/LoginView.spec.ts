import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import LoginView from '../LoginView.vue'

describe('LoginView', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it("shows the app's name and tagline above the login form", async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/', component: LoginView }],
    })
    await router.push('/')
    const wrapper = mount(LoginView, { global: { plugins: [router] } })

    expect(wrapper.get('h1').text()).toBe('Songelier')
    expect(wrapper.get('header').text()).toContain('Music without Noise')
    expect(wrapper.get('form h2').text()).toBe('Log in')
  })
})
