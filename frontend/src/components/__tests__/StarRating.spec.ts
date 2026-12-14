import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import StarRating from '../StarRating.vue'

function setUp(value: number) {
  const rating = mount(StarRating, { props: { value, editable: true } })
  const star = (n: number) => rating.findAll('svg')[n - 1]!
  const lit = () => rating.findAll('.star-on').length
  /** Point at a star, with what the browser sends along for old pages. */
  const pointAt = async (n: number, pointerType: string) => {
    await star(n).trigger('pointerenter', { pointerType })
    await star(n).trigger('mouseenter')
  }
  return { rating, star, lit, pointAt }
}

describe('StarRating', () => {
  it('previews the rating a mouse points at', async () => {
    const { rating, lit, pointAt } = setUp(2)

    await pointAt(4, 'mouse')
    expect(lit()).toBe(4)
    await rating.trigger('pointerleave')
    await rating.trigger('mouseleave')
    expect(lit()).toBe(2)
  })

  it('shows the rating itself after a tap, which never says it left', async () => {
    const { rating, star, lit, pointAt } = setUp(0)

    await pointAt(4, 'touch')
    await star(4).trigger('click')
    expect(rating.emitted('rate')).toEqual([[4]])
    await rating.setProps({ value: 4 })
    expect(lit()).toBe(4)

    // The next song isn't rated.
    await rating.setProps({ value: 0 })
    expect(lit()).toBe(0)
  })
})
