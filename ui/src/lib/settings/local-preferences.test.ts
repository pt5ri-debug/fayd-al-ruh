import { describe, expect, it } from 'vitest'

import {
  LOCALE_PREFERENCE,
  readPreference,
  writePreference,
} from '@/lib/settings/local-preferences'

describe('local preferences', () => {
  it('returns the fallback when nothing is stored', () => {
    expect(readPreference(LOCALE_PREFERENCE, 'en')).toBe('en')
  })

  it('persists and reads a UI preference', () => {
    writePreference(LOCALE_PREFERENCE, 'ar')
    expect(readPreference(LOCALE_PREFERENCE, 'en')).toBe('ar')
    expect(window.localStorage.getItem('fayd.ui.locale')).toBe('ar')
  })

  it('falls back when storage access throws', () => {
    const original = Storage.prototype.getItem
    Storage.prototype.getItem = () => {
      throw new Error('blocked')
    }
    try {
      expect(readPreference(LOCALE_PREFERENCE, 'en')).toBe('en')
    } finally {
      Storage.prototype.getItem = original
    }
  })
})
