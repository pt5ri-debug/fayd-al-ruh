import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import { directionForLocale, type Direction } from '@/lib/i18n/direction'
import {
  formatMessage,
  LOCALES,
  translations,
  type Locale,
  type TranslationKey,
} from '@/lib/i18n/translations'
import { LOCALE_PREFERENCE, readPreference, writePreference } from '@/lib/settings/local-preferences'

interface I18nContextValue {
  locale: Locale
  direction: Direction
  isRtl: boolean
  setLocale: (locale: Locale) => void
  t: (key: TranslationKey, values?: Readonly<Record<string, string | number>>) => string
}

const I18nContext = createContext<I18nContextValue | null>(null)

function isLocale(value: string): value is Locale {
  return (LOCALES as readonly string[]).includes(value)
}

function initialLocale(): Locale {
  const saved = readPreference(LOCALE_PREFERENCE, '')
  if (isLocale(saved)) return saved
  if (typeof navigator !== 'undefined' && navigator.language.toLowerCase().startsWith('ar')) {
    return 'ar'
  }
  return 'en'
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(initialLocale)
  const direction = directionForLocale(locale)
  const isRtl = direction === 'rtl'

  useEffect(() => {
    const root = document.documentElement
    root.lang = locale
    root.dir = direction
    writePreference(LOCALE_PREFERENCE, locale)
  }, [direction, locale])

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next)
  }, [])

  const t = useCallback(
    (key: TranslationKey, values?: Readonly<Record<string, string | number>>) =>
      formatMessage(translations[locale][key] ?? translations.en[key], values),
    [locale],
  )

  const value = useMemo<I18nContextValue>(
    () => ({ locale, direction, isRtl, setLocale, t }),
    [direction, isRtl, locale, setLocale, t],
  )

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n(): I18nContextValue {
  const context = useContext(I18nContext)
  if (context === null) {
    throw new Error('useI18n must be used inside I18nProvider')
  }
  return context
}
