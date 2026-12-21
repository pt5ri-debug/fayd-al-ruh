import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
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

export interface PreferencesDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function PreferencesDialog({ open, onOpenChange }: PreferencesDialogProps) {
  const { direction, locale, setLocale, t } = useI18n()
  const { resolvedTheme, setTheme, theme } = useTheme()

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent closeLabel={t('common.close')}>
        <DialogHeader>
          <DialogTitle>{t('preferences.title')}</DialogTitle>
          <DialogDescription>{t('preferences.description')}</DialogDescription>
        </DialogHeader>

        <div className="grid gap-5">
          <div className="grid gap-2">
            <Label htmlFor="preferences-language">{t('preferences.language')}</Label>
            <Select
              value={locale}
              onValueChange={(value) => setLocale(value as Locale)}
            >
              <SelectTrigger id="preferences-language" aria-label={t('preferences.language')}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="en">{t('language.english')}</SelectItem>
                <SelectItem value="ar">{t('language.arabic')}</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="grid gap-2">
            <Label htmlFor="preferences-theme">{t('preferences.appearance')}</Label>
            <Select
              value={theme}
              onValueChange={(value) => {
                const next = value as Theme
                if (THEMES.includes(next)) setTheme(next)
              }}
            >
              <SelectTrigger id="preferences-theme" aria-label={t('preferences.appearance')}>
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

        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            {t('preferences.close')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
