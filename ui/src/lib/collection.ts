/**
 * Client-side search and sort over data that is already on screen.
 *
 * Nothing here calls the backend: it orders and filters the rows a workspace
 * already received, so a list stays usable without a new IPC operation. The
 * normalisation is script-aware, so an Arabic query matches Arabic text with or
 * without diacritics and with either alef form.
 */

export type SortDirection = 'asc' | 'desc'

export const SORT_DIRECTIONS: readonly SortDirection[] = ['asc', 'desc']

const COMBINING_MARKS = /\p{M}+/gu
const TATWEEL = /\u0640/g
const ALEF_FORMS = /[\u0622\u0623\u0625\u0671]/g

export function normalizeSearchText(value: string): string {
  return value
    .normalize('NFKD')
    .replace(COMBINING_MARKS, '')
    .replace(TATWEEL, '')
    .replace(ALEF_FORMS, '\u0627')
    .replace(/\u0649/g, '\u064A')
    .replace(/\u0629/g, '\u0647')
    .replace(/\s+/g, ' ')
    .toLowerCase()
    .trim()
}

export function queryTerms(query: string): readonly string[] {
  const normalized = normalizeSearchText(query)
  return normalized ? normalized.split(' ') : []
}

/**
 * Every term of the query must appear somewhere in the row's own text, so a
 * two-word query narrows a list rather than widening it.
 */
export function matchesQuery(
  query: string,
  values: readonly (string | null | undefined)[],
): boolean {
  const terms = queryTerms(query)
  if (terms.length === 0) return true
  const haystack = normalizeSearchText(values.filter(Boolean).join(' '))
  return terms.every((term) => haystack.includes(term))
}

export function filterByQuery<T>(
  items: readonly T[],
  query: string,
  select: (item: T) => readonly (string | null | undefined)[],
): readonly T[] {
  if (queryTerms(query).length === 0) return items
  return items.filter((item) => matchesQuery(query, select(item)))
}

function collatorFor(locale: string): Intl.Collator {
  try {
    return new Intl.Collator(locale, { sensitivity: 'base', numeric: true })
  } catch {
    return new Intl.Collator('en', { sensitivity: 'base', numeric: true })
  }
}

/**
 * A stable sort: two rows whose key is equal keep the order they arrived in, so
 * a list never reshuffles between two identical renders.
 */
export function sortItems<T>(
  items: readonly T[],
  select: (item: T) => string,
  direction: SortDirection,
  locale = 'en',
): readonly T[] {
  const collator = collatorFor(locale)
  const sign = direction === 'desc' ? -1 : 1
  return items
    .map((item, index) => ({ item, index, key: select(item) }))
    .sort((a, b) => {
      const primary = collator.compare(a.key, b.key) * sign
      return primary !== 0 ? primary : a.index - b.index
    })
    .map((entry) => entry.item)
}
