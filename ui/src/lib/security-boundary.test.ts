import { describe, expect, it } from 'vitest'

/**
 * The UI's security boundary, checked against the real source.
 *
 * The read-only operations are the seven workspace read models plus the four
 * runtime operations. Everything that would touch protected data or the Local
 * API exists in the contract but must stay unreachable from the interface, and
 * no owner identifier or token may appear in a React file.
 */

const SOURCES = import.meta.glob('/src/**/*.{ts,tsx}', {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>

const isTest = (path: string) => path.endsWith('.test.ts') || path.endsWith('.test.tsx')
const isBridge = (path: string) => path.startsWith('/src/lib/backend/')
const isFixture = (path: string) => path.startsWith('/src/test/')

const UI_FILES = Object.entries(SOURCES).filter(
  ([path]) => !isTest(path) && !isBridge(path) && !isFixture(path),
)

const FORBIDDEN_OPERATIONS = [
  /\blocalApi\.start\b/,
  /\blocalApi\.stop\b/,
  /\blocalApi\.status\b/,
  /\blocalApi\.token\.provision\b/,
  /\blocalApi\.token\.rotate\b/,
  /\bmemory\.remember\b/,
  /\bmemory\.read\b/,
  /\bmemory\.correct\b/,
  /\bmemory\.archive\b/,
  /\bmemory\.promote\b/,
  /\baudit\.list\b/,
]

describe('the React boundary', () => {
  it('finds the real source tree', () => {
    expect(Object.keys(SOURCES).length).toBeGreaterThan(50)
    expect(UI_FILES.length).toBeGreaterThan(30)
  })

  it('never names a protected or Local API operation outside the bridge', () => {
    const offenders: string[] = []
    for (const [path, source] of UI_FILES) {
      for (const pattern of FORBIDDEN_OPERATIONS) {
        if (pattern.test(source)) offenders.push(`${path}: ${pattern}`)
      }
    }
    expect(offenders).toEqual([])
  })

  it('reaches Tauri only through the one bridge module', () => {
    const offenders = UI_FILES.filter(
      ([, source]) =>
        source.includes('@tauri-apps/api') || source.includes("from '@/lib/backend/desktop-call'"),
    ).map(([path]) => path)
    expect(offenders).toEqual([])
  })

  it('has no generic invoke or fetch call in a feature or component', () => {
    const offenders = UI_FILES.filter(
      ([, source]) => /\binvoke\s*\(/.test(source) || /\bfetch\s*\(/.test(source),
    ).map(([path]) => path)
    expect(offenders).toEqual([])
  })

  it('never puts a token, bearer header, or owner identifier in a React file', () => {
    const offenders: string[] = []
    for (const [path, source] of UI_FILES) {
      // A header value ("Bearer <credential>" / a template), never the English word.
      if (/Bearer\s*\$\{|['"]Bearer\s/.test(source)) offenders.push(`${path}: bearer value`)
      if (/\bAuthorization\s*:/i.test(source)) offenders.push(`${path}: authorization header`)
      if (/owner_id|ownerId|owner_key|ownerKey/.test(source)) offenders.push(`${path}: owner id`)
    }
    expect(offenders).toEqual([])
  })

  it('keeps the token out of the persisted UI preferences', () => {
    const preferences = SOURCES['/src/lib/settings/local-preferences.ts']
    expect(preferences).toBeDefined()
    expect(preferences).not.toMatch(/token/i)
  })
})
