import { describe, expect, it } from 'vitest'

import {
  filterByQuery,
  matchesQuery,
  normalizeSearchText,
  queryTerms,
  sortItems,
} from '@/lib/collection'

interface Row {
  key: string
  name: string
  scope: string
}

const ROWS: readonly Row[] = [
  { key: 'jarvis', name: 'Jarvis', scope: 'shareable' },
  { key: 'ultron', name: 'Ultron', scope: 'shareable' },
  { key: 'natasha', name: 'Natasha', scope: 'private' },
  { key: 'hakeem', name: 'Hakeem', scope: 'shareable' },
]

describe('normalizeSearchText', () => {
  it('lower-cases, trims, and collapses whitespace', () => {
    expect(normalizeSearchText('  Çore   SAMPLE ')).toBe('core sample')
  })

  it('strips Arabic diacritics and tatweel', () => {
    expect(normalizeSearchText('مُسَامِيَة')).toBe('مساميه')
    expect(normalizeSearchText('مـسـامية')).toBe('مساميه')
  })

  it('unifies the alef forms and the alef maqsura', () => {
    expect(normalizeSearchText('أحمد')).toBe(normalizeSearchText('احمد'))
    expect(normalizeSearchText('إبراهيم')).toBe(normalizeSearchText('ابراهيم'))
    expect(normalizeSearchText('مصطفى')).toBe(normalizeSearchText('مصطفي'))
  })
})

describe('matchesQuery', () => {
  it('matches an empty query against every row', () => {
    expect(matchesQuery('', ['anything'])).toBe(true)
    expect(matchesQuery('   ', ['anything'])).toBe(true)
    expect(queryTerms('   ')).toEqual([])
  })

  it('requires every term, so a second word narrows the match', () => {
    expect(matchesQuery('code studio', ['Code Studio', 'develop'])).toBe(true)
    expect(matchesQuery('code presentation', ['Code Studio', 'develop'])).toBe(false)
  })

  it('ignores null fields and matches across them', () => {
    expect(matchesQuery('studio', [null, undefined, 'Code Studio'])).toBe(true)
  })

  it('matches Arabic text written with or without diacritics', () => {
    expect(matchesQuery('مسامية', ['المسامية تزيد النفاذية'])).toBe(true)
    expect(matchesQuery('مُسَامِيَة', ['المسامية تزيد النفاذية'])).toBe(true)
  })
})

describe('filterByQuery', () => {
  it('returns the same rows for an empty query', () => {
    expect(filterByQuery(ROWS, '', (row) => [row.name])).toBe(ROWS)
  })

  it('filters on the fields the caller selects', () => {
    expect(filterByQuery(ROWS, 'nat', (row) => [row.name]).map((row) => row.key)).toEqual(['natasha'])
    expect(filterByQuery(ROWS, 'private', (row) => [row.scope]).map((row) => row.key)).toEqual([
      'natasha',
    ])
  })

  it('returns nothing when no row matches', () => {
    expect(filterByQuery(ROWS, 'zzz', (row) => [row.name])).toEqual([])
  })
})

describe('sortItems', () => {
  const byName = (row: Row) => row.name

  it('sorts ascending and descending', () => {
    expect(sortItems(ROWS, byName, 'asc').map((row) => row.name)).toEqual([
      'Hakeem',
      'Jarvis',
      'Natasha',
      'Ultron',
    ])
    expect(sortItems(ROWS, byName, 'desc').map((row) => row.name)).toEqual([
      'Ultron',
      'Natasha',
      'Jarvis',
      'Hakeem',
    ])
  })

  it('is stable for rows with an equal key', () => {
    const tied = [
      { key: 'a', name: 'Same', order: 1 },
      { key: 'b', name: 'Same', order: 2 },
      { key: 'c', name: 'Alpha', order: 3 },
    ]
    expect(sortItems(tied, (row) => row.name, 'asc').map((row) => row.order)).toEqual([3, 1, 2])
  })

  it('sorts numerics by value, not by string', () => {
    const rows = ['Slide 10', 'Slide 2', 'Slide 1']
    expect(sortItems(rows, (value) => value, 'asc')).toEqual(['Slide 1', 'Slide 2', 'Slide 10'])
  })

  it('orders Arabic labels with an Arabic collator', () => {
    const labels = ['ب', 'ا', 'ت']
    expect(sortItems(labels, (value) => value, 'asc', 'ar')).toEqual(['ا', 'ب', 'ت'])
  })

  it('does not mutate the input', () => {
    const source = [...ROWS]
    sortItems(source, byName, 'desc')
    expect(source.map((row) => row.name)).toEqual(ROWS.map((row) => row.name))
  })

  it('falls back to an English collator for an unknown locale', () => {
    expect(() => sortItems(ROWS, byName, 'asc', 'not-a-locale')).not.toThrow()
  })
})
