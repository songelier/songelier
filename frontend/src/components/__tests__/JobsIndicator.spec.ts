import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import JobsIndicator from '../JobsIndicator.vue'
import { useJobsStore, type Job } from '@/stores/jobs'

function job(id: number, status: Job['status'], done = 0, total = 0): Job {
  return { id, kind: 'import', status, done, total, result: null, error: null }
}

const router = createRouter({
  history: createMemoryHistory(),
  routes: [{ path: '/import', name: 'import', component: { template: '<div />' } }],
})

describe('JobsIndicator', () => {
  beforeEach(() => setActivePinia(createPinia()))

  function render() {
    return mount(JobsIndicator, { global: { plugins: [router] } })
  }

  it('shows nothing when no job is running', () => {
    useJobsStore().jobs = [job(1, 'done', 4, 4)]

    expect(render().html()).toBe('<!--v-if-->')
  })

  it('says what is running and links to where it shows', () => {
    useJobsStore().jobs = [job(1, 'done', 4, 4), job(2, 'running', 17, 40)]

    const link = render().get('a')

    expect(link.attributes('aria-label')).toBe('Importing 18 of 40 songs')
    expect(link.attributes('href')).toBe('/import')
    // The ring is 17/40 full.
    const dash = link.findAll('circle')[1]!.attributes('stroke-dasharray')!
    expect(Number(dash.split(' ')[0]) / Number(dash.split(' ')[1])).toBeCloseTo(17 / 40)
  })
})
