import { Languages } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { useNotifications } from '@/components/ui/notification'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { formatMessage, translations, type Locale } from '@/lib/i18n/translations'

export function LanguageSwitcher() {
  const { locale, setLocale, t } = useI18n()
  const { notify } = useNotifications()

  const changeLocale = (next: Locale) => {
    if (next === locale) return
    setLocale(next)
    const nextText = translations[next]
    notify({
      title: nextText['notifications.languageChanged.title'],
      description: formatMessage(nextText['notifications.languageChanged.description'], {
        language: nextText[next === 'ar' ? 'language.arabic' : 'language.english'],
      }),
      tone: 'success',
    })
  }

  return (
    <div
      role="group"
      aria-label={t('language.switch')}
      className="inline-flex items-center gap-1 rounded-lg border bg-background/60 p-1"
    >
      <Languages className="mx-1 size-4 text-muted-foreground" aria-hidden="true" />
      <Button
        type="button"
        size="sm"
        variant={locale === 'en' ? 'secondary' : 'ghost'}
        className="h-8 px-2.5"
        aria-pressed={locale === 'en'}
        aria-label={t('language.english')}
        onClick={() => changeLocale('en')}
      >
        EN
      </Button>
      <Button
        type="button"
        size="sm"
        variant={locale === 'ar' ? 'secondary' : 'ghost'}
        className="h-8 px-2.5"
        aria-pressed={locale === 'ar'}
        aria-label={t('language.arabic')}
        onClick={() => changeLocale('ar')}
      >
        ع
      </Button>
    </div>
  )
}
