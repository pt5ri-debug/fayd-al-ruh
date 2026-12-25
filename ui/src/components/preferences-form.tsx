import { useId } from 'react'

import { Badge } from '@/components/ui/badge'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { StatusIndicator } from '@/components/ui/status-indicator'
import { useI18n } from '@/lib/i18n/i18n-provider'
import type { Locale } from '@/lib/i18n/translations'
import { THEMES, useTheme, type Theme } from '@/lib/theme/theme-provider'

export function PreferencesForm() {
  const { direction, locale, setLocale, t } = useI18n()
  const { resolvedTheme, setTheme, theme } = useTheme()
  const formId = useId()
  const languageId = `${formId}-language`
  const themeId = `${formId}-theme`

  return (
    <div className="grid gap-5">
      <div className="grid gap-2">
        <Label htmlFor={languageId}>{t('preferences.language')}</Label>
        <Select value={locale} onValueChange={(value) => setLocale(value as Locale)}>
          <SelectTrigger id={languageId} aria-label={t('preferences.language')}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="en">{t('language.english')}</SelectItem>
            <SelectItem value="ar">{t('language.arabic')}</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="grid gap-2">
        <Label htmlFor={themeId}>{t('preferences.appearance')}</Label>
        <Select
          value={theme}
          onValueChange={(value) => {
            const next = value as Theme
            if (THEMES.includes(next)) setTheme(next)
          }}
        >
          <SelectTrigger id={themeId} aria-label={t('preferences.appearance')}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="light">{t('theme.light')}</SelectItem>
            <SelectItem value="dark">{t('theme.dark')}</SelectItem>
            <SelectItem value="system">{t('theme.system')}</SelectItem>
          </SelectContent>
        </Select>
        <StatusIndicator
          label={`${t('theme.current')}: ${t(resolvedTheme === 'dark' ? 'theme.dark' : 'theme.light')}`}
          tone="info"
        />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium">{t('preferences.direction')}</span>
        <Badge variant="secondary">{t(direction === 'rtl' ? 'language.rtl' : 'language.ltr')}</Badge>
      </div>

      <p className="rounded-lg border bg-muted/30 p-3 text-sm leading-6 text-muted-foreground">
        {t('preferences.directionNote')}
      </p>
      <p className="text-xs leading-5 text-muted-foreground">{t('preferences.storageNote')}</p>
    </div>
  )
}
