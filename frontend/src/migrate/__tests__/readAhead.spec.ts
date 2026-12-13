import { describe, expect, it } from 'vitest'

import { readAhead } from '../readAhead'

describe('reading ahead', () => {
  it('gives the same bytes in far fewer reads', async () => {
    const bytes = Uint8Array.from({ length: 300_000 }, (_, i) => i % 251)
    const file = new Blob([bytes])
    let reads = 0
    const slice = file.slice.bind(file)
    file.slice = (...range) => {
      reads++
      return slice(...range)
    }
    const ahead = readAhead(file)
    const read = async (start: number, end: number) =>
      new Uint8Array(await ahead.slice(start, end).arrayBuffer())

    for (let at = 0; at < 400; at += 4) {
      expect(await read(at, at + 4)).toEqual(bytes.slice(at, at + 4))
    }
    expect(reads).toBe(1)

    // Longer than a piece, across two, and past the end.
    expect(await read(10, 200_000)).toEqual(bytes.slice(10, 200_000))
    expect(await read(131_000, 132_000)).toEqual(bytes.slice(131_000, 132_000))
    expect(await read(299_990, 300_100)).toEqual(bytes.slice(299_990))
    expect(ahead.size).toBe(300_000)
  })
})
