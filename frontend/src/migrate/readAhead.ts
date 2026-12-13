// Reading a song's tags takes a hundred small reads, some of 4 bytes. Chrome
// opens the file anew for each, which takes most of the time on a network
// disk. So a larger piece is read at once, and the small reads come from that.

/** Covers are the largest of what is read, and mostly fit. */
const AHEAD = 128 * 1024

/** The file for `parseBlob`, which only uses these parts of it. */
export function readAhead(file: Blob): Blob {
  const pieces: { start: number; end: number; data: ArrayBuffer }[] = []

  async function read(start: number, end: number): Promise<ArrayBuffer> {
    let piece = pieces.find((p) => p.start <= start && end <= p.end)
    if (!piece) {
      const stop = Math.min(file.size, Math.max(end, start + AHEAD))
      piece = { start, end: stop, data: await file.slice(start, stop).arrayBuffer() }
      pieces.push(piece)
    }
    return piece.data.slice(start - piece.start, end - piece.start)
  }

  return {
    size: file.size,
    type: file.type,
    slice: (start = 0, end = file.size) => ({
      arrayBuffer: () => read(start, Math.min(end, file.size)),
    }),
  } as Blob
}
