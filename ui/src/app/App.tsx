import { AppShell } from '@/app/app-shell'
import { ErrorBoundary } from '@/components/error-boundary'
import { NotificationsProvider } from '@/components/ui/notification'
import { TooltipProvider } from '@/components/ui/tooltip'
import { I18nProvider } from '@/lib/i18n/i18n-provider'
import { ThemeProvider } from '@/lib/theme/theme-provider'

export function App() {
  return (
    <ThemeProvider>
      <I18nProvider>
        <ErrorBoundary>
          <TooltipProvider delayDuration={300}>
            <NotificationsProvider>
              <AppShell />
            </NotificationsProvider>
          </TooltipProvider>
        </ErrorBoundary>
      </I18nProvider>
    </ThemeProvider>
  )
}
