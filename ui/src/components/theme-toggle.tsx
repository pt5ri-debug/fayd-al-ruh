import { Moon, Sun } from 'lucide-react'

import { IconButton } from '@/components/ui/icon-button'
import { useNotifications } from '@/components/ui/notification'
import { useI18n } from '@/lib/i18n/i18n-provider'
import { useTheme } from '@/lib/theme/theme-provider'

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme()
  const { t } = useI18n()
  const { notify } = useNotifications()
  const next = resolvedTheme === 'dark' ? 'light' : 'dark'

  return (
    <IconButton
      label={t('theme.toggle')}
      tooltip={`${t('theme.current')}: ${t(resolvedTheme === 'dark' ? 'theme.dark' : 'theme.light')}`}
      onClick={() => {
        setTheme(next)
        notify({
          title: t('notifications.themeChanged.title'),
          description: t('notifications.themeChanged.description', {
            theme: t(next === 'dark' ? 'theme.dark' : 'theme.light'),
          }),
          tone: 'info',
        })
      }}
    >
      {resolvedTheme === 'dark' ? <Sun aria-hidden="true" /> : <Moon aria-hidden="true" />}
    </IconButton>
  )
}
