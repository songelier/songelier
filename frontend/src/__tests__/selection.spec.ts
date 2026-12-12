import { describe, expect, it } from 'vitest'

import { useSelection } from '../selection'

const ids = ['a', 'b', 'c', 'd', 'e']
const click = { toggle: false, range: false }
const cmd = { toggle: true, range: false }
const shift = { toggle: false, range: true }

function selected(s: ReturnType<typeof useSelection>) {
  return [...s.selected.value].sort()
}

describe('selection', () => {
  it('a click selects only that row', () => {
    const s = useSelection(() => ids)
    s.select('b', click)
    s.select('d', click)
    expect(selected(s)).toEqual(['d'])
  })

  it('cmd-click adds and removes rows', () => {
    const s = useSelection(() => ids)
    s.select('a', click)
    s.select('c', cmd)
    s.select('e', cmd)
    s.select('a', cmd)
    expect(selected(s)).toEqual(['c', 'e'])
  })

  it('shift-click selects a range from the last click, either way', () => {
    const s = useSelection(() => ids)
    s.select('d', click)
    s.select('b', shift)
    expect(selected(s)).toEqual(['b', 'c', 'd'])
    s.select('e', shift)
    expect(selected(s)).toEqual(['d', 'e'])
  })

  it('cmd-shift-click adds a range to the selection', () => {
    const s = useSelection(() => ids)
    s.select('a', click)
    s.select('d', cmd)
    s.select('e', { toggle: true, range: true })
    expect(selected(s)).toEqual(['a', 'd', 'e'])
  })

  it('shift-click without an earlier click selects just that row', () => {
    const s = useSelection(() => ids)
    s.select('c', shift)
    expect(selected(s)).toEqual(['c'])
  })

  it('clears', () => {
    const s = useSelection(() => ids)
    s.select('c', click)
    s.clear()
    expect(selected(s)).toEqual([])
  })
})
