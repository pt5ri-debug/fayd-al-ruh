export type Direction = 'ltr' | 'rtl'

const RTL_SCRIPT = /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]/
const LTR_SCRIPT = /[A-Za-z\u00c0-\u02af\u0370-\u058f]/

export function directionForLocale(locale: string): Direction {
  return locale.toLowerCase().startsWith('ar') ? 'rtl' : 'ltr'
}

export function isRtlLocale(locale: string): boolean {
  return directionForLocale(locale) === 'rtl'
}

export function detectTextDirection(text: string, fallback: Direction = 'ltr'): Direction {
  if (RTL_SCRIPT.test(text)) return 'rtl'
  if (LTR_SCRIPT.test(text)) return 'ltr'
  return fallback
}

export function isMixedDirectionText(text: string): boolean {
  return RTL_SCRIPT.test(text) && LTR_SCRIPT.test(text)
}
