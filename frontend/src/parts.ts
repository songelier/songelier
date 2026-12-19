// Big selections, sent in parts: the server takes at most so many songs in one
// request (#61), so a selection such as everything in a big Collection goes in
// as many requests as it takes, one after the other.

/** The most songs one request may name: the server's MOST_AT_ONCE. */
export const MOST_AT_ONCE = 10_000
/** The most songs one form may name, as when setting a cover: the server reads
 * at most 1,000 fields of a form. */
export const MOST_IN_A_FORM = 1_000

/** The items in parts of at most `size`; no items are one empty part, so that
 * what is sent for them is still sent once. */
export function inParts<T>(items: T[], size = MOST_AT_ONCE): T[][] {
  const parts: T[][] = []
  for (let i = 0; i < items.length; i += size) parts.push(items.slice(i, i + size))
  return parts.length ? parts : [[]]
}
