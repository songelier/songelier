import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { describeJob, POLL_MS, useJobsStore, type Job } from '../jobs'
import { stubServer } from './fakeServer'

function job(id: number, status: Job['status'], done = 0, total = 0): Job {
  return { id, kind: 'import', status, done, total, result: null, error: null }
}

describe('jobs store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('follows a job until it finishes, then stops asking', async () => {
    const asked: string[] = []
    const answers = [job(5, 'running', 1, 3), job(5, 'done', 3, 3)]
    stubServer((_method, url) => {
      asked.push(url)
      return Response.json(answers.shift())
    })
    const jobs = useJobsStore()

    jobs.follow(job(5, 'queued'))
    expect(jobs.active).toHaveLength(1)
    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(jobs.active[0]?.done).toBe(1)
    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(jobs.active).toEqual([])
    expect(jobs.jobs[0]?.status).toBe('done')

    await vi.advanceTimersByTimeAsync(5 * POLL_MS)
    expect(asked).toEqual(['/api/jobs/5', '/api/jobs/5'])
  })

  it('picks up jobs already running on the server', async () => {
    stubServer((_method, url) =>
      Response.json(
        url === '/api/jobs?active=true'
          ? { jobs: [job(7, 'running', 3, 9)] }
          : job(7, 'done', 9, 9),
      ),
    )
    const jobs = useJobsStore()

    await jobs.resume()
    expect(jobs.active.map((j) => j.id)).toEqual([7])
    await vi.advanceTimersByTimeAsync(POLL_MS)
    expect(jobs.active).toEqual([])
  })

  it("forgets the previous Member's jobs on reset", async () => {
    stubServer(() => Response.json(job(5, 'running', 2, 3)))
    const jobs = useJobsStore()

    jobs.follow(job(5, 'running', 1, 3))
    jobs.reset()
    await vi.advanceTimersByTimeAsync(POLL_MS)

    expect(jobs.jobs).toEqual([])
  })

  it('says what an Import is doing', () => {
    expect(describeJob(job(1, 'queued'))).toBe('Waiting to start an Import')
    expect(describeJob(job(1, 'running'))).toBe('Unpacking')
    expect(describeJob(job(1, 'running', 17, 40))).toBe('Importing 18 of 40 songs')
    expect(describeJob(job(1, 'running', 40, 40))).toBe('Importing 40 of 40 songs')
  })

  it('says how far adding to the Collection is', () => {
    const adding = { kind: 'add_to_collection' }
    expect(describeJob({ ...job(1, 'queued'), ...adding })).toBe(
      'Waiting to add songs to the Collection',
    )
    expect(describeJob({ ...job(1, 'running', 2, 12), ...adding })).toBe(
      'Adding 3 of 12 songs to the Collection',
    )
  })
})
