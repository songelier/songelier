// Lists that are loaded a page at a time as they're scrolled.
import { api } from '@/api'

export const PAGE_SIZE = 200
/** The most rows the API gives at a time. */
const MOST = 500

/** The rows from one place in a list up to another, or to its end, in as many
 * requests as that takes; and the last answer, for what else it tells. */
export async function fetchRows<Page extends { total: number }, Row>(
  path: string,
  params: URLSearchParams,
  rowsOf: (page: Page) => Row[],
  from: number,
  to: number,
): Promise<{ rows: Row[]; page: Page }> {
  const rows: Row[] = []
  for (;;) {
    const offset = from + rows.length
    const limit = Math.min(MOST, to - offset)
    params.set('offset', String(offset))
    params.set('limit', String(limit))
    const page = await api<Page>(`${path}?${params}`)
    const got = rowsOf(page)
    rows.push(...got)
    if (got.length < limit || offset + got.length >= Math.min(to, page.total)) return { rows, page }
  }
}
