import { describe, expect, it } from 'vitest'

import {
  detectTextDirection,
  directionForLocale,
  isMixedDirectionText,
  isRtlLocale,
} from '@/lib/i18n/direction'

describe('direction helpers', () => {
  it('maps Arabic locales to RTL and English to LTR', () => {
    expect(directionForLocale('ar')).toBe('rtl')
    expect(directionForLocale('ar-EG')).toBe('rtl')
    expect(directionForLocale('en')).toBe('ltr')
    expect(isRtlLocale('ar-SA')).toBe(true)
    expect(isRtlLocale('en-US')).toBe(false)
  })

  it('detects Arabic, English, mixed, and neutral text', () => {
    expect(detectTextDirection('المسامية')).toBe('rtl')
    expect(detectTextDirection('porosity')).toBe('ltr')
    expect(detectTextDirection('porosity / المسامية')).toBe('rtl')
    expect(detectTextDirection('3.5 mD')).toBe('ltr')
    expect(detectTextDirection('3.5', 'rtl')).toBe('rtl')
    expect(isMixedDirectionText('porosity / المسامية')).toBe(true)
    expect(isMixedDirectionText('porosity')).toBe(false)
  })
})
